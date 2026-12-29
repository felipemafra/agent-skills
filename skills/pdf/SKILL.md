---
name: pdf
description: "PDF files: create, read, merge, fill, OCR, edit text."
version: 1.1.0
author: Nous Research
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [pdf, documents, forms, ocr, text-extraction, reportlab, pypdf, pdfplumber, pymupdf, marker]
    category: productivity
    related_skills: [microsoft-office]
---

# PDF Skill

Create PDFs from structured specs, build and fill AcroForm forms (with layout linting and visual overlays), extract text/tables/metadata, merge/split/rotate/watermark/stamp pages, export page images, manage metadata and attachments, and encrypt/decrypt — using pypdf, reportlab, and pdfplumber. Two absorbed capabilities live in references/ (read the matching file before those tasks):

- **Scanned/image-only PDFs and OCR** (pymupdf fast path, marker-pdf quality path, scripts/extract_pymupdf.py + scripts/extract_marker.py): `references/ocr-extraction.md`
- **Editing text inside an existing PDF via natural-language prompts** (nano-pdf CLI): `references/nano-pdf-editing.md`
- **Tornar preenchível um PDF institucional já existente** (timbre/rodapé preservados, campos nos underscores, assinatura gov.br): `references/forms.md` § "Tornar preenchível um PDF institucional já existente" — caminho reportlab+pypdf e caminho **PyMuPDF (`page.add_widget`), mais curto quando o próprio PDF já é o documento final** — ou, sem reportlab, redesenhando a página inteira com `insert_text` (§3c: orçamento vertical medido, colagem na justificação, contagem de campos)
 — mais as regras de assinatura gov.br: sem widget de assinatura (nada de selo "SIGN"), linha em branco, sem campo de data, e marcação só por checkbox (parênteses do original apagados).

## When to Use

- Generate a report, invoice, or multi-page document as PDF.
- Build a fillable AcroForm (text/checkbox/radio/dropdown) from a JSON spec, linting the layout first.
- Pull text, tables (JSON/CSV), metadata, or form-field values out of a PDF.
- Merge, split, rotate, extract page subsets, watermark, stamp text/images at coordinates, bookmark, or compress PDFs.
- Export pages as PNGs for visual review or for OCR hand-off; set/clear document metadata; add/extract file attachments.
- Fill or flatten AcroForm forms; encrypt or decrypt with passwords.
- NOT for scanned/image-only PDFs (use `references/ocr-extraction.md`) and NOT for pixel-perfect HTML-to-PDF rendering (use a headless browser).

## Prerequisites

