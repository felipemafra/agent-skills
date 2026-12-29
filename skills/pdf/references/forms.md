# Building Fillable Forms: spec format and workflow

The same JSON spec drives both `pdf_form_layout.py` (design lint) and
`pdf_make_form.py` (AcroForm build). Coordinates are PDF points, origin
at the bottom-left of the page (1 pt = 1/72 inch; A4 is 595.27 x 841.89,
letter is 612 x 792).

## Spec shape

```json
{
  "title": "Example Intake Form",
  "author": "example-author",
  "page_size": "A4",
  "page_count": 1,
  "fields": [
    {"name": "surname", "type": "text", "page": 1,
     "label": "Surname", "label_box": [72, 700, 150, 714],
     "entry_box": [160, 696, 400, 716],
     "value": "", "tooltip": "Family name"},

    {"name": "agree", "type": "checkbox", "page": 1,
     "label": "I agree", "label_box": [72, 660, 150, 674],
     "entry_box": [160, 658, 176, 674], "checked": false},

    {"name": "color", "type": "radio", "page": 1,
     "label": "Color", "label_box": [72, 620, 150, 634],
     "entry_box": [160, 616, 400, 636],
     "options": ["red", "blue"], "value": "blue"},

    {"name": "size", "type": "dropdown", "page": 1,
     "label": "Size", "label_box": [72, 580, 150, 594],
     "entry_box": [160, 576, 300, 596],
     "options": ["small", "large"], "value": "small"}
  ]
}
```

- `page_size`: `"A4"`, `"letter"`, or `[width, height]` in points.
- `page_count`: optional; extended automatically to the highest field page.
- Boxes are `[x0, y0, x1, y1]` with `x0 < x1`, `y0 < y1`.
- `label` is drawn as static text near `label_box`; omit it (and
  `label_box`) for unlabeled fields.
- `radio`: the buttons are laid out left-to-right inside `entry_box`,
  one slot per option, each with a small static caption. `value`
  pre-selects an option by its export name.
- `dropdown` maps to an AcroForm choice (combo) field.

## Field types → what pdf_read.py --fields reports

| Spec type | /FT | value format after fill |
|---|---|---|
| text | /Tx (`text`) | the string |
| checkbox | /Btn (`button`) | `/Yes` or `/Off` |
| radio | /Btn (`button`) | `/<export>`, e.g. `/red` |
| dropdown | /Ch (`choice`) | the option string |

When filling with `pdf_fill_form.py`, checkboxes accept `true`/`false`;
radio values need the leading slash (`"/red"`); dropdown values are the
plain option string.

## Layout lint rules (pdf_form_layout.py)

Per field, on its declared page:

- boxes must be well-formed and inside the page bounds;
- entry boxes must be at least 8x8 pt (12 pt tall for text/dropdown);
- no two entry boxes on the same page may overlap (the second and later
  fields of an overlapping cluster are flagged);
- a label must sit within 150 pt of its entry box and must not overlap it.

Exit code 0 = clean, 1 = at least one problem; the JSON report lists
per-field `problems`. Lint the spec BEFORE building — fixing numbers in
JSON is cheaper than debugging a rendered PDF.

## Visual review loop

```bash
python3 scripts/pdf_form_layout.py spec.json --render-overlay overlay.png [--pdf built.pdf]
```

Red rectangles = entry boxes (with field names), blue = label boxes.
Without `--pdf` the overlay is drawn on a blank page (PIL-only, always
works); with `--pdf` the real page is rasterized underneath
(needs pypdfium2 or pdftoppm — otherwise the report says
`"rendered": false` with install hints). Feed the PNG to `vision_analyze`
and ask specifically about collisions, alignment, and stray labels.

## Radio-group quirks (reportlab + pypdf)

- reportlab requires at least two `radio()` calls per group; a
  single-option radio group produces a broken field.
- Pre-selecting is done at build time via `"value"`; changing selection
  later via `pdf_fill_form.py` needs the slashed export name (`"/red"`).
- Some viewers render reportlab radio appearances inconsistently after a
  pypdf fill; verify with `--fields` (data truth) plus a rendered page
  image (visual truth) rather than either alone.
