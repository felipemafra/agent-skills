---
name: consulta-processual-judicial
description: "Consultar processo judicial por número ou CPF."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [judicial, processos, trf1, trf2, datajud, cnj, captcha]
    category: productivity
    related_skills: [grounded-citations, pdf]
---

# Consulta processual judicial (status, andamento, prazo)

Responder "qual o status do meu processo" sem inventar: cada fonte abaixo só sabe responder uma
pergunta, e a primeira que o usuário costuma não ter é justamente a chave de tudo.

## When to Use

- "Qual o andamento/status do meu processo no TRF1 / TRF2 / TJ?"
- "Tenho um processo contra X, como está?"
- "Consulta com meu CPF" — pergunte o número **mesmo que** o usuário ofereça o CPF.

## Procedimento

1. **Peça o número do processo antes de gastar rodada.** Formato CNJ `NNNNNNN-DD.AAAA.J.TR.OOOO`
   (TRF1 = `.4.01.0000`, TRF2 = `.4.02.0000`). Com o número, DataJud e a consulta pública respondem
   em uma chamada cada; sem ele a busca por nome/CPF é captcha, sobrecarga e resultado ambíguo.
2. **DJEN/Comunica PJe (CNJ) — a rota sem captcha e com o TEXTO dos atos.** Para saber *o que foi
   decidido* (não só que houve um movimento), consulte o Diário de Justiça Eletrônico Nacional antes
   de qualquer portal de tribunal:
   ```bash
   curl -s "https://comunicaapi.pje.jus.br/api/v1/comunicacao?numeroProcesso=5029893-68.2026.4.02.5101&itensPorPagina=20" \
     -H "accept: application/json" -A "Mozilla/5.0"
   ```
   Aqui o número vai **com máscara e pontuação**. Devolve `items[]` com `data_disponibilizacao`,
   `tipoComunicacao`, `nomeOrgao` e `texto` — e o `texto` costuma trazer o **inteiro teor**: sentença,
   despacho, ementa/voto do acórdão, extrato de ata de sessão, pauta. É a única fonte pública que diz
   *por quanto* e *com qual fundamento* o recurso foi julgado. Recorte receita e parsing em
   `references/djen-comunica-pje.md`.
   **Sem o número (ou para achar o número novo depois da remessa) a mesma API busca por nome da parte:**
   ```bash
   curl -s "https://comunicaapi.pje.jus.br/api/v1/comunicacao?nomeParte=LUIZ+FELIPE+MARSIGLIA+MAFRA&siglaTribunal=TJRJ&itensPorPagina=20" \
     -H "accept: application/json" -A "Mozilla/5.0"
   ```
   Devolve `numero_processo` (só dígitos), `numeroprocessocommascara`, `nomeOrgao`, `nomeClasse` e a
   lista `destinatarios` (nome + polo) para você confirmar que é o caso certo. É a via mais rápida para
   "tenho um processo contra X, como está?" quando o usuário não sabe o número, e a única que revela
   processo recém-distribuído em outro ramo/tribunal. Confirme sempre pelo par réu + classe.
3. **DataJud (CNJ) por número** — API pública, sem login:
   ```bash
   curl -s -X POST "https://api-publica.datajud.cnj.jus.br/api_publica_trf2/_search" \
     -H "Authorization: APIKey cDZHYzlZa0JadVREZDJCendQbXY6SkJlTzNjLV9TRENyQk1RdnFKZGRQdw==" \
     -H "Content-Type: application/json" \
     -d '{"size":1,"query":{"match":{"numeroProcesso":"00000000020264020000"}}}'
   ```
   Trocas: `api_publica_trf1` … `api_publica_tjRJ`. `numeroProcesso` vai só com dígitos.
   Traz `tramitacaoAtual`, `movimentos`, `assuntos`, `orgaoJulgador`. **Não indexa CPF**: consulta por
   nome de parte (`query_string`/`match` em `partes.nome`) devolveu 429 (fila cheia) ou 0 hits — não
   é caminho para "ache meus processos".
4. **Certidão Unificada CJF pelo CPF** (`certidao-unificada.cjf.jus.br`) — serve para provar
   **ausência de processo criminal**, e só: o PDF sai como "Certidão Judicial Criminal Negativa"
   listando as bases criminais do TRF consultado. **Não** lista cível, tributário nem trabalhista.
   Leia o PDF antes de citá-la; dizer "está tudo limpo no TRF" a partir dela é erro grave.