- Python 3.10+ with `pypdf`, `reportlab`, `pdfplumber`.
- Pick the interpreter with `terminal`. Use `python` when it already imports
  the libraries (the Hermes Docker image ships them). Otherwise, when `hermes`
  is on PATH, let Hermes build its shared, pinned documents environment under
  the Hermes home: it survives container restarts, never touches the Hermes
  install itself, and is safe to run from several agents at once. When it is
  not (the terminal runs in a Docker sandbox, which has no Hermes), the block
  builds a venv in the sandbox home with the same pinned versions. Use this
  exact block in every document skill so they all share one environment:

  ```bash
  python -c "import pypdf, reportlab, pdfplumber" 2>/dev/null && PY=python || if command -v hermes >/dev/null 2>&1; then
    PY="$(hermes pm environment documents --extra documents --extra documents-pdf)"
  else
    PY="$HOME/.cache/hermes-docs-venv/bin/python"
    "$PY" -c "import docx, openpyxl, pptx, reportlab, pypdf, pdfplumber, pypdfium2" 2>/dev/null || (
      # Safe to run from several agents at once: each caller builds a private venv,
      # a symlink publishes the first finished one atomically, the others delete theirs;
      # a published build is replaced and deleted only while it still fails to import.
      mkdir -p "$HOME/.cache" && cd "$HOME/.cache" && stage="$(mktemp -d hermes-docs-venv.XXXXXX)" || exit 1
      old="$(readlink hermes-docs-venv)"  # the published build, if any (another agent may have just published it)
      python3 -m venv "$stage" &&
        "$stage/bin/python" -m pip install -q --disable-pip-version-check python-docx==1.2.0 openpyxl==3.1.5 python-pptx==1.0.2 reportlab==5.1.0 pypdf==6.21.4 pdfplumber==0.11.10 pypdfium2==5.14.0 &&
        "$stage/bin/python" -c "import docx, openpyxl, pptx, reportlab, pypdf, pdfplumber, pypdfium2" &&
        if [ -z "$old" ]; then python3 -c 'import os, sys; os.symlink(*sys.argv[1:])' "$stage" hermes-docs-venv
        elif [ "$(readlink hermes-docs-venv)" = "$old" ] && ! "$old/bin/python" -c "import docx, openpyxl, pptx, reportlab, pypdf, pdfplumber, pypdfium2" 2>/dev/null; then
          ln -s "$stage" "$stage.lnk" && python3 -c 'import os, sys; os.replace(*sys.argv[1:])' "$stage.lnk" hermes-docs-venv &&
            case "$old" in hermes-docs-venv.??????) rm -rf "$old" ;; esac
        fi 2>/dev/null
      [ "$(readlink hermes-docs-venv)" = "$stage" ] || rm -rf "$stage" "$stage.lnk"
    )
  fi
  export PY
  "$PY" scripts/pdf_create.py --help
  ```

  Run every helper below with `"$PY"`. In PowerShell (Hermes runs on that
  host, so it is on PATH):
  `$env:PY = hermes pm environment documents --extra documents --extra documents-pdf`.
  Never `pip install` into the interpreter that runs Hermes or into the
  `hermes pm environment` one; Hermes owns both.
- **Nesta máquina (Windows do usuário, sem admin):** poppler completo em `%LOCALAPPDATA%\Microsoft\WinGet\Packages\oschwartz10612.Poppler_*\poppler-*\Library\bin` (já no PATH do usuário, dá `pdfinfo`/`pdftoppm`/`pdfimages`) e tesseract 5.5 em `%LOCALAPPDATA%\Programs\Tesseract-OCR` (no PATH do usuário, idiomas `eng`, `osd`, `por`). Sessões Hermes abertas antes da instalação não veem esse PATH: reinicie o app. `pymupdf`, `reportlab`, `openpyxl`, `python-pptx`, `pyyaml` foram instalados na venv do sandbox com `uv pip install --python <venv python>` (não há pip nela).
- Page rasterization (`pdf_page_image.py`, overlay rendering) uses `pypdfium2`, which the documents environment already has (if your `python` lacks it, switch `PY` to that environment with the command above), or poppler's `pdftoppm` on PATH. Scripts fall back pypdfium2 → pdftoppm and report `{"rendered": false, "missing": [...]}` (exit 0) when neither exists.
- Each helper script checks imports lazily and prints an install hint if a dependency is missing.

## How to Run

All helpers live in `scripts/` and are argparse CLIs — run them with the `terminal` tool; every one supports `--help`. They read/write JSON strictly as UTF-8, print JSON results to stdout, and exit non-zero on failure.