- Flattening radio groups is the least reliable flatten case — check the
  output image before shipping.

# Tornar preenchível um PDF institucional já existente (timbre preservado)

Quando o pedido é "este modelo em papel vire PDF preenchível e assinável", o alvo é
um PDF com timbre, cabeçalho e texto fixo: **não redesenhe a página**, sobreponha
camadas. Ordem obrigatória — medir, apagar, redesenhar, criar widgets, conferir.

## 1. Medir antes de tocar (pdfplumber)

```python
import pdfplumber
with pdfplumber.open(SRC) as pdf:
    p = pdf.pages[0]
    print(p.width, p.height)                       # A4: 595.32 x 841.92
    for w in p.extract_words(extra_attrs=['size'])[:40]:
        print(w['text'], round(w['x0'],1), round(w['top'],1), w['size'])
```

`extract_words` dá `top` (do topo, crescente) e `size` — use para achar o passo das
linhas e a fonte do corpo. Para os espaços a preencher, liste os **caracteres**
`_`, `/` e agrupe por `top` + runs contíguos: cada run é um campo, e os limites
`x0/x1` são a faixa exata a apagar e a linha a redesenhar.

- **Meça caractere a caractere as bordas do placeholder.** Um patch branco que
  começa 5 pt antes do primeiro `_` come o ` de ` entre dois campos e o documento
  passa a dizer "Rio de Janeiro, __de__  " — invisível no texto extraído, visível
  no papel. Imprima os chars (`p.chars`) e use o x1 do char anterior + 1 pt.
- **Valor fixo que vira campo também precisa de faixa**: um ano cravado no texto
  (`de 2023.`) vira campo próprio; apague só os dígitos e o ponto, preservando o
  separador anterior.

## 2. Overlay com patches brancos + linha desenhada (reportlab)

O overlay só leva **conteúdo** (retângulos brancos, linhas, rótulos, textos
substitutos) e é mesclado com `page.merge_page(overlay)` — isso funciona e preserva
o timbre. Campos, não: ver §3.

```python
from reportlab.pdfgen import canvas
from reportlab.lib.colors import white
H = page_height                      # pymupdf/pdfplumber: origem no topo
def Y(top): return H - top           # converte 'top' em coordenada reportlab
def patch(x0, top, x1, alt=8):       # alt generoso: 8-10 pt cobre underscore
    c.setFillColor(white)
    c.rect(x0-2, Y(top+12)-3, (x1-x0)+4, alt, stroke=0, fill=1)
```

Além do patch, **redesenhe a linha de preenchimento** no mesmo laço:
`c.setLineWidth(0.7); c.line(x0, Y(top+11.6), x1, Y(top+11.6))`. Sem isso o campo
fica flutuando num vazio branco, porque o widget criado no passo 3 não desenha
borda própria.

- Rótulos de campo auxiliar (Nome:, Cargo/RG/CPF:) vão no overlay em Helvetica 9,
  cinza ~0.35, ancorados em `Y(top+9)`; acima disso colidem com o texto da linha de cima.
