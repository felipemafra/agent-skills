# Navegação e extração no SEI 4.x (vale em qualquer instalação)

## Identificadores estáveis

| Elemento | Uso |
|---|---|
| `#lnkInfraUnidade` | topo: unidade atual (duplicado no DOM — pegue o visível) |
| `controlador.php?acao=infra_trocar_unidade&infra_sistema=…&infra_unidade_atual=…&infra_hash=…` | lista "Unidades com Permissão" (radios `input[name=chkInfraItem]`) |
| `controlador.php?acao=procedimento_controlar` | tela "Controle de Processos" (caixa) |
| `#tblProcessosRecebidos` / `#tblProcessosGerados` | visão **resumida** (2 colunas: processo + atribuição) |
| `#tblProcessosDetalhado` | visão **detalhada** |
| `trocarVisualizacao('D')` / `('R')` | alterna resumida ↔ detalhada |
| `ifrArvore` / `ifrVisualizacao` | frames do processo aberto |
| `verMeusProcessos`, `verHistorico`, `infraAcaoPaginar('+',0,'Infra',null)` | filtros do topo e paginação |
| `table.infraTable` + `<caption>` | padrão de tabela; o caption traz "N registros" |

## `infra_hash`: a regra de ouro

Toda URL de ação carrega um `infra_hash` **por sessão e por origem**. URL montada à mão
devolve "Link sem assinatura" e derruba a sessão. Sempre partir de um link/`onclick` da
página atual:

```python
onclick = page.get_attribute("#lnkInfraUnidade_visivel", "onclick")
url = re.search(r"href='([^']+)'", onclick).group(1)
page.goto(base + "/sei/" + url)
```

## Mundo isolado × mundo principal

Sob CDP, avaliar em `Page.createIsolatedWorld` é bom para **ler DOM** e péssimo para
**chamar função da página**: `trocarVisualizacao`, `verMeusProcessos`, `verHistorico` e
`document.frmLogin.submit()` existem só no mundo principal e voltam
`ReferenceError: … is not defined`. Sintoma clássico: "a visão detalhada não abre" (e o
`try/catch` engole o erro). Com Playwright, `page.evaluate` já roda no mundo principal.

## Armadilhas de Playwright no SEI

- **`page.click("text=Controle de Processos")` falha** quando há mais de um link com esse
  texto (strict mode) — e falha silenciosa dentro de `try/except`. Clique pelo elemento:
  pegue os `<a>`, filtre por `offsetParent !== null`, leia o `href` do `onclick` e navegue.
- **`Page.evaluate: Execution context was destroyed`** acontece sempre que você avalia JS
  logo depois de disparar navegação. Envolva em helper com retry (3–4 tentativas de ~1 s).
- **Troca de unidade só se confirma pelo texto do topo** (`#lnkInfraUnidade`). Dormir 6 s e
  assumir que trocou é como ler a unidade anterior e achar que leu a nova; espere até 25 s
  e, se não mudou, reabra a tela de troca (o `infra_hash` e os radios da página anterior
  morreram) e tente de novo.
- Depois de trocar de unidade, a página **não** é a caixa: é preciso abrir o Controle de
  Processos e forçar `trocarVisualizacao('D')`, esperando a `#tblProcessosDetalhado`
  existir (até ~20 s). Tabela ausente = diagnóstico (URL, título, ids de `table`,
  captions), não "vazio".

## Caixa de processos

1. Clique em **Controle de Processos**.
2. Visão detalhada: `trocarVisualizacao('D')`, depois ler `#tblProcessosDetalhado`.
3. **Mapeie as colunas pelo texto do cabeçalho**, não por índice: a mesma tabela lógica
   aparece com 11, 14 ou mais colunas dependendo da instalação e até da tela (medido numa
   mesma instância: 14 na caixa da unidade e 11 na lista de atribuídos), e a posição de
   "Marcadores"/"Anotação" muda. Índice fixo quebra silenciosamente (lê a coluna errada).
4. Total confiável: o `<caption>` ("N registros") — não o número de `<tr>`, que inclui
   linhas de agrupamento.
5. Paginação: `infraAcaoPaginar('+',0,'Infra',null)`; some com a página se houver erro de
   JS anterior — paginar depois de qualquer `ReferenceError` no console não avança.

## "Ver processos atribuídos a mim"

- O item existe no menu lateral/topo do Controle de Processos, **não** vem no HTML da
  caixa por simples GET; precisa ser clicado na página já autenticada.
- Filtra por designação ao usuário logado, dentro da **unidade atual** — não é global:
  para ver tudo, percorra as unidades (é o que `sei_atribuidos.py` faz).
- Unidade sem nada designado devolve **`tabelas: 0`, `captions: []`** e nenhuma linha;
  `trocarVisualizacao('D')` responde `ok` e não cria tabela. Isso é vazio, não falha —
  registre "nenhum atribuído", nunca "erro".
- Trocar de unidade em lote: reler a tela de troca **a cada iteração**. Os radios e o
  `infra_hash` daquela página morrem na primeira navegação; reaproveitar o `id` do radio
  da iteração anterior clica em nada e o sintoma é ler a mesma unidade várias vezes
  achando que leu todas. Confirme a troca pelo texto de `#lnkInfraUnidade` antes de
  seguir.

## Documentos e edição

- Processo aberto: `ifrArvore` (árvore) + `ifrVisualizacao` (documento). Trocar de frame
  é obrigatório antes de ler o conteúdo.
- Editor do SEI é `iframe` com `contenteditable`; escrita programática exige eventos
  `input`/`keyup` para o contador de páginas e o "salvar" reagirem.
- PDFs gerados pelo SEI têm camada de texto; extraia por `pdf_streams.py` em vez de OCR.
- **Assinar é ação irreversível**: pare e peça confirmação explícita, sempre.
