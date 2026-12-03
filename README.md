# Robô de Inadimplência — Morais Corretora

Entra nos portais das seguradoras, baixa o relatório de parcelas em aberto e junta tudo em
**uma única planilha Excel** (`saidas/CONTROLE_INADIMPLENCIA_AAAA-MM-DD.xlsx`).

**Etapa 1 (atual):** extração + planilha consolidada.
**Etapa 2 (futura):** cobrança automática via WhatsApp (Digisac).

| Seguradora | Como o robô busca | Situação |
|---|---|---|
| Allianz (AllianzNet) | Gestão de Inadimplentes → Gerar Planilha (CSV) | ✅ testada no portal real |
| Tokio Marine (Portal Parceiros) | corretora **32904** → Clientes inadimplentes → todos os ramos → EXCEL | ✅ testada no portal real |
| EZZE | aceita o aviso de cookies → Minha gestão → Parcelas em atraso → Download | ✅ testada no portal real |
| HDI (HDI Digital) | Parcela → vencimento dos **últimos 30 dias** → Tipo **ATRASADAS** → Buscar → lê a tabela da tela (não há Excel) | ✅ testada no portal real |
| Yelum / Aliro | Gestão de Parcelas (aceita o termo LGPD) → "Atrasadas" (até ontem) + "A Vencer" (hoje até +15 dias) com vencimento original já passado → Exportar Excel | ✅ testada no portal real |
| MAPFRE (MAPFRE Negócios) | código interno TODOS → Parcelas dos Clientes → "Vencida" (últimos 30 dias) + "A vencer" reprogramadas (hoje até +14 dias) → exportar CSV | ✅ testada no portal real |
| Suhai (i4pro) | Relatórios → Impressão de 2ª Via → "Parcelas Pendentes Corretor" → Exportar Excel (XLSX) | ✅ testada no portal real |
| Zurich (Espaço Parceiros) | Parcelas vencidas (últimos 30 dias) → Buscar → Exportar XLS (descarta as já pagas) | ✅ testada no portal real |
| Novo Seguros (Portal do Corretor) | botão "Vencidos" → Exportar para Excel (período de lançamento: últimos **15 dias**, máximo do portal) | ✅ testada no portal real |
| Akad (Akad Digital) | Relatórios → Inadimplentes / Todas parcelas em atraso → Gerar relatório → atualiza a página até liberar → Baixar (CSV) | ✅ testada no portal real (sem atrasos no dia) |
| Bradesco (Portal de Negócios) | AUTO → Parcelas em Atraso → Relatórios → Solicitar relatório (**30 dias**, XLS, somente hoje) → Baixar | ✅ testada no portal real |

EZZE, HDI e Yelum bloqueiam acessos de fora do Brasil / automatizados vindos de servidores,
por isso o robô precisa rodar no computador do escritório.

Particularidades dos portais (já tratadas pelo robô):
- **HDI**: o portal não aceita período maior que 30 dias, por isso a HDI busca só os últimos 30 dias
  (não usa `DIAS_RETROATIVOS`).
- **Yelum**: no filtro "Atrasadas" as datas precisam ser menores que hoje (a busca vai até ontem).
  Do filtro "A Vencer" só entram parcelas **PIX ou BOLETO** com vencimento original já passado
  (ficaram em aberto e a seguradora reprogramou). Nelas, VENCIMENTO é o vencimento original
  (conta os dias em atraso) e **DATA LIMITE** é o vencimento reprogramado (prazo para pagamento).
- **EZZE**: o login só funciona depois de aceitar o aviso de cookies essenciais.
- **MAPFRE**: fecha o aviso "Informação de proteção de dados" (só informativo) e escolhe o código
  interno TODOS. Das reprogramadas entram todas; VENCIMENTO = vencimento original e
  DATA LIMITE = vencimento reprogramado.
- **Suhai**: o login precisa da página totalmente carregada (senão dá "Sessão inválida").
- **Zurich**: o "XLS" exportado é na verdade uma tabela HTML; parcelas "Pago"/"Aprovado" são descartadas
  ("Aprovado" conta como pago).