5. **e-Proc do TRF2 aceita CPF** — consulta pública:
   `https://eproc-consulta.trf2.jus.br/eproc/externo_controlador.php?acao=processo_consulta_publica`.
   Campos: Nº do processo, chave, **nome da parte**, OAB e **CPF** (radio "Pessoa Física"). Os `name`
   dos inputs são aleatórios por sessão (`txtNum<hash32>`, `txtStr<hash32>`, `txt<hash31>`) — nunca
   reutilize o seletor de uma chamada anterior; localize pelo rótulo `CPF` e pelo tipo.
6. **TRF1 usa PJe** (`pje1g.trf1.jus.br/consultapublica`) — mesma lógica de captcha.
7. **Captcha é barreira de handover, não de permissão.** As consultas públicas usam Cloudflare
   Turnstile: submetidas de navegador automatizado recebem "Confirme que é humano" → **"Falha na
   verificação"** e a consulta não anda. Não insista na mesma sessão nem troque de biblioteca:
   a página tem de ser resolvida num navegador visível. Duas saídas, nesta ordem:
   a) **peça o número** e vá de DataJud;
   b) **abra a página numa janela visível para o usuário** (Edge/Chrome com `--new-window "<url>"`,
      ou o Firefox dele) e peça que resolva o captcha; ao terminar, capture a janela e leia o
      resultado. Teclado nesses pontos exige `delivery_mode='foreground'` — entregue a janela a ele
      em vez de tentar digitar por trás.
8. **Feche com fonte e data.** Reporte por processo: última movimentação (data + descrição), órgão
   julgador, e prazo em aberto se houver. Sem consulta concluída, diga "não consultado" e o motivo.
   Nunca preencha andamento por analogia com outro processo do mesmo assunto.

## Armadilhas

- **DataJud defasado não é DataJud vazio.** Processo julgado em sessão pode aparecer no índice só com
  `Distribuição` — o tribunal não devolve `failed` nenhum, `hits: 1`, e um movimento só. Antes de
  dizer "nada aconteceu desde a distribuição", cruze com o DJEN: a ata de sessão e a ementa estão lá
  no dia seguinte à publicação, enquanto o índice pode ficar semanas atrás.
- **Monte o `numeroProcesso` com 20 dígitos e confira a conta.** `NNNNNNN`+`DD`+`AAAA`+`J`+`TR`+`OOOO`
  truncado (ex.: esquecer o `4` de `J`) devolve `_shards.failed: 0` e `hits: 0` — resposta íntegra e
  falsa. Some os grupos antes de enviar; `failed: 0` com 0 hits só vira conclusão depois dessa conta.
- **`processual.trf1.jus.br` devolve 403 "Just a moment..." e Turnstile mesmo com número na URL.** Não
  insista no `curl` nem espere o desafio passar sozinho no navegador automatizado: é handover (passo 7)
  ou DJEN.
- **Consulta de 3–4 números em série estoura o limite de `execute_code` (300 s)** com os sleeps de
  retry. Grave um `.py` na scratch, rode com `terminal(background=True, notify=True)` escrevendo em
  arquivo, e leia o arquivo: cada tentativa fica registrada e um timeout não apaga o progresso.
- **Número é por grau, e o processo remetido troca de número.** Decisão que anula a sentença por
  incompetência não gera coisa julgada contra o autor: a causa recomeça na Justiça estadual, com nova
  distribuição e novo número — não procure o número federal no índice do TJ. Ache o novo número (e a
  vara) por `nomeParte`+`siglaTribunal` no DJEN; enquanto não houver `Lista de distribuição` no novo
  ramo, diga "ainda sem número estadual" em vez de deixar a frente em aberto.
- **Um mesmo autor pode ter MAIS de um processo novo no mesmo ramo.** A busca por `nomeParte` pode
  devolver dois números com a mesma parte ré em varas diferentes (competência comum x Fazenda Pública)
  e datas de distribuição vizinhas. Listar todos, dizer qual tem ato próprio e pedir ao usuário/advogado
  para confirmar se são duas ações ou distribuição equivocada — não esconda o segundo para não
  "complicar" a resposta.
