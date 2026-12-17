# Editar documento do SEI no editor e provar a gravação

Referência carregada sob demanda. Vale para qualquer instalação do SEI 4.x — o editor é o
mesmo produto (`acao=editor_montar` + CKEditor), independente do órgão. O que muda por
instalação (unidades, marcadores, item do cofre) não entra aqui.

## 1. Abrir o editor

- A URL do editor **sai do clique na âncora do documento dentro de `ifrArvore`**, nunca de URL
  montada à mão (ver "hash por ação", §7).
- Se a página aberta não expõe o link direto, o `href` aparece literal em páginas de fora
  (`acoes` do tipo `arvore_visualizar`), onde o JS faz `location.href = 'controlador.php?acao=editor_montar…'`.
  Extraia com `location\.href\s*=\s*'([^']*editor_montar[^']*)'`, troque `&amp;` por `&` e
  **abra como aba própria** — não carregue o editor dentro de um iframe: ali `typeof CKEDITOR`
  fica `undefined` porque o iframe não tem main world acessível à avaliação de JS.
- `typeof CKEDITOR === 'undefined'` na aba certa significa que aquela aba é a página **antiga**
  (o editor ainda não montou). Espere pelo editor, não conclua "editor não existe".

## 2. Escolher a instância do CKEditor

- Um documento tem **mais de uma instância** (corpo, folha, rodapé). Escolha a do corpo pela
  **maior `getData().length` entre as editáveis** — ids (`txaEditor_NNNN`) e tamanhos mudam por
  documento e por tipo.
- Exceção: documento nascido de tipo **com modelo** tem o texto do modelo numa instância própria
  que pode ser **menor** que o timbre. Ali escolha **pelo conteúdo**, não pelo tamanho.
- Sem `CKEDITOR` (documento simples, só `textarea[name=txaEditor_NNNN]`): troque o `.value` numa
  passada, dispare `change` e submeta `#frmEditor`. A prova de gravação é a mesma (§5).

## 3. `setData` aplica e reclama

- A **primeira** chamada `getData()`/`setData()` devolve `ok`; a **segunda** lança
  `TypeError: Cannot read properties of undefined (reading 'getSelection')` — **os dados
  continuam sendo aplicados**. Envolva o `setData` em `try/catch` e não trate o erro como falha.
- Faça **todas as substituições numa só passada** sobre o texto de `getData()`; depois confirme
  com outro `getData()`.
- Busque sempre no texto com **`html.unescape`**: o `getData()` guarda entidades (`&atilde;`,
  `&ccedil;`, `&ecirc;`, `&mdash;`, `&ocirc;`). Comparar com o texto cru dá `-1` falso negativo e
  faz parecer que o trecho não estava lá — o que leva a conclusões erradas sobre o que o usuário
  escreveu.
- **Não salve quando a âncora não casou** (`indexOf(old) < 0`): saia antes do clique, senão a
  versão nova sai idêntica à anterior e a mensagem de `OK` mente.

## 4. Salvar: `updateElement()` + `submit()`

Só isso persiste:

```js
CKEDITOR.instances['txaEditor_NNNN'].updateElement();          // copia o corpo para o textarea oculto
const f = document.forms['frmEditor'];
f.target = 'ifrEditorSalvar';
f.submit();
```

- O clique no botão "Salvar" (`cke_NNN`) e `CKEDITOR.instances[...].commands.save.exec()` devolvem
  `ok` e deixam `checkDirty()` em `true` **sem gravar**: o CKEditor não chama `updateElement()`
  sozinho, o campo oculto do form continua com o conteúdo antigo e o clique envia a versão anterior.
- Depois do submit, leia o retorno no `contentDocument.body.innerText` do `ifrEditorSalvar` e
  espere ~10 s pelo `OK <versão>`.

## 5. Prova de gravação = versão nova, lida de novo

- `OK n+1` **é** a prova: recarregue a aba do editor e confirme `hdnVersao == n+1` e o `getData()`
  com o conteúdo novo.
- A lista de versões é a prova independente: abra a tela `documento_versao_listar` e cite a linha
  `Lista de Versões (N registros)` com versão, usuário e data/hora do topo. O clique em "Versões do
  Documento" costuma voltar sem efeito — extraia o `href` do frame de visualização e navegue direto
  (o `infra_hash` da URL só vale recém-emitido).
- Contagem de texto acentuado no `getData()` só é confiável depois de `html.unescape`; a busca crua
  devolve `0` e faz parecer que a edição não landou.
- **Não afirme efeito colateral que você não leu na página:** salvar cria versão nova, ponto. Se o
  documento não tem bloco de assinatura, não existe "derruba assinatura" — verifique na página
  (ocorrência de "Assinar"/"Versão") antes de mencionar consequência.

## 6. Recriar o frame de visualização depois de salvar

- O frame `ifrArvoreHtml` continua com o HTML **anterior** até você clicar de novo a âncora do
  documento em `ifrArvore`. Trate o que foi lido antes desse clique como `vN-1`.
- **`location.reload()` na aba do editor destrói esse frame** (`documento_visualizar` deixa de ser
  encontrado e a leitura volta "não achou frame"); reconstruí-lo não é trivial. O reload confiável é
  **reclicar a âncora** dentro de `ifrArvore`, que recria o frame já com a versão nova.

## 7. Hash por ação, e a aba que fica com diálogo pendente

