# Markdown/HTML → PDF sem LibreOffice, pandoc ou weasyprint

Dois caminhos, escolhidos pelo tipo de peça. Nesta máquina **não há `soffice`**, `weasyprint`,
`reportlab` nem `pandoc` no interpretador do PATH.

## 1. `.md` simples → `scripts/md2pdf.py` (reportlab + Segoe UI)

Entende `#/##/###`, tabelas com pipe, listas com continuação indentada, `**negrito**`, `` `código` ``,
`>` e `---`, e desenha cabeçalho/rodapé com "Página N".

```bash
python3 scripts/md2pdf.py entrada.md saida.pdf "Rodapé" "Cabeçalho à direita"
```

O 4º argumento é o canto superior direito. Sem ele sai **em branco**.

Regras aprendidas na prática:

- **Fonte tem de ser TTF registrada.** Helvetica do reportlab não tem `→` nem `⚠` (o glifo vira
  `No display font for 'Symbol'` no pdftotext e some do PDF). O script registra Segoe UI de
  `C:\Windows\Fonts` e troca `⚠` por `[ATENÇÃO]`.
- **Item de lista com quebra de linha no `.md` precisa juntar a continuação**, senão o `**negrito**`
  que atravessa a quebra sai literal com asteriscos e o resto vira parágrafo solto.
- **`keepWithNext=1`** em títulos e em rótulo 100% negrito ("Bloco A — ..."): sem isso o título fica
  órfão no pé da página.
- **Parágrafo com URL longa vai alinhado à esquerda**, nunca justificado (a justificação abre rios).
- Conferir sempre renderizando: `pdftoppm -r 100 -png out.pdf pg` + `vision_analyze`. O `pdftotext`
  não mostra tabela estourada nem linha órfã.

## 2. Peça diagramada (capa, cartões, tabela que repete cabeçalho) → HTML + Chrome headless

Quando o documento tem de sair com cara de peça — capa com processo/documento/revisão, cartões de
destaque, tabela longa que repete o cabeçalho na virada —, gere **HTML** e imprima com o navegador,
que é quem resolve quebra de página e `<thead>` repetido.

```bash
python3 scripts/md2html_pdf.py peca.md -o peca.pdf --title "Skill X" --subtitle "linha fina"
# sem Chrome instalado? --html-only gera o .html para iterar o CSS
```

O script só usa a biblioteca padrão, então roda no `python3` do shell — onde **`import markdown`
não existe** (o pacote vive no ambiente de documentos do Hermes, não no interpretador do PATH). Ele
aplica CSS de impressão (`@page { size:A4; margin }`, cartões, `tr { page-break-inside:avoid }`), uma
página de anexo com tabela de arquivos e chama o Chrome assim:

```bash
"C:/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu \
  --no-pdf-header-footer --print-to-pdf="C:/saida/peca.pdf" "file:///C:/saida/peca.html"
```

HTML escrito à mão (peça institucional com capa e folha de chancela) segue o mesmo comando, com
`@page { size:A4; margin:18mm 15mm 16mm 15mm }`, corpo ~9,4pt e tabelas ~8pt.

### Pitfalls do caminho HTML

- **Lista que começa em `0.` é renumerada.** `<ol>` sempre abre em 1; o conversor precisa emitir
  `start="0"` a partir do número do próprio `.md`, senão a "regra zero" vira "regra um" e todas as
  referências cruzadas do documento apontam para o item errado.
- **Escape HTML antes de qualquer regex de formatação.** Na ordem inversa, `<` e `>` do texto viram
  tag e o trecho desaparece do PDF sem erro.
- **Descrição extraída de outro arquivo para virar célula de tabela: remova `**`/`*`**, senão o
  anexo sai com asteriscos literais no meio da frase.
- **Sem `--no-pdf-header-footer` o Chrome carimba URL e data** no topo e no pé de cada página.
- **Símbolo grego (`σ`, `μ`, `≤`) pode sumir no Chrome→PDF sem erro nenhum** — o glifo não existe na
  fonte e o trecho simplesmente não aparece (a frase continua legível, o que esconde o defeito).
  Prefira a palavra ("desvio", "média") em documento institucional e confirme por extração:
  `pdftotext out.pdf - | grep -c 'σ'` tem de bater com o que você escreveu; se der menos, troque o
  símbolo. Diferente do reportlab, aqui não há aviso de fonte.
- **`page-break-before: always` num título pode fabricar uma última página quase vazia** (a folha de
  assinatura cai sozinha). Antes de aceitar, meça texto por página:
  `py -3.15 -c "import pymupdf;d=pymupdf.open(r'C:/saida/peca.pdf');print(d.page_count,[len(p.get_text()) for p in d])"`
  — qualquer página com poucas dezenas de caracteres é defeito. A correção é quase sempre compactar
  espaçamento (`margin-top`/`padding-top` do bloco final, margem do `h2`) para reabsorver a sobra na
  página anterior, **não** voltar a quebrar e deixar título órfão no pé: as duas falhas são a mesma
  moeda. Regere e reconte até `page_count` cair e nenhuma página ficar residual.
