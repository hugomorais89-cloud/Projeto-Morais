"""Painel web de inadimplência.

Uso:  python -m painel        (ou painel.bat no Windows)
Abre em http://localhost:8050 (ou http://<ip-do-computador>:8050 na rede do escritório).
"""
from __future__ import annotations

import subprocess
import sys
import threading
from datetime import date, datetime, timedelta
from functools import wraps
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory

from robo import banco, config
from robo.seguradoras import SEGURADORAS

PASTA_WEB = Path(__file__).resolve().parent / "web"
DIAS_HISTORICO = 14

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 60 * 1024 * 1024  # importação manual de relatórios


# ------------------------------------------------------------------ acesso
def exige_login(f):
    @wraps(f)
    def interno(*a, **kw):
        if config.PAINEL_SENHA:
            auth = request.authorization
            if not auth or auth.username != config.PAINEL_USUARIO or auth.password != config.PAINEL_SENHA:
                return Response("Login necessário", 401,
                                {"WWW-Authenticate": 'Basic realm="Painel Inadimplencia"'})
        return f(*a, **kw)
    return interno


# --------------------------------------------------------------- consultas
def _seguradoras_conhecidas(con) -> list[str]:
    nomes = {cls.nome for cls in SEGURADORAS.values()}
    nomes |= {r[0] for r in con.execute("SELECT DISTINCT seguradora FROM extracoes")}
    return sorted(nomes)


def _ultimas_ok(con) -> dict:
    """Última extração bem-sucedida de cada seguradora."""
    linhas = con.execute("""
        SELECT e.* FROM extracoes e
        JOIN (SELECT seguradora, MAX(id) id FROM extracoes WHERE situacao='OK' GROUP BY seguradora) u
          ON u.id = e.id
    """).fetchall()
    return {l["seguradora"]: l for l in linhas}


def _risco(dias_cancelar, dias_atraso) -> str:
    if dias_cancelar is None:  # seguradora sem data prevista: usa o atraso
        if dias_atraso is None:
            return "monitorar"
        return "critico" if dias_atraso >= 60 else "atencao" if dias_atraso >= 30 else "monitorar"
    if dias_cancelar < 0:
        return "vencido"
    if dias_cancelar <= 7:
        return "critico"
    if dias_cancelar <= 15:
        return "atencao"
    return "monitorar"


def _dias(iso: str | None, hoje: date, inverso: bool = False):
    if not iso:
        return None
    d = date.fromisoformat(iso)
    return (d - hoje).days if inverso else (hoje - d).days


@app.get("/api/painel")
@exige_login
def api_painel():
    hoje = date.today()
    dias = [(hoje - timedelta(days=i)).isoformat() for i in range(DIAS_HISTORICO - 1, -1, -1)]
    with banco.conectar() as con:
        nomes = _seguradoras_conhecidas(con)
        ultimas_ok = _ultimas_ok(con)
        # situação mais recente de cada seguradora em cada dia
        hist = con.execute("""
            SELECT e.seguradora, e.data, e.situacao, e.horario, e.quantidade, e.valor_total, e.detalhe
            FROM extracoes e
            JOIN (SELECT seguradora, data, MAX(id) id FROM extracoes WHERE data >= ?
                  GROUP BY seguradora, data) u ON u.id = e.id
        """, (dias[0],)).fetchall()
        ultima_exec = con.execute("SELECT * FROM execucoes ORDER BY id DESC LIMIT 1").fetchone()

    por_dia = {(h["seguradora"], h["data"]): dict(h) for h in hist}
    chaves = {cls.nome: chave for chave, cls in SEGURADORAS.items()}
    seguradoras = []
    for nome in nomes:
        hoje_info = por_dia.get((nome, hoje.isoformat()))
        ok = ultimas_ok.get(nome)
        seguradoras.append({
            "nome": nome,
            "chave": chaves.get(nome),
            "importacao": [{"id": i, "rotulo": r, "obrigatorio": o}
                           for i, r, o in SEGURADORAS[chaves[nome]].importacao] if nome in chaves else [],
            "hoje": hoje_info,
            "ultima_ok": ok["horario"] if ok else None,
            "historico": [(por_dia.get((nome, d)) or {}).get("situacao") for d in dias],
        })
    resumo_hoje = {
        "ok": sum(1 for s in seguradoras if s["hoje"] and s["hoje"]["situacao"] == "OK"),
        "erro": sum(1 for s in seguradoras if s["hoje"] and s["hoje"]["situacao"] != "OK"),
        "pendente": sum(1 for s in seguradoras if not s["hoje"]),
        "total": len(seguradoras),
    }
    return jsonify({
        "hoje": hoje.isoformat(),
        "dias": dias,
        "seguradoras": seguradoras,
        "resumo_hoje": resumo_hoje,
        "ultima_execucao": dict(ultima_exec) if ultima_exec else None,
        "robo": _estado_robo(),
    })