- Trocar `acao=` numa URL salva devolve **"Hash inválido"**, e a aba fica com diálogo pendente de
  modo que todo `js()`/navegação seguinte estoura `TimeoutError`. Não insista esperando: mate o
  navegador de automação, suba de novo, refaça o login e recomece pela árvore.
- `<a>` de documento na árvore tem **`anchor<id_documento>`**; os filhos de pastas
  (`anchorPASTA1`/`anchorPASTA2`) só carregam sob clique. Não achar o documento = pasta fechada.
- **Não chame a função de expansão por nome** (`abrirFecharPasta("PASTA1")`) quando a avaliação roda
  em mundo isolado: devolve `ReferenceError: ... is not defined`. O clique no
  `document.getElementById('anchorPASTA1')` no mesmo frame funciona e dispara o mesmo carregamento.
- Identifique o frame da árvore pelo **DOM** (`document.querySelectorAll('a[id^=anchor]').length > 5`)
  e não pela URL: a página externa `arvore_visualizar` também casa com `acao=procedimento_visualizar`
  e o `match` pega o frame errado.
- A árvore pode voltar `{"total":0}` porque é renderizada dinamicamente; depois de alguns segundos a
  lista real está em `ifrArvore.body.innerText`. Árvore vazia não é processo vazio.
- **Aba presa em `sip/login.php`** (página de 1 frame, poucos caracteres) faz a avaliação de JS
  estourar `TimeoutError`: é sessão morta, não defeito do transporte. Volte para a raiz do SEI,
  refaça o login e só então reabra o processo.

## 8. Reescrever texto: âncora, markup e entidades

- **Âncora que dá `n=0` quase sempre é markup inline, não texto errado.** O `getData()` preserva
  `<strong>`/`<em>` dentro do parágrafo
  (`<p class="Item_Nivel2"><strong>Emitir o …;</strong></p>`): escrever o `old` só com a tag de
  classe falha mesmo com o trecho visível na tela. Ao receber `n=0`, imprima o fragmento cru em
  volta do alvo e inclua o wrapper no `old`, ou use regex
  `<p class="…">(?:<strong>)?…(?:</strong>)?</p>`.
- **Nunca use classe negada a ponto-e-vírgula (`[^;]*;`) em texto com entidades:** o `;` de
  `&ccedil;`/`&atilde;` é o delimitador e o casamento para no meio da palavra, deixando meia-palavra
  e parágrafo híbrido. Corte por âncora explícita: ache o início e o fim em string literal completa
  no `getData()` cru e monte a fatia contígua `d[:s] + d[p:]`.
- Ao remover uma cauda que **já termina** em `;`, não insira outro (vira `;;`): reaproveite o
  terminador existente ou faça o corte incluir o `;` antigo.
- Depois de salvar, releia o parágrafo inteiro com `html.unescape` e conte o resíduo do trecho
  cortado (tem de ser `0`) e as ocorrências de `;;`. Comparar só `len` antes/depois não mostra a
  meia-palavra que sobrou.
- **Trecho que o usuário citou costuma ser compressão e não texto literal.** Localize o parágrafo
  real, reescreva só o que foi pedido mantendo sujeito e objeto originais (trocar "preposto" por
  "proposta" rende reescrita semanticamente errada que soa plausível) e reporte o texto novo em uma
  linha para conferência.

## 9. Anexo em PDF não se edita — e trocar o arquivo não muda o número

- Documento juntado como PDF é **anexo**: não tem editor. Para acrescentar conteúdo ao processo,
  cria-se **documento SEI próprio** (tipo nativo de texto). Fluxo: Incluir Documento →
  `documento_escolher_tipo` (cada tipo é link `acao=documento_gerar&id_serie=…`) → formulário
  `formDocumento` (`txtNomeArvore`, `txtDescricao`, radios `optNenhum`/`optPublico`, botão
  `input value=Salvar`). A volta cai só na árvore, com o iframe do editor em `about:blank`: expanda a
  pasta, clique a âncora do documento novo e pegue ali a URL `editor_montar` fresca.
- **Trocar o arquivo de um documento externo já juntado não troca o número SEI.** Quando outra peça
  já cita o número, não exclua: na visualização do documento abra `acao=documento_alterar_recebido`
  em nova aba, remova o anexo antigo na tabela de anexos (`img[title="Remover Item"]`), suba o novo
  pelo input de arquivo (`DOM.setFileInputFiles`) e salve; `id_documento` e número SEI permanecem e
  só o `id_anexo` muda. Prova: recarregue o processo, reabra a âncora, baixe pelo href novo dentro do
  frame de visualização e compare os bytes com o arquivo local — o `id_anexo` antigo passa a
  responder "Erro Anexo não encontrado", e isso é o esperado.
- Documento **assinado** não tem esse caminho (assinatura não acompanha substituição): a via é
  excluir e reincluir, e o número muda.

## 10. Modelo interno reutilizável (`MODELO`)

Documento criado para ser reutilizado (termo de referência padrão, termo de vistoria, declaração)
leva no corpo, como primeiro elemento, `<p class="Texto_Centralizado"><strong>MODELO</strong></p>`, e
o nome na árvore é só `MODELO` (o prefixo do tipo já diz o que é: sai `Termo de Recebimento
Provisório - SEI MODELO`). Em série nativa de texto, nome/interessado/assunto só mudam pela página
`documento_alterar`, e o autocompletar de Interessado exige clique nativo de mouse
(`Input.dispatchMouseEvent`). Campos variáveis (processo linkado, competência, fiscal, gestor) ficam
em branco no modelo. Confira o `MODELO` no `getData()` depois de salvar.
