---
name: nova-seguradora
description: Roteiro para incluir uma nova seguradora no Robô de Inadimplência (robo/seguradoras/) a partir do vídeo da equipe e do portal real — extrair quadros do vídeo, explorar o portal, escrever o módulo baixar/normalizar, testar, registrar e documentar. Usar sempre que o usuário mandar o vídeo ou o site de uma seguradora nova, pedir para "fazer/criar/adicionar a seguradora X", ou para refazer o caminho de uma seguradora cujo portal mudou.
---

# Nova seguradora no Robô de Inadimplência

O robô entra no portal de cada seguradora, baixa as parcelas em aberto e junta tudo numa
planilha (`saidas/CONTROLE_INADIMPLENCIA_AAAA-MM-DD.xlsx`) e no painel (porta 8050).
Cada seguradora é um módulo em `robo/seguradoras/<chave>.py` com uma classe que tem
`nome`, `baixar(page) -> Path` e `normalizar(arquivo) -> DataFrame`.

Responda ao usuário em português do Brasil.

## Regras que valem sempre

- **Nunca leia, mostre ou edite valores do `.env`** (tem senhas). As credenciais passam só
  pelo `.env`, preenchido pelo próprio usuário. Para ele preencher, abra o arquivo no Bloco de
  Notas (`notepad .env`) e espere ele avisar. No código, use `config.credencial("PREFIXO")`.
- Ao incluir uma seguradora, acrescente `PREFIXO_USUARIO=` / `PREFIXO_SENHA=` (e campos extras,
  se o login pedir) **no `.env.example` e no `.env`**, sem valores, com um comentário curto.
- Aceitar cookies, termos (LGPD), "continuar sem proteção", "lembrar mais tarde" etc. só
  automaticamente depois que o usuário autorizar aquele clique naquela seguradora. Registre a
  autorização na docstring do módulo e no README.
- Downloads, saídas e prints têm dados de clientes: ficam em `downloads/`, `saidas/`, `logs/`
  (fora do git). Nunca grave esses arquivos em outro lugar versionado.

## Passo a passo

### 1. Entender o caminho pelo vídeo
A equipe manda um MP4 gravando o caminho manual. Extraia quadros e veja-os:
```
.venv\Scripts\python .claude\skills\nova-seguradora\scripts\quadros.py <video.mp4> <pasta_no_scratchpad> 3
```
Use passo 1–2 s nos trechos com filtros. Anote: tela de login (quantos campos), popups,
menu até a lista de inadimplência, filtros (período, status, ramo), botão de exportar e formato.
Se o vídeo não deixar algo claro (período, quais ramos, quais status entram), **pergunte** —
e anote a dúvida para a responsável (passo 7).

### 2. Explorar o portal real
Peça ao usuário para preencher o `.env` (passo acima) e explore com o Chrome visível:
```
.venv\Scripts\python .claude\skills\nova-seguradora\scripts\explorar.py <PREFIXO> <passos.py>
```
`passos.py` fica no scratchpad e usa `page`, `shot("nome")`, `dump(page, "regex")`,
`config.credencial(seg)`. Vá avançando um trecho por vez (login → menu → filtros → exportar),
olhando os prints em `logs\exploracao\` e o `dump` para achar seletores estáveis
(`#id`, `name=`, `get_by_role`, texto do botão). Não rode o script de novo por engano: cada
execução faz login de verdade.

### 3. Escrever o módulo
Copie a estrutura de um módulo parecido:

| Situação do portal | Modelo |
|---|---|
| Exporta CSV/XLSX direto | `allianz.py`, `suhai.py`, `novo.py` |
| Login em duas telas, relatório em fila ("Solicitar" → esperar "Finalizado") | `bradesco.py` |
| Relatório gerado que só aparece após atualizar a página | `akad.py` |
| "XLS" que na verdade é HTML | `zurich.py` (`ler_tabela` já detecta) |
| Sem exportação: lê a tabela da tela | `hdi.py` |
| Duas buscas juntadas (ex.: vencidas + reprogramadas) | `mapfre.py`, `yelum.py` |
| Login dentro de iframe / sistema antigo | `allianz.py`, `tokio.py` |

Utilidades: `robo/navegador.py` (`esperar_carregar`, `achar`, `achar_todos` — procuram em
todos os frames —, `clicar_texto`, `login_generico`) e `robo/seguradoras/base.py`
(`ler_tabela(arquivo, cabecalho_com=(...))`, `achar_coluna`, `para_data`, `para_numero`,
`texto`, `forma_pagamento`, `montar_padrao(nome, linhas)`).

Convenções:
- Docstring no topo com o caminho no portal (como no vídeo), particularidades e a data em que
  foi testado no portal real.
- Salve o download em `config.PASTA_DOWNLOADS / f"<chave>_{date.today():%Y-%m-%d}<ext>"`.
- Mensagens de erro claras em português (`RuntimeError("Login na X falhou — verifique
  X_USUARIO/SENHA no .env")`). Detecte login recusado olhando a resposta HTTP ou a mensagem
  da tela, em vez de esperar estourar o tempo.
