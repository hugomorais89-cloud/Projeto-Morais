"""Explora um portal passo a passo com o Chrome visível.

Uso (na raiz do projeto, com o .venv):
  .venv\\Scripts\\python .claude\\skills\\nova-seguradora\\scripts\\explorar.py <PREFIXO_ENV> <passos.py>

O arquivo de passos é código Python executado com estes nomes disponíveis:
  page, config, seg (prefixo em maiúsculas), shot(nome), dump(page, filtro_regex),
  achar, achar_todos, clicar_texto, esperar_carregar, login_generico, re
Prints e capturas vão para logs\\exploracao\\ (fora do git: podem ter dados de clientes).
Credenciais: use config.credencial(seg) — nunca imprima usuário/senha.
"""
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(RAIZ))

from playwright.sync_api import sync_playwright  # noqa: E402

from robo import config  # noqa: E402
from robo.navegador import achar, achar_todos, clicar_texto, esperar_carregar, login_generico  # noqa: E402,F401

PASTA = RAIZ / "logs" / "exploracao"
PASTA.mkdir(parents=True, exist_ok=True)


def dump(page, filtro=None):
    """Lista inputs/botões/links visíveis de todos os frames (filtro = regex opcional)."""
    js = """() => [...document.querySelectorAll('input,button,a,select,[role=button],[role=tab]')]
        .filter(e => e.offsetParent !== null)
        .map(e => `${e.tagName.toLowerCase()}#${e.id}.${(e.className||'').toString().slice(0,40)} `
            + `type=${e.type||''} name=${e.name||''} ph=${e.placeholder||''} `
            + `txt=${(e.innerText||e.value||'').trim().slice(0,50).replace(/\\n/g,' ')} `
            + `href=${(e.getAttribute('href')||'').slice(0,80)}`)"""
    for f in page.frames:
        try:
            itens = f.evaluate(js)
        except Exception:
            continue
        itens = [i for i in itens if not filtro or re.search(filtro, i, re.I)]
        if itens:
            print(f"--- frame {f.name!r} {f.url[:100]}")
            for i in itens[:120]:
                print("  ", i)


with sync_playwright() as pw:
    nav = pw.chromium.launch(headless=False, executable_path=config.CHROMIUM_EXECUTAVEL)
    ctx = nav.new_context(accept_downloads=True, locale="pt-BR", viewport={"width": 1366, "height": 900})
    page = ctx.new_page()
    page.on("dialog", lambda d: (print("DIALOG:", d.message), d.dismiss()))

    def shot(nome):
        page.screenshot(path=str(PASTA / f"{nome}.png"))

    seg = sys.argv[1].upper()
    try:
        exec(Path(sys.argv[2]).read_text(encoding="utf-8"))
    except Exception:
        import traceback
        traceback.print_exc()
        shot("erro")
    finally:
        nav.close()