@app.get("/api/parcelas")
@exige_login
def api_parcelas():
    hoje = date.today()
    with banco.conectar() as con:
        ultimas = _ultimas_ok(con)
        ids = [l["id"] for l in ultimas.values()]
        if not ids:
            return jsonify({"parcelas": [], "regularizadas": []})
        marc = ",".join("?" * len(ids))
        atuais = con.execute(f"""
            SELECT p.*, x.horario AS extraido_em FROM parcelas p
            JOIN extracoes x ON x.id = p.extracao_id
            WHERE p.extracao_id IN ({marc})
        """, ids).fetchall()
        # Desde quando cada parcela aparece em aberto (primeira extração em que surgiu)
        primeira = {
            (r["seguradora"], r["recibo"], r["parcela"]): r["desde"]
            for r in con.execute("""
                SELECT p.seguradora, p.recibo, p.parcela, MIN(x.data) desde
                FROM parcelas p JOIN extracoes x ON x.id = p.extracao_id
                GROUP BY p.seguradora, p.recibo, p.parcela
            """)
        }
        # Extração OK anterior de cada seguradora -> parcelas que saíram da lista
        regularizadas = []
        for nome, ult in ultimas.items():
            ant = con.execute(
                "SELECT id, data FROM extracoes WHERE seguradora=? AND situacao='OK' AND id<?"
                " ORDER BY id DESC LIMIT 1", (nome, ult["id"])).fetchone()
            if not ant:
                continue
            saiu = con.execute("""
                SELECT p.* FROM parcelas p WHERE p.extracao_id = ?
                AND NOT EXISTS (SELECT 1 FROM parcelas q WHERE q.extracao_id = ?
                                AND q.recibo IS p.recibo AND q.parcela IS p.parcela)
            """, (ant["id"], ult["id"])).fetchall()
            for r in saiu:
                d = dict(r)
                d["visto_ate"] = ant["data"]
                regularizadas.append(d)

    saida = []
    for r in atuais:
        d = dict(r)
        d["dias_atraso"] = _dias(d["vencimento"], hoje)
        d["dias_cancelar"] = _dias(d["prev_cancelamento"], hoje, inverso=True)
        d["risco"] = _risco(d["dias_cancelar"], d["dias_atraso"])
        d["aberta_desde"] = primeira.get((d["seguradora"], d["recibo"], d["parcela"]))
        saida.append(d)
    return jsonify({"parcelas": saida, "regularizadas": regularizadas})


# ----------------------------------------------------- rodar o robô pelo site
_robo = {"processo": None, "inicio": None, "log": "", "alvo": None, "modo": None}
_trava = threading.Lock()


def _estado_robo() -> dict:
    p = _robo["processo"]
    rodando = p is not None and p.poll() is None
    return {
        "rodando": rodando,
        "inicio": _robo["inicio"],
        "alvo": _robo["alvo"],
        "modo": _robo["modo"],
        "codigo_saida": None if p is None or rodando else p.returncode,
        "log": _robo["log"][-3000:],
    }