- **Edite o HTML por `patch`, não reescrevendo o arquivo inteiro** depois de ajustes de CSS: um
  `write_file` sobre arquivo já lido parcialmente é recusado e custa uma rodada; trocas pontuais
  (`thead{display:table-header-group}`, `tr{page-break-inside:avoid}`, `h2.pb`) são o caso do `patch`.
- **Cabeçalho de tabela longa tem de ser `<thead>` de verdade** + `thead{display:table-header-group}`:
  sem isso a tabela quebra no meio e a página nova abre só com células soltas.
- **Rodapé identifica o assunto, não o estado da tramitação.** `Rev. 02`, "aprovado", "versão final",
  "aprovado pelo comitê" no pé de página ou no nome do arquivo são marcas de bastidor: em anexo de
  processo (ETP, SEI) o leitor externo lê isso como documento inacabado ou costurado. Carimbe
  `Processo ... - <tipo da peça>` e `pg. X/N`, nada mais; se a versão anterior já tinha essas marcas,
  gere com nome de arquivo novo — reusar o nome antigo reintroduz o rótulo no diretório de entrega.
- **Corte de conteúdo tem de ser provado por varredura, não por leitura.** Depois de remover seções,
  extraia o texto do PDF final e conte zero para cada termo vetado (`comit`, `chancela`, `rev.`,
  `aprovad`, `rodada`, `r1`…`r5`): o que sobra costuma estar no rodapé, na capa ou na página final.
- **Não julgue símbolo matemático em render de 100–120 dpi.** `÷`, `+`, `−` e `×` viram o mesmo
  borrão e o veredito visual erra o sinal — numa peça com fórmula isso é fatal. Confirme por
  `page.get_text("words")` (o caractere tem de ser exatamente `÷`) e, se quiser ver o desenho, recorte
  a região (`page.get_text("text", clip=...)` ou `get_pixmap(dpi=400, clip=...)`) antes de olhar.
- **Caixa de identificação da capa (rótulo + valor) é tabela de 2 colunas**, não `<b>` com
  `display:inline-block; min-width` — o inline-block alinha só a primeira linha e o valor longo
  continua solto à esquerda, o que na impressão vira coluna torta. `<table class="idbox"><tr><td
  class="k">` com `border:.7pt solid #666`, `td` sem borda e `td.k{width:30mm;font-weight:bold}`
  alinha todas as linhas e mantém a moldura única.
- **Conferir com imagem, não com texto:** `pdfinfo out.pdf | grep Pages`, `pdftoppm -png -r 90` (ou
  `pymupdf` `get_pixmap(dpi=100)`) nas páginas com tabela/anexo/chancela + `vision_analyze`, e
  `pdftotext out.pdf - | grep -c '\*\*'` = 0 como prova de que nenhum marcador sobrou.
- **HTML fica em diretório temporário por padrão** (`--keep-html` para guardar ao lado do `.md`):
  entrega é o PDF, o intermediário só polui a pasta.

## 3. Rodapé numerado: numere DEPOIS de renderizar (PyMuPDF)

O Chrome não numera página fora do conteúdo, e `--no-pdf-header-footer` desliga justamente o carimbo
dele. Faça em dois estágios: Chrome escreve `peca_raw.pdf` só com o conteúdo; um script PyMuPDF abre
esse bruto, estampa o rodapé e grava a entrega — já com a contagem final conhecida.

```python
import pymupdf
doc = pymupdf.open(raw); n = doc.page_count
for i, p in enumerate(doc):
    w, h = p.rect.width, p.rect.height; y = h - 30
    p.draw_line(pymupdf.Point(45, y-6), pymupdf.Point(w-45, y-6), color=(.55,)*3, width=.5)
    p.insert_text(pymupdf.Point(45, y+4), "Processo SEI ... - Nota Tecnica de Dimensionamento",
                  fontsize=7.5, fontname="helv", color=(.25,)*3)
    t = f"pg. {i+1}/{n}"
    tw = pymupdf.get_text_length(t, fontname="helv", fontsize=7.5)
    p.insert_text(pymupdf.Point(w-45-tw, y+4), t, fontsize=7.5, fontname="helv", color=(.25,)*3)
doc.save(out, deflate=True, garbage=3)
```

- **Numeração contínua a partir da capa**, com o rodapé também na capa, é o que a assinatura
  eletrônica no SEI espera (a capa conta como página 1).
- **`fitz` está depreciado**: `import pymupdf` (a API é a mesma).
- **O total declarado na capa sai do render vigente, não do plano.** Se a capa diz "Documento de N
  páginas", N = `doc.page_count` do PDF já gerado; recontar e corrigir a capa depois de cada ajuste de
  CSS faz parte da geração — declarar 7 num documento de 6 ninguém vê na tela e todo mundo vê no papel.
- O mesmo script emite os PNGs de conferência (`p.get_pixmap(dpi=110).save(png)`): uma execução
  produz a entrega e as imagens para `vision_analyze`, sem rodada extra.