- **Bradesco**: login em duas telas — `BRADESCO_CPF_CNPJ` na 1ª, `BRADESCO_USUARIO`/`BRADESCO_SENHA` na 2ª.
  Recusa os cookies não necessários, clica "Mais tarde" no aviso de senha expirando e fecha o banner.
  O relatório é gerado pelo portal (fila) e baixado quando fica "Finalizado"; vem sem CPF/CNPJ e
  já traz a DATA LIMITE. Por enquanto só o ramo AUTO (é o que o vídeo mostra).
- **Novo**: a lista "Vencidos" são propostas de renovação com cobrança vencida. VENCIMENTO = vencimento
  da cobrança e DATA LIMITE = validade da proposta. A exportação só aceita 15 dias de lançamento; se a
  tela mostrar mais vencidos do que a planilha trouxe, o robô avisa no log.
- **Akad**: após o login aparece "Proteja sua conta"; o robô clica "Continuar sem proteção" (orientação
  da equipe). Sem inadimplentes o CSV vem só com `sep=,` (0 parcelas). As colunas do CSV com atrasos
  ainda não foram vistas — o robô reconhece nomes prováveis e mostra o erro com as colunas se não bater.

Regras confirmadas com a equipe em 27/11/2026: MAPFRE mantém todas as reprogramadas; Yelum e MAPFRE
seguem regras separadas; parcelas que vencem hoje entram (0 dias de atraso); períodos mantidos.

Como o portal da Yelum traz as duas marcas, a coluna SEGURADORA sai como **YELUM** ou **ALIRO**
conforme o produto. Formas de pagamento são padronizadas para CARTÃO / DÉBITO / PIX / BOLETO.

## A planilha gerada

- **Resumo**: uma linha por seguradora com a situação da extração (OK/ERRO), a quantidade de parcelas e o valor total.
- **Inadimplência Consolidada**: uma linha por parcela em aberto.
  - As primeiras colunas seguem o modelo da equipe (com APÓLICE e CPF/CNPJ separadas):
    `SEGURADORA, SEGURADO, APÓLICE, CPF/CNPJ, PAGAMENTO, PARCELA, VENCIMENTO, PRODUTOR, NOVA DATA, CONTATO, DATA LIMITE`.
    PAGAMENTO (com lista CARTÃO/DÉBITO/PIX/BOLETO), PRODUTOR, NOVA DATA, CONTATO e DATA LIMITE saem em branco para a equipe preencher.
  - Depois vêm as colunas extras trazidas pelo robô (cabeçalho num azul mais claro):
    `TELEFONE, SITUAÇÃO, RECIBO, RAMO, DIAS EM ATRASO, VALOR, PREV. CANCELAMENTO, COMISSÃO`.
  - Segurado repetido fica destacado em rosa, como no modelo.

## Painel web

Um site para acompanhar tudo num lugar só, aberto pelo navegador:

- **Extração de hoje**: se cada seguradora foi extraída com sucesso, deu erro (com o motivo) ou não rodou, mais um histórico dos últimos 14 dias.
- **Visão geral**: total em aberto e quantas parcelas estão perto de cancelar. Clicar num indicador filtra a tabela.
- **Parcelas em aberto** com filtros: busca por nome/CPF/recibo, seguradora, ramo, **risco de cancelamento**, "cancela em até X dias" e "atraso mínimo". Dá para ordenar por qualquer coluna e exportar o resultado para o Excel.
- **Saíram da lista**: parcelas que estavam na extração anterior e sumiram (provavelmente pagas).
- **Documentos extraídos**: histórico, por dia, dos relatórios exatamente como vieram de cada
  seguradora (ou como foram importados), com horário, origem (robô, reprocesso, importação manual),
  parcelas e valor. Clique na data para abrir e baixar o arquivo de qualquer seguradora ou a planilha
  consolidada do dia — para consulta ou auditoria. Os arquivos ficam em `downloads` e `saidas`.
- Botão **Atualizar agora**, que roda o robô na hora.
- Botão **↻ Reprocessar** no card de uma seguradora que deu erro hoje: tenta de novo só ela.
  As demais entram na planilha do dia com os arquivos já baixados (equivale a
  `executar.bat --reprocessar hdi`).
- Botão **⇪ Importar** no mesmo card: para quando o robô não consegue. A equipe baixa o relatório
  manualmente no portal (o mesmo arquivo que o robô baixaria) e envia pelo painel; ele passa pela
  mesma conversão e a seguradora entra na planilha do dia, no histórico e no painel como se o robô
  tivesse baixado (origem "importacao"). Yelum e MAPFRE aceitam o 2º arquivo (A Vencer /
  reprogramadas). A **HDI** não exporta: com o resultado da busca na tela Parcela, salve a página
  no Chrome com **Ctrl+S → "Página da Web, arquivo único" (.mhtml)** e envie (até 3 páginas de
  resultado).