```bash
python scripts/pdf_create.py spec.json -o out.pdf         # build PDF from JSON spec
python scripts/pdf_make_form.py formspec.json -o form.pdf # build fillable AcroForm from JSON spec
python scripts/pdf_form_layout.py formspec.json           # lint form layout BEFORE building
python scripts/pdf_form_layout.py formspec.json --render-overlay boxes.png [--pdf form.pdf]
python scripts/pdf_read.py doc.pdf --text                 # per-page text (JSON)
python scripts/pdf_read.py doc.pdf --tables --csv-dir t/  # tables to JSON + CSV files
python scripts/pdf_read.py doc.pdf --meta                 # metadata, page sizes, encrypted/scanned flags
python scripts/pdf_read.py form.pdf --fields              # form fields: name, type, value
python scripts/pdf_merge.py a.pdf b.pdf -o merged.pdf [--bookmarks]
python scripts/pdf_split.py doc.pdf --pages 1-3,7 -o part.pdf [--rotate 90]
python scripts/pdf_fill_form.py form.pdf --fields-json values.json -o filled.pdf [--flatten]
python scripts/pdf_secure.py doc.pdf --encrypt -o enc.pdf --user-password your-password
python scripts/pdf_secure.py enc.pdf --decrypt -o dec.pdf --password your-password
python scripts/pdf_watermark.py doc.pdf --stamp mark.pdf -o stamped.pdf [--under]
python scripts/pdf_stamp.py doc.pdf -o out.pdf --text "DRAFT" --x 150 --y 400 \
    --font-size 60 --rotation 45 --opacity 0.3 --color "#cc0000" [--pages 1-3]
python scripts/pdf_stamp.py doc.pdf -o out.pdf --image sig.png --x 400 --y 60 --width 120
python scripts/pdf_page_image.py doc.pdf --pages 1-3 --dpi 150 --out-dir imgs/
python scripts/pdf_meta.py doc.pdf --set-meta --title "T" --author "A" -o out.pdf
python scripts/pdf_meta.py doc.pdf --attach data.csv -o out.pdf
python scripts/md2pdf.py nota.md saida.pdf "Rodapé"      # Markdown pronto -> PDF A4 (tabelas, listas, negrito)
python scripts/pdf_meta.py doc.pdf --list-attachments | --extract-attachments dir/
```

## Quick Reference

| Task | Tool | Command / API |
|---|---|---|
| Create doc (headings, tables, images) | reportlab platypus | `pdf_create.py spec.json -o out.pdf` |
| Markdown existente → PDF | `md2pdf.py` | `md2pdf.py nota.md saida.pdf "Rodapé"` |
| Markdown → PDF diagramado (capa/cartões) | Chrome headless | `md2html_pdf.py nota.md -o out.pdf --title "…"` |
| Build fillable form | reportlab acroForm | `pdf_make_form.py formspec.json -o form.pdf` |
| Lint form layout / overlay image | pure python + PIL | `pdf_form_layout.py formspec.json [--render-overlay o.png]` |
| Per-page text | pdfplumber | `pdf_read.py f.pdf --text` |
| Tables → JSON/CSV | pdfplumber | `pdf_read.py f.pdf --tables` |
| Metadata / sizes / encrypted / scanned | pypdf + pdfplumber | `pdf_read.py f.pdf --meta` |
| Merge (+ outline) | pypdf | `pdf_merge.py a.pdf b.pdf -o m.pdf` |
| Split / extract / rotate | pypdf | `pdf_split.py f.pdf --pages 2-5 --rotate 90` |
| List / fill / flatten form | pypdf | `pdf_read.py --fields`, `pdf_fill_form.py` |
| Encrypt / decrypt (AES-256) | pypdf | `pdf_secure.py --encrypt/--decrypt` |
| Watermark / stamp PDF page | pypdf | `pdf_watermark.py f.pdf --stamp w.pdf` |
| Stamp text/image at coordinates | reportlab + pypdf | `pdf_stamp.py f.pdf --text "Sign here" --x 400 --y 60` |
| Pages → PNG (review / OCR hand-off) | pypdfium2 or pdftoppm | `pdf_page_image.py f.pdf --pages 1-3 --out-dir imgs/` |
| Set/clear metadata, attachments | pypdf | `pdf_meta.py --set-meta / --attach / --extract-attachments` |
| Compress content streams | pypdf | `pdf_split.py f.pdf --pages 1-N --compress` |

## Procedure

