# Links internos e formatação no editor (CKEditor do SEI)

Conferido em SEI 4.0.x. Tudo abaixo é comportamento do próprio editor — vale para qualquer instalação.

## O link de documento é um marcador, não uma URL

O botão **Inserir Link SEI** (`cke_button__linksei` → comando `linkseiDialog`) insere um marcador que o
SEI resolve na renderização. O diálogo tem **um campo só** ("Protocolo"), validado por
`CKEDITOR.dialog.validate.SEI()`, e o que ele grava **não tem `href`**:

```html
<span contenteditable="false" data-cke-linksei="1" style="text-indent:0px;">
  <a id="lnkSei<id_protocolo>" class="ancora_sei" style="text-indent:0px;"><nº do protocolo></a></span>
```

- Só aceita **número de protocolo** (processo, ou documento externo que tenha protocolo). Documento
  interno gerado (número sequencial, sem protocolo) **não** aceita esse link e fica texto.
- `lnkSei<X>` guarda o **id interno do protocolo**, que não é o número formatado nem o número do
  processo. A URL com `infra_hash` só existe na renderização; esse hash é do **servidor**, não da
  sessão, então o link continua válido em documento assinado por terceiros.
- Em muitos fluxos o id do protocolo é o mesmo id do nó da árvore (`a.infraArvoreNo` → `id="anchor<id>"`),
  legível sem abrir o documento:

```python
js("""JSON.stringify([...document.getElementById('ifrArvore').contentDocument
  .querySelectorAll('a.infraArvoreNo')].map(a=>({t:a.innerText.slice(0,45), id:a.id.slice(6)})))""")
```

## Resolver número → id sem abrir o diálogo

O diálogo faz a resolução por baixo: põe o número em `window._procedimento` e chama o
`objAjax` da página do editor. O id sai em `window._idProtocolo` e o número formatado em
`window._protocoloFormatado`.

```javascript
window._procedimento = '<nº do protocolo>';
window._idProtocolo = '';
objAjax.executar();          // chamada síncrona; preenche as variáveis acima
```

- O endpoint é `controlador_ajax.php?acao_ajax=protocolo_link_editor` com POST `idProtocoloDigitado`,
  `idProcedimento` e `idDocumento`.
- **`fetch`/`XMLHttpRequest` direto nesse endpoint falha** (`NetworkError`, mesmo same-origin): o
  caminho que funciona é o `objAjax`, que já carrega o `infra_hash` da carga da página. Hash é por
  carga — recarregar o editor antes de uma leva de resoluções.
- O diálogo **não** abre por `execCommand('link')` nem por `.cke_button__linksei.click()` (se não há
  diálogo, o clique foi no elemento errado). Os comandos disponíveis saem de
  `Object.keys(CKEDITOR.instances[<inst>].commands)` — o nome é `linkseiDialog`.

## Fallback: abrir o alvo dentro do SEI por `infraTooltipMostrar`

Quando o alvo não tem protocolo, ou quando se quer um link para processo no meio do texto:

```html
<a href="#" onclick="infraTooltipMostrar('Processo SEI nº <nº do protocolo>','Clique para abrir o
 processo',500,'controlador.php?acao=documento_visualizar&id_documento=<id_protocolo>'); return false;"
 title="<nº do protocolo>"><nº do protocolo></a>
```

- `infraTooltipMostrar(conteúdo, título, largura, url)` abre o alvo dentro do SEI herdando sessão e
  `infra_hash`; `infraTooltipAbrir(this)` é a variante que lê a URL do próprio elemento. Processo e
  documento usam a mesma função — muda só `id_procedimento=` × `id_documento=`.
- As funções `infraTooltip*` só existem na página do SEI: HTML aberto fora (`file://`) não resolve o
  clique. É esperado.
- **Nunca deixar link http cru com `target="_blank"` no corpo.** Depois de gravar assim, clicar no nó
  da árvore deixa de carregar o documento no `ifrVisualizacao`/`ifrArvoreHtml` e o `editarConteudo`
  trava — a árvore responde, nada abre.
- Linkar só o que se conhece o id. Número sem id confirmado fica texto: inventar `id_documento` gera
  link que não abre e, pior, parece conferido.

## Preservar e conferir

- Ao reescrever parágrafo (inclusive via `setData`), **preservar os `<a>`**: trocar o texto apaga a
  referência. Em documento novo, montar o corpo já com as âncoras.
- Conferir de verdade = abrir o documento salvo e ler os `a.ancora_sei` renderizados (contagem e id de
  cada um). Id errado vira texto sem href.

## `style` inline em tabela sobrevive ao salvar

O salvar do SEI preserva `style` inline em `<table>`, `<colgroup>`/`<col>`, `<th>` e `<td>` — então dá
para estilizar de verdade em vez de usar `border=1`/`bgcolor` do modelo:

- `border-collapse:collapse; width:100%` na tabela;
- larguras por `<colgroup><col style="width:..%">`;
- cabeçalho `background-color` escura com `color:#fff` e `font-weight:bold`;
- bordas finas por célula, `padding` de 5–7px, zebra nas linhas pares;
- alinhamento pela classe `Tabela_Texto_*` no `<p>` **dentro** da célula (não trocar por `align`).

Conferir que sobreviveu = reler o HTML renderizado do documento e contar `border-collapse`, `colgroup`
e a cor do cabeçalho; se voltaram `border`/`bgcolor`, o CSS foi sanitizado.