def _acompanhar(p):
    for linha in p.stdout:
        _robo["log"] += linha


def _iniciar(argumentos: list[str], alvo: str | None = None, modo: str | None = None,
             antes=None):
    with _trava:
        if _estado_robo()["rodando"]:
            return jsonify({"ok": False, "mensagem": "O robô já está em execução."}), 409
        if antes:  # ex.: gravar os arquivos importados (só se o robô não estiver rodando)
            erro = antes()
            if erro:
                return jsonify({"ok": False, "mensagem": erro}), 400
        if callable(argumentos):  # montados depois de antes() (ex.: nome do arquivo gravado)
            argumentos = argumentos()
        p = subprocess.Popen(
            [sys.executable, "-m", "robo", *argumentos], cwd=config.RAIZ, text=True,
            encoding="utf-8", errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        _robo.update(processo=p, inicio=datetime.now().isoformat(" ", "seconds"), log="", alvo=alvo,
                     modo=modo)
        threading.Thread(target=_acompanhar, args=(p,), daemon=True).start()
    return jsonify({"ok": True})


@app.post("/api/executar")
@exige_login
def api_executar():
    return _iniciar([])


@app.post("/api/reprocessar/<chave>")
@exige_login
def api_reprocessar(chave: str):
    """Nova tentativa só para uma seguradora (botão no card de quem deu erro hoje)."""
    if chave not in SEGURADORAS:
        return jsonify({"ok": False, "mensagem": "Seguradora desconhecida."}), 404
    return _iniciar(["--reprocessar", chave], alvo=SEGURADORAS[chave].nome, modo="reprocesso")


EXTENSOES_IMPORTACAO = {".csv", ".txt", ".xls", ".xlsx", ".xlsm", ".html", ".htm", ".mhtml", ".mht"}


@app.post("/api/importar/<chave>")
@exige_login
def api_importar(chave: str):
    """Importação manual do relatório de uma seguradora que deu erro (botão Importar).

    Os arquivos vão para downloads/ e passam pela mesma conversão do robô; a seguradora
    entra na planilha do dia e no histórico como se o robô tivesse baixado."""
    if chave not in SEGURADORAS:
        return jsonify({"ok": False, "mensagem": "Seguradora desconhecida."}), 404
    cls = SEGURADORAS[chave]
    marca = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    principal = config.PASTA_DOWNLOADS / "x"  # definido em gravar()

    def gravar():
        nonlocal principal
        enviados = {}
        for parte, rotulo, obrigatorio in cls.importacao:
            f = request.files.get(parte)
            if not f or not f.filename:
                if obrigatorio:
                    return f"Escolha o arquivo: {rotulo}"
                continue
            ext = Path(f.filename).suffix.lower()
            if ext not in EXTENSOES_IMPORTACAO:
                return f"Tipo de arquivo não aceito ({ext or 'sem extensão'}): {f.filename}"
            enviados[parte] = (f, ext)
        config.PASTA_DOWNLOADS.mkdir(parents=True, exist_ok=True)
        for parte, (f, ext) in enviados.items():
            destino = config.PASTA_DOWNLOADS / f"{chave}_{parte}_importado_{marca}{ext}"
            f.save(destino)
            if parte == cls.importacao[0][0]:
                principal = destino
        return None

    return _iniciar(lambda: ["--reprocessar", chave, "--arquivo", f"{chave}={principal}"],
                    alvo=cls.nome, modo="importacao", antes=gravar)


@app.get("/api/executar")
@exige_login
def api_estado_robo():
    return jsonify(_estado_robo())


# ------------------------------------------------------- documentos (auditoria)
ORIGENS = {"robo": "Robô", "manual": "Arquivo informado", "reprocesso": "Reprocesso",
           "importacao": "Importação manual"}


def _arquivos_da_extracao(chave: str | None, principal: str) -> list[str]:
    """O relatório que entrou na planilha + as partes que ele usa (ex.: Yelum 'A Vencer')."""
    arquivos = [principal]
    cls = SEGURADORAS.get(chave) if chave else None
    partes = [p[0] for p in getattr(cls, "importacao", [])]
    if len(partes) > 1 and principal.startswith(f"{chave}_{partes[0]}_"):
        resto = Path(principal[len(f"{chave}_{partes[0]}_"):]).stem
        for parte in partes[1:]:
            arquivos += sorted(a.name for a in config.PASTA_DOWNLOADS.glob(f"{chave}_{parte}_{resto}.*"))
    return arquivos


@app.get("/api/documentos")
@exige_login
def api_documentos():
    """Relatórios baixados das seguradoras, por dia (só os que entraram com sucesso)."""
    chave_por_nome = {cls.nome: chave for chave, cls in SEGURADORAS.items()}
    with banco.conectar() as con:
        linhas = con.execute("""
            SELECT e.data, e.horario, e.seguradora, e.quantidade, e.valor_total, e.detalhe, x.origem
            FROM extracoes e JOIN execucoes x ON x.id = e.execucao_id
            WHERE e.situacao='OK' AND IFNULL(e.detalhe,'') <> ''
            ORDER BY e.data DESC, e.seguradora, e.id DESC
        """).fetchall()
    dias: dict[str, dict] = {}
    vistos = set()
    for l in linhas:
        if (l["data"], l["seguradora"], l["detalhe"]) in vistos:  # mesmo arquivo reaproveitado
            continue
        vistos.add((l["data"], l["seguradora"], l["detalhe"]))
        dia = dias.setdefault(l["data"], {"data": l["data"], "documentos": []})
        arquivos = _arquivos_da_extracao(chave_por_nome.get(l["seguradora"]), l["detalhe"])
        dia["documentos"].append({
            "seguradora": l["seguradora"], "horario": l["horario"],
            "origem": ORIGENS.get(l["origem"], l["origem"] or ""),
            "quantidade": l["quantidade"], "valor_total": l["valor_total"],
            "arquivos": [{"nome": a, "existe": (config.PASTA_DOWNLOADS / a).is_file()} for a in arquivos],
        })
    for d in dias.values():
        planilha = f"CONTROLE_INADIMPLENCIA_{d['data']}.xlsx"
        d["planilha"] = planilha if (config.PASTA_SAIDAS / planilha).is_file() else None
    return jsonify({"dias": list(dias.values())})


@app.get("/api/documentos/arquivo/<nome>")
@exige_login
def api_documento_arquivo(nome: str):
    # send_from_directory recusa caminhos fora da pasta
    return send_from_directory(config.PASTA_DOWNLOADS, nome, as_attachment=True)


@app.get("/api/documentos/planilha/<nome>")
@exige_login
def api_documento_planilha(nome: str):
    if not nome.startswith("CONTROLE_INADIMPLENCIA_"):
        return Response(status=404)
    return send_from_directory(config.PASTA_SAIDAS, nome, as_attachment=True)


# ------------------------------------------------------------------ páginas
@app.get("/")
@exige_login
def inicio():
    return send_from_directory(PASTA_WEB, "index.html")


@app.get("/marca/<path:arquivo>")
def marca(arquivo):
    # logos da trankztech (sem login: o favicon é pedido antes da senha)
    if not arquivo.startswith("trankztech-"):
        return Response(status=404)
    return send_from_directory(PASTA_WEB, arquivo, max_age=86400)


def main():
    from waitress import serve

    host = "0.0.0.0" if config.PAINEL_SENHA else "127.0.0.1"
    print(f"Painel em http://localhost:{config.PAINEL_PORTA}")
    if not config.PAINEL_SENHA:
        print("Aviso: PAINEL_SENHA não definida no .env — painel acessível só neste computador.")
    else:
        print("Na rede do escritório: http://<ip-deste-computador>:%d" % config.PAINEL_PORTA)
    serve(app, host=host, port=config.PAINEL_PORTA, threads=4)


if __name__ == "__main__":
    main()