1. **Inspect first.** Run `pdf_read.py file.pdf --meta`. Check `encrypted` (if true, decrypt first with `pdf_secure.py --decrypt`) and `likely_scanned_pages`. If pages are image-only, export them with `pdf_page_image.py --pages <scanned> --dpi 300 --out-dir imgs/` and hand the PNGs to the `references/ocr-extraction.md` skill — do not report empty text as "no content".
2. **Create.** Write a JSON spec with `write_file` (elements: `heading`, `paragraph`, `table`, `image`, `pagebreak`; optional `title`/`author` metadata; page numbers are added automatically), then run `pdf_create.py`. Verify visually with `vision_analyze` on a rendered page image if layout matters.
3. **Extract.** `--text` gives a JSON list of per-page strings; `--tables` gives row arrays per page and can also emit CSV files. Read results with `read_file`; never eyeball a binary PDF directly.
4. **Manipulate.** `pdf_merge.py` concatenates and can add one bookmark per source file; `pdf_split.py` handles page ranges (1-based, e.g. `1-3,5,9-`), rotation in 90° steps, and `--compress`. Watermark by preparing a single-page stamp PDF (e.g. via `pdf_create.py`) and overlaying it with `pdf_watermark.py`; for one-liner stamps ("sign here", diagonal DRAFT, corner labels) use `pdf_stamp.py` with text or an image at explicit coordinates.
5. **Build forms.** Write one form-spec JSON (fields with `label_box`/`entry_box` in PDF points — see `references/forms.md`), lint it with `pdf_form_layout.py` and fix every reported problem, optionally review the `--render-overlay` PNG with `vision_analyze`, then build with `pdf_make_form.py` and confirm with `pdf_read.py --fields`. Para tornar preenchível um PDF **já existente** (modelo em papel timbrado), meça com `pdfplumber` e decida: trocar poucas palavras → patches brancos + linha redesenhada; trocar **timbre, unidade contratante ou o endereço** → reconstrua a página inteira (nada do original fica extraível). Receita e critério em `references/forms.md`.
6. **Fill forms.** List fields (`--fields`) to learn exact names and types, write a UTF-8 JSON of `{"FieldName": "value"}` with `write_file` (checkboxes accept `true`/`false`; radio/choice values must match the field's export options), then `pdf_fill_form.py`. Re-read with `--fields` to confirm values landed.
7. **Metadata & attachments.** `pdf_meta.py --set-meta` writes Title/Author/Subject/Keywords (DocInfo); `--clear-meta` drops them; `--attach`/`--list-attachments`/`--extract-attachments` round-trip embedded files.
8. **Secure.** Encrypt with distinct user/owner passwords and AES-256. To remove a password you know, `--decrypt` writes an unencrypted copy.
9. **Verify** (see below) before reporting success.

## Pitfalls

- **PDF desenhado com PyMuPDF (`insert_text`): valide por extração encadeada, não por raster.** Justificação que distribui slack sem somar a largura do espaço cola palavras no texto (`Referênciae`); travessão en/em some da Helvetica; bloco de assinatura com 0–1 pt de folga encosta na linha acima. Logue o `y` final do conteúdo contra a base do rodapé, conte `list(page.widgets())` e leia `get_text('words')`/`blocks` por faixa de `y`. Receita em `references/forms.md` §3c.
- **Scanned PDFs**: empty `extract_text()` plus page images means there is no text layer. Route to `references/ocr-extraction.md`; do not fabricate text.
- **Flattening limits**: `pdf_fill_form.py --flatten` uses pypdf's flatten support, which converts widget appearances into page content. It is reliable for plain text fields and checkboxes but can drop or misrender exotic widgets (rich text, custom appearance streams, some radio groups). Verify the flattened output visually with `vision_analyze`; for bulletproof flattening use an external renderer (e.g. Ghostscript or `pdftoppm`+reassembly) as a fallback.
- **NeedAppearances**: after filling, viewers only render values if appearance streams exist. The fill script sets the AcroForm `NeedAppearances` flag so conforming viewers regenerate them; some minimal viewers ignore it — flatten if display fidelity matters.
- **`merge_page` de um `TextField` reportlab perde o `/AcroForm`**: `get_fields()` volta `None`. Mescle só o overlay de conteúdo (patches, linhas, rótulos) e crie os campos no documento final via pypdf, anexando ao `/AcroForm` do writer.
- **Widget de texto pypdf não desenha borda nem sublinhado**: campo criado sobre um espaço apagado fica flutuando num buraco branco. Desenhe a linha de preenchimento no overlay (`setLineWidth(0.7); line(x0, Y(top+11.6), x1, ...)`) — e só aceite o resultado depois de ver o valor preenchido num recorte a 200–400 dpi, não num raster de página inteira a 130 dpi.
- **Non-Latin form values**: values are stored correctly (UTF-16), but the field's default font may lack glyphs, so a viewer can show blanks even though the data round-trips. Verify with `--fields`, not just visually.
- **Compression expectations**: `--compress` only deflates content streams. Typical savings are 0–20%; it does nothing for PDFs dominated by images or already-compressed streams. It is not a substitute for image downsampling (Ghostscript territory).
- **Permission flags don't enforce**: owner-password permission bits (no-print, no-copy) are polite requests that viewers may honor; any library (including pypdf) can read and strip them. Only the user password actually gates content via encryption. Never present permission flags as security.
- **Table extraction is heuristic**: pdfplumber detects tables from ruling lines/word alignment;
  borderless or merged-cell tables may need `table_settings` tuning or manual cleanup.
- **Tabela reconstruída a partir de texto extraído pode trocar coluna de linha.** Quando o insumo é
  `extract_text()`/`pdftotext` de outro PDF, células numéricas vizinhas migram de linha e o resultado
  *parece* coerente. Reconstrua a tabela por aritmética (somas de linha e de coluna fecham?) e, se o
  original não estiver à mão para conferir célula a célula, **declare na entrega que aquela tabela foi
  reconstruída e qual foi a conferência aplicada** — número sem lastro em peça institucional é
  opinião.
- **Two-column statements/forms**: when a page holds side-by-side tables (bank statements, invoices), `pdftotext -layout` interleaves them and dumps one table's value column above the other table's descriptions, and pdfplumber's row grouping merges rows that merely share a y. First try `pdftotext -table` — on Xpdf builds it maps each row 1:1 and fixes most interleaving without any library, but you must VALIDATE the parse (unique values, expected monotonic order per group, row count equal to source) before trusting it, because `-layout` output also *looks* plausible when shifted by one row. If `-table` still misreads, extract with pymupdf coordinates (`page.get_text("words")` → group by `round(y/4)`, split cells by the x of the `DATA`/`VALOR` header tokens) or, simpler, `page.get_text("text", clip=Rect(x0,y0,x1,y1))` per column band, which returns text in reading order for that band. Check the local `pdftotext -h` first: Xpdf builds support only `-layout/-raw/-table`, with no `-tsv`/`-bbox` for coordinates.
- **Page indexing**: helper CLIs take 1-based pages; pypdf APIs are 0-based. The scripts convert — don't double-convert.
- **Rotated stamp text extraction**: pdfplumber's line grouping scrambles rotated glyphs (a 45° "DRAFT" extracts as stray letters); verify rotated stamps with `pypdf`'s `extract_text()` or a rendered image instead.
- **Radio groups**: reportlab needs ≥2 `radio()` widgets per group, fills need the slashed export value (`"/red"`), and flatten fidelity is worst for radios — see `references/forms.md`.
- **Metadata scope**: `pdf_meta.py` writes the classic DocInfo dictionary only; embedded XMP metadata (if any) is left untouched and may show different values in some viewers.
- **PDF/A is out of scope**: pypdf/reportlab cannot produce or validate conformant PDF/A. If archival conformance is required, run Ghostscript via the `terminal` tool (e.g. `gs -dPDFA=2 -dPDFACompatibilityPolicy=1 -sColorConversionStrategy=UseDeviceIndependentColor -sDEVICE=pdfwrite -o out.pdf in.pdf` with a suitable ICC profile) and validate with veraPDF — both are external installs, and the result still needs validation, not assumption.
- **Acento perdido na conversão é corrupção de dado, não cosmético.** `pdftotext` sem `-enc UTF-8` (ou com `-enc Latin1` lido como UTF-8) devolve `Gesto Oramentria` onde havia `Gestão Orçamentária`, e nome de pessoa sai sem acento — isso quebra chave de busca e casamento de registro. Converta com `pdftotext -enc UTF-8 -layout` e valide uma string acentuada conhecida antes de rodar extrator em lote; se o texto já foi gerado, reconverta tudo em vez de tentar corrigir o extrato.
- **`apply_redactions()` reconstrói o content stream: geometria medida depois dele não é confiável.** Colete desenhos, linhas e runs de sublinhado (ou grave as coordenadas já medidas como constante) **antes** de redigir — filtros que funcionavam no original passam a devolver lista vazia e o erro aparece como `AssertionError: []`, não como redaction falhada. E redija o `bbox` do caractere indesejado, não um retângulo generoso: ele come a letra vizinha e o texto extraído continua legível ("PTEI" no lugar de "OPTEI").
- **Rotation must be a multiple of 90; encrypted inputs must be decrypted before any other operation.**

## OCR de PDF escaneado (Windows, sem pip)

Quando `pdftotext` devolve vazio (~0 caracteres em `-l 1`), o PDF é escaneado e precisa de
rasterização + OCR:

```bash
pdftoppm -r 300 -gray -png -f 1 -l 3 doc.pdf pg
tesseract pg-1.png stdout -l por
```

- Poppler (pdfinfo, pdftoppm, pdftocairo, pdftotext) por winget `oschwartz10612.Poppler`
  (`%LOCALAPPDATA%\Microsoft\WinGet\Packages\...\poppler-<ver>\Library\bin`).
- Tesseract 5.4.0 por winget `UB-Mannheim.TesseractOCR`. O caminho varia por instalação:
  `C:\Program Files\Tesseract-OCR` (machine-wide) ou `%LOCALAPPDATA%\Programs\Tesseract-OCR`
  (per-user). **"Instalado com êxito" + nada em `C:\Program Files` não significa falha** (per-user) e
  o inverso também vale — procure nos dois antes de reinstalar, senão sai instalação duplicada.
- **A instalação pode trazer só `eng` e `osd`.** Antes de OCR em português, checar
  `tesseract --list-langs`; faltando `por`, baixar
  `https://github.com/tesseract-ocr/tessdata_fast/raw/main/por.traineddata` (~2 MB) para um diretório
  seu (ex.: `%LOCALAPPDATA%\hermes\tessdata`) e passar `--tessdata-dir` — gravar em
  `C:\Program Files\Tesseract-OCR\tessdata` exige admin.
- **Não julgue o idioma por `--list-langs` quando usa `--tessdata-dir`**: ele pode responder
  `(0)` com o `por.traineddata` já no lugar. A prova é rodar
  `tesseract img.png - -l por --tessdata-dir <dir>` e ver texto acentuado sair.
- **`winget install` dentro do git-bash morre com `stdin is not a tty`** — redirecione
  (`winget install --id <id> -e --accept-package-agreements --accept-source-agreements
  --disable-interactivity < /dev/null`) ou rode pelo PowerShell.
- 200 dpi com `-gray` basta para texto de legenda de prancha; 300 dpi para texto pequeno.
- Prancha CAD costuma emitir `Syntax Error: ... flate stream` — é ruído do poppler, o resultado
  do OCR continua válido.
- PDF escaneado não tem camada de texto: skills que fazem `extract_text` e recebem vazio **não**
  devem concluir "documento em branco" — rodar o pipeline acima antes.
- **Sem `pdftoppm` no PATH, rasterize com PyMuPDF**: `pymupdf.open(f)[i].get_pixmap(dpi=200).save(png)`.
  Instalar a biblioteca no venv do Hermes (que não tem `pip`) com
  `uv pip install --python <venv>/Scripts/python.exe pymupdf` — o `uv` vem de
  `winget install astral-sh.uv`. Um PDF com 0 caracteres no `pdftotext` costuma ser imagem: renderize
  e faça OCR, não reporte vazio.
- **PDF cifrado**: `doc.needs_pass` + `doc.authenticate(senha)` (retorno 0 = senha errada). Se
  nenhuma senha plausível abrir, o conteúdo é ilegível: diga isso e peça a senha ao dono do
  documento — nunca preencha o campo com o valor de um mês parecido.
- **Não use navegador headless para "ler" PDF cifrado**: `msedge --headless=new --screenshot` num
  PDF com senha devolve página branca/cinza (é o pedido de senha), o que lido como "documento vazio"
  gera conclusão errada.

## Markdown/HTML → PDF (sem LibreOffice, pandoc ou weasyprint)

Dois caminhos, com comandos e pitfalls completos em `references/html-to-pdf.md`:

- `.md` simples → `scripts/md2pdf.py entrada.md saida.pdf "Rodapé" "Cabeçalho à direita"`
  (reportlab + Segoe UI; 4º argumento em branco = sem cabeçalho).
- Peça diagramada (capa, cartões, tabela longa, folha de chancela) → **HTML + Chrome headless**:
  `scripts/md2html_pdf.py` para `.md`, ou HTML escrito à mão, impresso com
  `chrome.exe --headless=new --disable-gpu --no-pdf-header-footer --print-to-pdf=...`.

Regras que valem antes de entregar qualquer PDF gerado assim: nunca confie no `pdftotext` para
julgar layout (ele não vê tabela estourada nem linha órfã); meça `page_count` e o número de
caracteres por página com `pymupdf` e renderize cada página com `vision_analyze`; símbolo grego ou
operador (`σ`, `÷`, `×`, `≤`) pode sumir sem erro (use a palavra ou confira por extração);
`page-break-before` em título costuma deixar uma última página residual.

**Numeração de página e total declarado:** o Chrome não numera fora do conteúdo — renderize o bruto e
estampre o rodapé `Processo … — pg. X/N` com PyMuPDF depois (receita completa em
`references/html-to-pdf.md`, seção 3); o N da capa é o `page_count` do render atual e tem de ser
recontado a cada regeração.

**A cadeia é render → estampa → entrega, e editar o HTML exige reexecutar a cadeia inteira.** O script
de rodapé/`mk_*.py` só pós-processa o PDF bruto que já existe: rode-o de novo sobre uma render antiga e
o PDF entregue volta ao texto anterior — o sintoma clássico é o documento "reverter" uma versão.
Depois de cada `patch` no HTML, execute as duas etapas na mesma chamada e **prove** pelo conteúdo:
`pymupdf` → `page_count`, `len(page.get_text())` por página e `grep -c` das frases novas (tem de ser
≥ 1) e das frases removidas (tem de ser 0). Sem essa contagem, a entrega é palpite.

## Verification

 `<ol>` sempre abre em 1; o conversor precisa emitir
  `start="0"` a partir do número do próprio `.md`, senão a "regra zero" vira "regra um" e todas as
  referências cruzadas do documento apontam para o item errado.
- **Escape HTML antes de qualquer regex de formatação.** Na ordem inversa, `<` e `>` do texto viram
tag e o trecho desaparece do PDF sem erro.
- **Descrição extraída de outro arquivo para virar célula de tabela: remova `**`/`*`**, senão o
  anexo sai com asteriscos literais no meio da frase.
- **Sem `--no-pdf-header-footer` o Chrome carimba URL e data** no topo e no pé de cada página.
- **Conferir com imagem, não com texto:** `pdfinfo out.pdf | grep Pages`, `pdftoppm -png -r 90` nas
  páginas com tabela/anexo + `vision_analyze`, e `pdftotext out.pdf - | grep -c '\*\*'` = 0 como
  prova rápida de que nenhum marcador de markdown sobrou.
- **Símbolo grego (`σ`, `μ`, `≤`) pode sumir no Chrome→PDF sem erro nenhum** — o glifo não existe na
  fonte escolhida e o trecho simplesmente não aparece (a frase continua legível, o que esconde o
  defeito). Prefira a palavra ("desvio", "média") em documento institucional e confirme por extração:
  `pdftotext out.pdf - | grep -c 'σ'` tem de bater com o que você escreveu; se der menos, troque o
  símbolo. Diferente do reportlab, aqui não há aviso de fonte.
- **`page-break-before: always` num título pode fabricar uma última página quase vazia** (a folha de
  assinatura cai sozinha). Antes de aceitar, meça texto por página:
  `py -3.15 -c "import pymupdf;d=pymupdf.open(r'C:/saida/peca.pdf');print(d.page_count,[len(p.get_text()) for p in d])"`
  — qualquer página com poucas dezenas de caracteres é defeito. A correção é quase sempre compactar
  espaçamento (`margin-top`/`padding-top` do bloco final, margem do `h2`) para reabsorver a sobra na
  página anterior, **não** voltar a quebra e deixar título órfão no pé: as duas falhas são a mesma
  moeda. Regere e reconte até `page_count` cair e nenhuma página ficar residual.
- **Edite o HTML por `patch`, nunca reescrevendo o arquivo inteiro** depois de ajustes de CSS: um
  `write_file` sobre arquivo já lido parcialmente é recusado e custa uma rodada; trocas pontuais de
  CSS (`thead{display:table-header-group}`, `tr{page-break-inside:avoid}`, `h2.pb`) são exatamente o
  caso do `patch`.
- **HTML fica em diretório temporário por padrão** (`--keep-html` para guardar ao lado do `.md`):
  entrega é o PDF, o intermediário só polui a pasta.

## Verification

- **Laudo de layout é medido, não olhado:** audite estouro de margem por código (todas as
  `page.get_drawings()` e as bboxes de linha de `page.get_text('dict')` contra o limite direito) e
  conte as strings que deveriam ter desaparecido no texto extraído. Linha fina (0,9 pt) e texto
  transbordado somem num raster de página inteira a 110 dpi e a entrega "parece boa" com defeito.
- After create/merge/split: `pdf_read.py out.pdf --meta` — confirm `page_count`, and per-page `rotation` when you rotated.
- After extraction: check the JSON is non-empty and spot-check a known string or cell.
- Form design loop: `pdf_form_layout.py spec.json` must exit 0; then `--render-overlay boxes.png --pdf form.pdf` and review the PNG with `vision_analyze` (red = entry boxes with field names, blue = label boxes) asking about overlaps, misalignment, and labels detached from their fields. Iterate spec → lint → overlay until clean.
- After building a form: `pdf_read.py form.pdf --fields` lists every spec field with the right type and options.
- After form fill: `pdf_read.py filled.pdf --fields` and compare values (exact match, including non-ASCII).
- After stamping: re-extract text (pypdf for rotated stamps) or render the page with `pdf_page_image.py` and inspect with `vision_analyze`.
- After metadata/attachment edits: `pdf_read.py --meta` / `pdf_meta.py --list-attachments`, and re-extract an attachment to byte-compare.
- After encrypt: `--meta` shows `"encrypted": true` and opening without a password fails; after decrypt, text extraction matches the original.
- For anything visual (watermarks, flattened forms), render and inspect with `vision_analyze`.