Classificação de risco (pela data prevista de cancelamento informada pela seguradora):

| Risco | Regra |
|---|---|
| Prazo vencido | a data prevista de cancelamento já passou |
| Crítico | cancela em até 7 dias |
| Atenção | cancela em 8 a 15 dias |
| Monitorar | mais de 15 dias |

Se uma seguradora não informar a data de cancelamento, o risco é calculado pelos dias de atraso
(60+ crítico, 30+ atenção).

**Como abrir:** dois cliques em `painel.bat` (deixe a janela aberta). No próprio computador:
http://localhost:8050. Nos outros computadores do escritório: `http://<ip-do-computador>:8050`.
Defina `PAINEL_USUARIO` e `PAINEL_SENHA` no `.env`. Sem senha, o painel só abre no próprio computador.

O histórico fica em `dados/inadimplencia.db` (não vai para o GitHub).

## Instalação (uma vez, no computador do escritório com Windows)

1. Instale o **Python 3.12+** em https://www.python.org/downloads/ e marque **"Add Python to PATH"**.
2. Copie esta pasta para o computador (ex.: `C:\RoboInadimplencia`).
3. Dê dois cliques em **`instalar.bat`**.
4. Abra o arquivo **`.env`** no Bloco de Notas e preencha o usuário e a senha de cada seguradora e a senha do painel.
   > O `.env` fica só nesse computador e nunca vai para o GitHub.

## Uso

- Dois cliques em **`executar.bat`** rodam todas as seguradoras.
- Para **ver o navegador trabalhando** (útil no 1º teste), coloque `NAVEGADOR_OCULTO=false` no `.env`.
- Para rodar só uma: `executar.bat allianz`
- Para converter um relatório que já foi baixado manualmente:
  `executar.bat --arquivo allianz=C:\Users\...\Downloads\GESTAO_DE_INADIMPLENTES.csv`

Quando dá erro, o robô salva um **print da tela** e um **log** na pasta `logs\`, e a aba *Resumo* mostra quais seguradoras falharam.

Se aparecer o erro `BrowserType.launch: spawn UNKNOWN` (o Chromium baixado pelo `instalar.bat`
veio incompleto — o antivírus costuma bloquear), use o Google Chrome do computador:
`CHROMIUM_EXECUTAVEL=C:\Program Files\Google\Chrome\Application\chrome.exe` no `.env`.

## Rodar sozinho todo dia (Agendador de Tarefas do Windows)

1. Menu Iniciar → **Agendador de Tarefas** → *Criar Tarefa Básica*.
2. Nome: `Robô Inadimplência`. Disparador: **Diariamente**, ex.: 07:00.
3. Ação: *Iniciar um programa* → selecione `executar.bat`. Em "Iniciar em", coloque a pasta do robô.
4. Nas propriedades da tarefa, marque **"Executar estando o usuário conectado ou não"**.

O computador precisa estar ligado no horário agendado.

## Como funciona (Allianz)

Repete o caminho que a equipe faz manualmente:
Gestão → Financeiro → Gestão de Parcelas → aba *Gestão de Inadimplentes* →
Status *Inadimplente*, vencimento dos últimos `DIAS_RETROATIVOS` dias (padrão 90) até hoje →
*Pesquisar* → *Gerar Planilha*.

Detalhes técnicos: a tela de parcelas é um sistema antigo dentro de um iframe (`/drbl13/`);
os campos usados são `#status` (valor `1` = Inadimplente), `#dtInicio`, `#dtFim`,
`#cmdPesquisar` e `#cmdGerarArquivo`. O CSV vem com `;`, uma linha em branco no topo
e CPF no formato `="00000000000"` — tudo tratado na leitura.

## Adicionar uma nova seguradora

1. Criar `robo/seguradoras/<nome>.py` com uma classe que tenha `baixar(page)` e `normalizar(arquivo)` (use `allianz.py` como modelo).
2. Registrar em `robo/seguradoras/__init__.py`.
3. Adicionar `<NOME>_USUARIO` / `<NOME>_SENHA` no `.env` e no `.env.example`.