- Feche popups conhecidos com `obrigatorio=False` (aviso de senha expirando, banners, LGPD).
- `log.info` em cada etapa e `log.info("<NOME> — colunas do arquivo: %s", list(df.columns))`.
- Em `normalizar`, preencha as colunas padrão: SEGURADO, CPF/CNPJ (só dígitos), APÓLICE,
  RECIBO, RAMO, PARCELA, VENCIMENTO, VALOR, PAGAMENTO (via `forma_pagamento`), TELEFONE,
  SITUAÇÃO, PREV. CANCELAMENTO, COMISSÃO e DATA LIMITE quando o portal trouxer. Descarte linhas
  já pagas. Arquivo vazio = 0 parcelas (não é erro).
- **Importação manual** (botão ⇪ Importar do painel, usado quando a extração falha): o
  `normalizar` precisa aceitar o arquivo que a pessoa baixa à mão no portal. Se a seguradora
  usa mais de um arquivo, ou se o portal não exporta, defina o atributo de classe `importacao`
  (`[(id, rótulo, obrigatório), ...]`; o 1º vai para `normalizar`, os outros são gravados como
  `<chave>_<id>_importado_<data_hora>.<ext>` ao lado dele). Exemplos: `yelum.py`, `mapfre.py`
  e `hdi.py` (lê a tela salva como .mhtml). Teste com
  `python -m robo --reprocessar <chave> --arquivo <chave>=<arquivo baixado à mão>`.
- Período: siga o vídeo/equipe. Padrões já usados: últimos 30 dias (HDI, Bradesco, Zurich,
  MAPFRE vencidas), `config.DIAS_RETROATIVOS` (Allianz, Suhai), limite do portal (Novo: 15).
  Parcelas que vencem hoje entram.

### 4. Registrar
- `robo/seguradoras/__init__.py`: importar e incluir em `SEGURADORAS` (a ordem do dict é a
  ordem da planilha e do painel; novas vão no fim).
- `.env.example` e `.env`: campos da seguradora (sem valores).

### 5. Testar no portal real
```
.venv\Scripts\python -m robo <chave>
```
Rodar uma seguradora só **regrava a planilha do dia só com ela**. Depois do teste, refaça a
planilha completa com `--arquivo chave=caminho` para cada download do dia, ou rode tudo.
Confira: quantidade de parcelas e valor batem com a tela do portal? Datas e CPF certos? Se der
erro, veja o print em `logs\erro_<chave>_*.png` e o log em `logs\execucao_*.log`.
Para testar só a conversão de um arquivo já baixado: `python -m robo --arquivo chave=caminho`.

### 6. Documentar
- `README.md`: linha na tabela de seguradoras (caminho + "✅ testada no portal real") e um item
  em "Particularidades dos portais".
- Memória do projeto: o que for não óbvio (popups, login, decisões do usuário).
- Atualize **esta skill** se surgir um padrão novo de portal (tabela do passo 3) ou uma lição
  que valha para as próximas seguradoras (seção abaixo).

### 7. Dúvidas para a responsável
Regras de negócio incertas (quais ramos, período, o que conta como pago, qual data é a DATA
LIMITE) vão para a seção "Dúvidas pendentes para a responsável" do Claude Doc de regras
(artefato BAKVVnLRhdrXLUnnvVxW4n). Implemente o comportamento mais conservador e diga ao
usuário o que ficou pendente.

### 8. Fechar
Commit em português descrevendo a seguradora ("Nova seguradora: X (testada no portal real)"),
push, e reinicie o painel se `painel/` mudou.

## Lições dos portais já feitos

- **Chrome do sistema**: o Chromium do Playwright vem incompleto nesta máquina (antivírus);
  o robô usa `CHROMIUM_EXECUTAVEL`. Use sempre `config.CHROMIUM_EXECUTAVEL` nos scripts.
- **Página precisa carregar toda antes do login** (Suhai dava "Sessão inválida"): use
  `esperar_carregar(page, ...)` e `press_sequentially` com `delay` em campos com máscara.
- **Login em duas telas** (Bradesco: CPF/CNPJ, depois usuário+senha): campo extra no `.env`
  (`BRADESCO_CPF_CNPJ`). Pergunte ao usuário quantos campos o login tem quando o vídeo não mostrar.
- **Senha expirada / tela "Proteja sua conta"**: falha de login às vezes é só senha vencida —
  peça ao usuário para atualizar no portal e no `.env`.
- **Links sem papel acessível**: use `page.locator("a").filter(has_text=...)`.
- **Listas que não são `<table>`** (Akad: `.list__row`): leia por classe/`data-testid`.
- **Relatórios em fila**: guarde os ids existentes antes de gerar, depois recarregue a página a
  cada 10–15 s até a linha nova ficar disponível (limite ~10 min).
- **`cabecalho_com` em `ler_tabela`** precisa do texto exato de uma coluna do cabeçalho quando o
  arquivo tem linhas de título antes da tabela.
- **CSV com `sep=` na 1ª linha** (Akad): remova a linha antes de ler.
- **Portal que exporta menos do que a tela mostra** (Novo): compare o total da tela com o
  arquivo e avise no log.
- **Busca que às vezes volta vazia por lentidão** (Zurich): repetir algumas vezes antes de
  concluir; sem resultado depois das tentativas, marcar ERRO em vez de 0 parcelas.
- **Portal com duas marcas** (Yelum/Aliro): a coluna SEGURADORA pode variar por produto.
- Formas de pagamento são padronizadas para CARTÃO / DÉBITO / PIX / BOLETO.