- Texto impresso que contradiz o novo fluxo ("documento em papel timbrado,
  assinado e datado") deve ser **reescrito no overlay**, não deixado ao lado da
  assinatura eletrônica: patch branco sobre a frase antiga e redesenho admitindo
  certificado gov.br/ICP-Brasil e a via manuscrita como alternativa.

## 3. Criar os widgets no documento final (pypdf), não no overlay

`merge_page` transporta o desenho mas **descarta o `/AcroForm`**: um `TextField`
reportlab mesclado deixa `get_fields()` em `None`. Crie os widgets depois da
mesclagem, anexando ao `/AcroForm` do writer:

```python
from pypdf.generic import NameObject, NumberObject, TextStringObject, DictionaryObject
# por campo: /Type /Annot, /Subtype /Widget, /FT /Tx, /T, /TU,
#   /Rect [x0, bottom, x1, bottom+12], /F 4, /Ff 0, /Q 1 (centralizado),
#   /DA '/Helv %s Tf 0 g', /P pagina
# /AcroForm: /Fields [...], /DA '/Helv 10 Tf 0 g', /DR << /Font << /Helv ... >> >>,
#   /NeedAppearances true, /SigFlags 0
```

Geometria que fecha com uma linha de 12 pt: `bottom = H - (top + 11.5)`,
`/Rect` com altura 12. Nome de campo em `snake_case` sem acento (`razao_social`,
`cnpj`, `vistoria_ano`) — é o que o preenchedor vai digitar.

- **Fonte pequena resolve campo estreito, não alargue sobre o texto vizinho**: 8–9 pt
  para CNPJ/endereço/pregão; `/Q 1` centraliza e evita encostar na borda.
- **Placeholders entre colchetes** (`[Nome do Representante Legal]`) viram par
  rótulo + campo: patch sobre o colchete e widget na faixa.
- **Não há campo de assinatura criptográfico local.** PDF preenchível + assinatura
  gov.br = o arquivo inteiro é assinado no portal/SEI; declare isso na entrega e
  deixe a legenda "Assinatura (digital gov.br ou manuscrita)".

## 3b. Caminho PyMuPDF: widget direto na página, sem reportlab

Quando o PDF já é o documento final (timbre preservado) e `pymupdf` está disponível,
não há motivo para overlay + merge + `/AcroForm` manual: `page.add_widget()` cria o
widget na própria página e não toca no content stream existente.

```python
import pymupdf
p = pymupdf.open(SRC)[0]
w = pymupdf.Widget()
w.field_name, w.field_type = "cnpj", pymupdf.PDF_WIDGET_TYPE_TEXT
w.rect = pymupdf.Rect(36, 171, 142, 181)   # em PONTOS, origem no topo-esquerdo
w.text_font, w.text_fontsize = "Helv", 8.6
w.text_color = (0, 0, 0)                    # sem isto o valor sai em azul
w.border_width = 0; w.border_color = None; w.fill_color = None
p.add_widget(w)
```

- **Apagar o texto antigo com `draw_rect` exige `overlay=True`** (e `insert_text`
  idem). Com `overlay=False` o retângulo branco fica *atrás* do conteúdo, não cobre
  nada, e o resultado parece "patch que não pegou" — o rótulo antigo reaparece
  sobreposto ao novo e a causa não é cor nem fonte.
- **Legenda entre colchetes virando rótulo: meça a largura antes de posicionar o
  campo.** `"Nome do representante legal:"` em Helv 9 ocupa ~125 pt; campo começando
  em x=186 cai em cima do texto. Ou meça com `pymupdf.get_text_length(txt, "helv", 9)`,
  ou ponha o rótulo e calcule `x0 = x_rotulo + largura + 8`.
- **Não crie widget de assinatura (`PDF_WIDGET_TYPE_SIGNATURE`) em termo que vai ser
  assinado no gov.br/SEI.** Ele rende o selo "SIGN" na tela e o usuário lê isso como
  lixo no documento ("esse símbolo de sign não faz o menor sentido… faça o simples").
  O espaço de assinatura é **a linha do original, intocada e em branco**: o assinador
  carimba por cima. Sem widget não há `/AP` a zerar nem a gambiarra de duas passadas
  com `xref_set_key` — simplesmente não crie o campo.
- **Nenhum campo para local/data de assinatura.** `Rio de Janeiro, ___ de ___ de ___`
  fica como está: quem assina insere local e data no próprio carimbo. Campo de data
  de assinatura gera dado contraditório quando o carimbo chega.
- **Marque de UM jeito só.** Se o modelo já traz `(  )` antes da opção, apague os
  parênteses (patch branco) e ponha a caixa; parênteses e checkbox no mesmo item é o
  "os dois ao mesmo tempo" que volta para correção. Caixa visível =
  `border_width 0.9` + `border_color` escuro + `fill_color` branco; com
  `border_width 0` a caixa some no branco da página.
- **Meça a geometria dos `_` ANTES de `apply_redactions()`, nunca depois.** A
  redaction reescreve o content stream: `get_drawings()` deixa de devolver as
  linhas/frames esperados e um coletor de runs de `_` por `rawdict` volta **lista
  vazia** (o `assert len(runs) == 8` estoura com `[]` e parece bug de detecção).
  Ou colete os runs logo ao abrir o documento, ou — mais barato — **grave as
  coordenadas medidas no próprio script** como constante comentada; o layout não
  muda, então remedir a cada execução só compra uma rodada de falha.
- **Indexe os runs de underscore por posição medida, não por ordem presumida.**
  Agrupe por `(round(y,1), x0)` e **imprima `(x0, y)` de cada run antes de nomear**:
  linhas de local/data e de assinatura também são runs de `_` e deslocam os índices
  (o campo do nome do representante caiu na linha de data por isso, e só o raster
  denunciou). Lista impressa + conferência visual fecham numa rodada o que o
  palpite custa em três.
- **Retângulo de redaction largo come a letra vizinha.** `(  )` numa linha é
  `(` em 36,0–38,9 e `)` em 46,3–49,2, mas na linha de baixo o `)` pode estar em
  43,2–46,1 (o kerning do original varia) e o texto recomeça logo depois: um rect
  fixo `(32,52)` apagou o `O` de "OPTEI" e o termo ficou "PTEI". Meça o `bbox` de
  **cada caractere** com `get_text("rawdict")` e redija dois rects finos (um por
  parêntese) por linha, deixando 1 pt de folga até o primeiro caractere do texto.
- **Bloco apertado dentro de moldura fixa: apague o bloco e redesenhe, usando o
  branco vertical da página.** Ajustar rótulo em 1–2 pt dentro de linhas já
  desenhadas nunca fecha (rótulo de assinatura fica sempre a <7 pt da borda
  inferior). Redija a moldura inteira (ex.: `Rect(30,434,540,570)`), redesenhe com
  as divisórias e dê ~10 pt de folga acima da borda para cada rótulo; se o rodapé
  ("Obs.: …") ficar no caminho, redija-o também e reimprima-o abaixo do novo bloco
  (`insert_text` com `heit` itálico 7,5 pt). Onde a página tem meia folha em branco,
  **estender o bloco para baixo** é mais correto do que comprimir o conteúdo.
- **Prove a remoção por extração, não só por raster.** Depois das redactions,
  `p.get_text()` tem de devolver 0 ocorrências de `SIAPE`, `(`, `carimbo` e do
  texto de local/data; símbolo de 1 caractere em raster de 140 dpi some sem
  deixar rastro e o defeito só aparece no papel impresso.
- **Rótulo de assinatura sem traço é o formato pedido.** Nada de widget de
  assinatura e nada de linha desenhada ao lado do rótulo: `Assinatura digital
  (gov.br)` sozinho, sobre a faixa branca, e o assinador carimba por cima.
- **Duas checkboxes independentes não são mutuamente exclusivas** — quem preenche
  pode marcar as duas. Se o termo exige escolha única, use radio com o mesmo `/T` e
  estados `/AP` distintos, ou avise explicitamente o usuário dessa limitação.
- **Script de build: edite com `patch`.** `write_file` sobre um `.py` que já foi lido
  com paginação é recusado ("last read with offset/limit pagination"); ou use nome
  novo (`build_x2.py`) em vez de insistir na sobrescrita.

## 3c. Reconstruir a página inteira com PyMuPDF (sem reportlab)

Quando timbre, unidade e endereço mudam, a página é redesenhada do zero (§ acima);
sem `reportlab`, `pymupdf.insert_text` faz o mesmo. Regras que custaram rodadas:

- **Orçamento vertical impresso, não presumido.** O gerador tem de logar o `y` final
  do conteúdo e a base do rodapé/faixa institucional (`conteudo termina em y=… | base
  em …`) e falhar se passar. Texto de um bloco seguinte só colide se você medir
  `b['y1']` do último bloco contra `y0` do próximo: a página "cabe" e o bloco de
  assinatura encosta na linha de local/data com menos de 1 pt de diferença,
  invisível em raster. Calcule o `y0` do bloco de assinatura a partir do fim medido.
- **Parágrafo justificado: espaço tem largura própria.** Distribuir o slack como
  deslocamentos entre palavras desenhadas uma a uma, sem somar
  `get_text_length(' ', font, size)` (~2,64 pt em helv 9,5), cola as palavras no
  texto do PDF ("Referênciae", "TécnicoPreliminar") mesmo com o papel legível.
  Some a largura do espaço ao cursor a cada palavra, ou desenhe o trecho inteiro
  com `insert_text` e aceite alinhamento à esquerda; depois procure tokens colados
  em `page.get_text('words')` antes de considerar pronto.
- **Travessão en/em (`–`, `—`) não existe na Helvetica padrão**: sanitize para `-`
  em todo helper de desenho (`put`/`putc`), senão o glifo some ou sai trocado.
- **Rodapé e bloco de assinatura são parametrizados pela sobra medida, não por constante solta.**
  `conteudo termina em y=… | base em …` tem de aparecer no log, e a base do rodapé sai
  da geometria que sobrou (`fy = H - folga`, com o fio do rodapé em `fy - 14`): com base
  fixa a última linha do corpo fica a 1,6 pt do fio e o rodapé corta o rótulo
  "Razão Social da Empresa / CNPJ:" — visível só no recorte, não na contagem. Ao empurrar
  o rodapé 14 pt para baixo, o peso fecha: +5 pt antes de um título de seção que ficou
  colado na última alínea, −1 pt no espaçamento entre linhas da tabela. Uma rodada de
  ajuste = medir, trocar a constante, regerar e reler o mesmo recorte; não voltar ao topo.
- **O detector de overlap acusa 2 pt de espaço em branco; ignore só o que é espaço.**
  Bounding box de `" | Pregão Eletrônico nº "` inclui o espaço final e encosta no rect
  do campo seguinte sem que nada apareça no papel. Antes de "corrigir", compare o texto
  acusado: se o overlap está todo no espaço final do trecho (ou no espaço antes do
  campo), é falso positivo — corrija apenas quando o char que colide é visível.
- **Conte o número de campos depois de cada mudança de linhas da tabela**: um laço
  `for r in range(rows)` gera `adm{r+1}_*`; reduzir `rows` de 5 para 4 "perde" 3
  campos que na verdade nunca foram gerados. `len(list(page.widgets()))` tem de bater
  com o total planejado (identificação + tabela + data + bloco de assinatura).

## 4. Conferir

- `pdfinfo out.pdf | grep Form` → `AcroForm`; `pdf_read.py --fields` (pypdf) lista
  os nomes, mas **pode vir com `Rect: None`** — para provar que existe retângulo
  clicável use `pymupdf`: `[w.field_name, list(w.rect)] for w in page.widgets()]`.
- **`get_pixmap(clip=Rect(...))` usa PONTOS, não pixels da imagem anterior.**
  Passar coordenadas em pixel de um raster já renderizado recorta a região errada e
  o recorte sai em branco/deslocado — parece defeito de layout. Calcule o clip em
  pontos da página (A4 = 595x842) ou recorte a partir de coordenadas medidas.
- Preencha uma cópia com dados fictícios (`update_page_form_field_values`, ou laço
  `for w in page.widgets(): w.field_value = ...; w.update()`) e
  renderize **recortes a 200–400 dpi** da região de cada campo
  (`page.get_pixmap(clip=Rect(...), dpi=300)`); um raster de página inteira a
  130 dpi não resolve valor de 8 pt e a revisão visual vira achismo. Pergunte ao
  `vision_analyze` uma coisa por vez ("o valor invade o texto ao lado?",
  "sobrou '2023'?").
- **Um interpretador raramente tem tudo**: se `pymupdf` existe num e `pypdf` +
  `reportlab` + `pdfplumber` no venv de documentos, divida — medir/gerar no venv,
  renderizar e listar widgets com `pymupdf` — em vez de instalar por cima.

# Trocar timbre, unidade ou endereço: reconstruir a página, não remendar

Patch branco **não apaga texto**: o original continua no content stream e
`get_text()`/cópia/índice continuam devolvendo a unidade antiga (prove com
`t.count('HUGG')`, `t.count('Mariz')` = 0). Se o que muda é o timbre, o nome da
unidade contratante ou o endereço, a página inteira é reconstruída — medi-la, jogar
fora o conteúdo e redesenhar tudo (texto fixo + lacunas + linhas) no reportlab. Se
for obrigatório remendar um original, remova o texto de verdade com
`page.add_redact_annot(rect)` + `page.apply_redactions(text=PDF_REDACT_TEXT_REMOVE)`;
atenção a `graphics=PDF_REDACT_LINE_ART_REMOVE_IF_TOUCHED`, que também apaga linhas
vizinhas que só encostam no retângulo.

## De onde vem o timbre

- **Copie o cabeçalho do documento fonte da unidade certa** (o TR atual, o edital),
  nunca de memória nem de um modelo antigo: unidade, endereço e URL saem de lá
  literalmente. Confirme qual é a unidade contratante antes de desenhar — trocar o
  nome e manter o endereço da outra unidade é o erro que passa na revisão visual.
- **Não extraia a imagem embutida**: renderize o recorte do cabeçalho em alta
  resolução e desenhe-o como PNG preservando a razão do recorte:
  `page.get_pixmap(clip=Rect(90.7,28.1,510.2,71.0), dpi=600).save('timbre.png')` e
  `c.drawImage(..., width=ph*ratio, height=ph, mask='auto')` centralizado.
- **Toda referência à unidade antiga muda junto**, inclusive legendas de assinatura
  ("Representante do HUGG-UNIRIO") e rodapé; varra o arquivo por sigla e por nome
  completo antes de gerar.
- **Meça o dpi efetivo do timbre antes de desenhar, e prefira a fonte mais rica entre
  as disponíveis.** `dpi = px_largura ÷ (largura_pt ÷ 72)`: um logo de 480 px ocupando
  220 pt sai a ~157 dpi e serrilha na impressão (um PNG solto de 180 dpi na largura de
  416 pt denuncia na hora). Se já existe outro PDF da casa com o mesmo cabeçalho
  (encarte aprovado, termo anterior), `page.get_image_info(xrefs=True)` devolve o
  tamanho em pixels de cada imagem e `doc.extract_image(xref)` extrai o arquivo
  original — troque o PNG pobre por ele mantendo a caixa, e confirme o novo dpi.
  Renderizar o recorte a dpi alto não cria detalhe que o embutido não tem.
- **Alargar um campo até o próximo rótulo: meça o rótulo com `stringWidth(txt.rstrip())`.**
  O espaço final que o trecho " | Pregão Eletrônico nº " carrega infla a largura medida e
  o detector acusa overlap em branco; ao mesmo tempo ele esconde a folga real do campo
  à direita. Calcule `x1_max = x_rotulo_seguinte - GAP` com a largura sem espaço final.

## Geometria ao reconstruir (armadilhas que custam rodadas)

- **`drawString` não devolve posição**: monte um helper que retorne o `x` final
  (`return x + stringWidth(...)`) e use-o como cursor. Se o helper devolver a
  largura, o trecho seguinte é desenhado em cima de `x = 300` e a frase sai picada —
  o texto extraído continua "correto", só o papel está errado.
- **Baseline fixo para todos os tamanhos**: `y = H - (top + 11.4)`, sem compensar
  `(size-12)*0.35`; com a compensação, linha de 11 pt ao lado de uma de 12 pt sai
  desalinhada.
- **Feche o orçamento horizontal com a margem esquerda incluída**:
  `L + w(prefixo) + gap + w(campo) + w(sufixo) <= margem_direita`; esquecer `L` dá
  estouro de ~56 pt que só aparece na auditoria `get_drawings()`.
- **Fio de título de 0,9 pt não aparece em raster de 110 dpi** — confirme por
  `page.get_drawings()` (y, x0, x1, cor) em vez de concluir que faltou.
- Widget novo: `/BS << /W 0 /S /S >>` e `/MK << /BC [] /BG [] >>` para o campo não
  ganhar borda/fundo cinza do visualizador; a linha visível é a desenhada.
