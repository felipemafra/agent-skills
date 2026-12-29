---
name: onenote-to-drive-export
description: "Extract OneNote pages' attachments/images to Drive."
version: 1.0.0
metadata:
  hermes:
    tags: [OneNote, Google Drive, PDF, COM, PowerShell]
---

# OneNote → Google Drive (attachments only)

Use when migrating OneNote notebooks to Google Drive keeping the **attached PDFs and images** instead of exporting whole pages as PDF.

## Enumerate through section groups — or silently lose half the notebook

Notebook children are a mix of `Section` **and** `SectionGroup`, and grouping is how people file old years. Walking only direct `Section` children dropped 412 of 877 pages in one notebook (groups `Arquivo` and `NFs`, 16 sections) and the loss was invisible: the run reported success.

```powershell
# recurse one level at least; skip OneNote_RecycleBin
foreach ($grp in $nb.ChildNodes) { if ($grp.LocalName -eq 'SectionGroup' -and $grp.name -ne 'OneNote_RecycleBin') { ... } }
```

Gate every run on a completeness check before extracting: print page counts per notebook/section, and compare the total with `GetHierarchy` output captured at full depth or with a previously saved hierarchy dump. A total that is short by hundreds of pages is section groups, not empty pages. Mirror the group in the destination (`Pagamentos/<Group>/<Section>`) so the original filing survives.

For a migration driven by cancelling a subscription, completeness is the whole point: enumerate **all** notebooks in the account, report which ones were migrated, which are empty, and which live on a different (work) account, so the user can cancel knowing exactly what remains.

## Why not page exports

`Application.Publish(pageId, path, 3)` (PDF) produces a page render whose text starts with the page title + date + `Página 1 de <Section>` and whose Producer is `Microsoft® OneNote®` (stored UTF-16). Those files are useless for search/receipts and duplicate the attachments. Detect them by scanning bytes for `OneNote` in the PDF, or the `_Secao_Completa_*` naming used by section exports, and trash them.

## COM calling conventions (Windows, PowerShell 5.1)

`win32com` late binding fails on `GetHierarchy` (`AttributeError`), and `gencache.EnsureDispatch` refuses OneNote. Drive it from PowerShell instead and hand files to Python afterwards:

```powershell
$on = New-Object -ComObject OneNote.Application
[string]$hier=''; $on.GetHierarchy('', 4, [ref]$hier)      # 4 = notebooks>sections>pages
[string]$xml='';  $on.GetPageContent($pageId, [ref]$xml, 5) # note: out xml is the 2nd arg
```

Never name a variable `$PID` in these scripts — it is read-only and the run dies before touching OneNote.

## piInfo flags and the silent-drop trap

`piBasic=0`, `piBinaryData=1`, `piSelection=2`, `piFileData=4`, `piBinaryDataFileData=5`, `piAll=7`.

With any binary flag OneNote **silently omits** objects whose content is not cached locally (cloud-only notebooks), so `Image`/`InsertedFile` nodes simply disappear from the XML — an empty outline comes back instead. Always:

1. Read the count with `piBasic (0)` as the expectation.
2. `NavigateTo($pageId, '', $false)` to force the page to load, then poll `GetPageContent(...,5)` every ~2 s until node counts match and every `Data` element is non-empty (10 tries is enough; ~4 s/page overall).
3. If one image is still missing, `NavigateTo($pageId, $imageObjectID, $false)` — navigating to the object forces that single object's binary to load. This recovered 15/15 stubborn printouts.

## Attachment bytes live in the temp cache

`<one:InsertedFile preferredName="..." pathCache="C:\...\Temp\{GUID}.bin">` has an empty element body. After the page is opened, the file at `pathCache` holds the real bytes (verify magic: `%PDF`, PNG, JPEG). Copy it; do not try to base64-decode the node.

Attachments often appear only in the binary-enabled XML, so the `piBasic` pass undercounts files (95 vs 160 in one notebook). Take the union.

## Output shape

- Page has an `InsertedFile` → emit only the attachment(s). Its printout images are the same document rendered as page images; skip them (they were ~279 of 631 images).
- Page has no attachment → emit its images, named after the page; multiple images get `pagina_1`, `pagina_2`, …
- Attachment naming: keep `preferredName` when descriptive (collapse `x.pdf.pdf` → `x.pdf`); replace generic names (`shareFile.pdf`, `file.pdf`, `comprovante.pdf`) with the page name.
- Sanitize `[\\/:*?"<>|]`, cap ~110 chars, dedupe per folder (append ` (2)`), and hash every file — identical content under two page names is common.

## Verificar cobertura depois de migrar (antes de descartar o OneNote)

Comparar página por página é o único jeito de responder "está tudo guardado?". Procedimento que
funcionou em 847 páginas (2 blocos):

1. `GetHierarchy(nbID, 4)` → JSON com `{notebook, secao, pagina, data, id}` de todas as páginas.
   Contar por seção e apresentar a tabela; é o denominador da verificação.
2. Inventariar o destino pela API (`name contains 'FIN-'`) e casar por nome normalizado (sem acento,
   sem extensão) contra a lista de páginas, com score = tokens da página ∩ tokens do arquivo.
   Regra prática: ≥0,7 = casado; 0,5–0,7 com página curta (≤3 tokens) = casado; abaixo = conferir.
3. **As páginas que sobram precisam de segunda passada, não de conclusão apressada.** Abrir cada uma
   com `GetPageContent(id, [ref]$xml, 0)` (piBasic) e depois `5` (piAll) e contar `one:Image`,
   `one:InsertedFile` e `one:TextRun`. Página com `img=0, arq=0, txt=0` é **página vazia** — não há
   nada a migrar e ela não é perda. Sem esse passo, páginas vazias (típicas de seções como "Vizinhos",
   nomeadas só pelo número do apto) entram no relatório como "documento faltante".
4. Para as que têm conteúdo, listar 2–3 candidatos por token no Drive e classificar em: correspondência
   óbvia (nome diferente), candidato fraco, sem candidato. Só o último grupo é lacuna real.

Medido: 815/847 casadas direto, 11 vazias, 5 com nome diferente, 16 a conferir — das quais 8 sem
nenhum candidato (NFs de móveis/eletrodomésticos). Entregar o CSV com `imagens`, `arquivos`,
`anexos`, `vazia` e `candidato_drive` e deixar a decisão de reextrair para o usuário.

## Google Drive side

- Skip uploads whose md5 already exists in the target folder (`files.list` returns `md5Checksum`); Drive happily stores same-name duplicates.
- Compare names case-insensitively before uploading, otherwise you get `Aluguel 2025-01.pdf` next to `aluguel 2025-01.pdf`.
- After trashing the old page exports, run a rename pass that strips ` (2)`, ` (3)` suffixes once the base name is free again.
- Trash (never permanent delete) the exports and report counts; the user may have hand-uploaded files in the same folders that must survive.
- Creating the target tree: `ensure_folder` must return the root id for the top-level name (`Pagamentos`) before recursing on the parent, otherwise a missing intermediate folder recurses forever (`RecursionError`). Cheapest fix is a base case, and re-running the whole upload afterwards is safe because md5 skipping makes it idempotent.
- Run the upload in one background process and poll its log; a crash 300 files in costs nothing when the retry skips finished items by hash.