- **Antes de anunciar data-limite, cheque recesso e feriados.** O prazo em dias úteis conta do primeiro
  dia útil seguinte à `data_disponibilizacao` do DJEN, pulando feriado (ex.: 08/12 em RJ) e a suspensão
  do recesso forense (20/12–06/01, Lei 5.010/66 art. 62, I; alguns tribunais vão até 20/01). Calcule
  numa linha de código e diga a premissa; ato ordinatório de 15 dias publicado em dezembro vence em
  janeiro, não no Natal.
- **Intimação para comprovar hipossuficiência é prazo de risco real.** O ato traz lista fechada de
  documentos (DIRPF, faturas de cartão, extratos de 2 meses) e adverte que não comprovar = indeferimento
  da gratuidade. Quando o usuário tem renda alta, diga na cara que a gratuidade provavelmente cairá e
  que custas/honorários passam a correr, em vez de só reportar o prazo.
- **Não peça ao usuário print da barra de endereço** para capturar um `code`/token: a captura corta o
  valor na largura da janela. Use captura por loopback (servidor em `127.0.0.1`) quando o serviço
  permitir redirect configurável.
- **Certidão negativa criminal não é certidão de "nada consta" cível** — ver passo 3.
- **CPF não é chave de busca universal**: cada tribunal expõe (ou não) essa consulta na própria
  interface; não existe agregação pública por CPF.
- **DataJud sobrecarrega**: 429 com `es_rejected_execution_exception` é normal em horário comercial —
  espere e repita com `size` pequeno; não conclua "processo não existe" a partir de 429.
- **Valide `_shards.failed` antes de acreditar em `total`/`hits`.** Com shards falhando a mesma resposta
  pode trazer `total: 1` e `hits: []`, e `total: 0` de índice quebrado não é "não existe". O índice do
  **TRF1** é o que mais falha (3 de 7 shards rejeitados numa consulta por `numeroProcesso`). Aceite só
  quando `failed == 0`; senão repita.
- **Retry em shell com `curl` + parsing inline se perde em silêncio:** JSON inválido ou vazio vira
  arquivo de 0 byte e o relatório sai "sem dados" sem erro. Use script Python com `urllib`, `try` por
  tentativa e critério explícito de aceite (`failed == 0 and hits`).
- **Índice degradado → a página do tribunal é a fonte melhor:** a tela de consulta pública mostra
  movimentação e partes que o DataJud ainda não indexou. Registre fonte e data da leitura.
- **Processo que muda de ramo** (federal → estadual): quem informa é a decisão de declínio de
  competência nos `movimentos`; confirme ali antes de dizer "foi transferido".
- **Decidir o declínio não é remeter.** A remessa só é expedida depois do **trânsito em julgado** da
  decisão que declina competência; enquanto houver prazo de recurso/embargos os autos ficam no
  tribunal federal. "Não aparece no TJ" é, na maioria dos casos, *ainda sem trânsito* — não atraso de
  cartório. Separe os dois estados antes de sugerir cobrança, e peça a data do acórdão + a certidão de
  trânsito. Tribunal não profere sentença: o documento é o **acórdão** (pedir "certidão de sentença" à
  secretaria só gera ruído).
- **Busca por CPF no TJ: "nenhum registro encontrado" costuma ser filtro, não inexistência.** A
  consulta exige origem, comarca, competência, ano inicial/final e ainda tem o checkbox "somente
  processos em andamento". Refaça sem comarca, sem competência e com o checkbox desmarcado antes de
  afirmar que o processo não existe ali; e lembre que autuação de processo remetido leva dias.
  Competência provável depende da parte: **sociedade de economia mista → Justiça Estadual comum
  (Cível)**; Fazenda Pública só se houver intervenção da União ou ato de autoridade federal.

## Verification

- [ ] Cada status relatado veio de uma consulta que retornou dados, com data da consulta.
- [ ] CPF usado apenas onde o tribunal oferece esse campo; nenhuma inferência de que "não há processo".
- [ ] Se houve handover de captcha, está dito que o usuário resolveu e que a leitura é da tela.
- [ ] O *resultado* do julgamento (dispositivo, não só o movimento) saiu do DJEN ou do inteiro teor;
      se não saiu, isso está dito como lacuna.
- [ ] `numeroProcesso` conferido com 20 dígitos antes de aceitar `hits: 0`.
