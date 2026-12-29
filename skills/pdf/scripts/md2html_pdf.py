#!/usr/bin/env python3
"""Markdown -> HTML -> PDF sem dependencia externa (biblioteca padrao + Chrome headless).

Uso:
    python md2html_pdf.py entrada.md -o saida.pdf --title "Titulo" --subtitle "linha fina"
    python md2html_pdf.py entrada.md --appendix DIR --html-only

--appendix DIR  acrescenta um anexo com tabela dos arquivos de references/, templates/ e
                scripts/ de DIR: caminho, numero de linhas e primeira linha util.
--html-only     escreve so o .html (iterar o CSS sem reimprimir).
--chrome PATH   forca o binario do navegador (senao procura Chrome/Edge nos locais usuais).

Entende: #/##/###/####, tabelas com pipe, listas com continuacao indentada, **negrito**,
*cursiva*, `codigo`, blocos ```, citacao >. Numera lista ordenada a partir do numero do .md
(inclusive 0.).

NAO substitui scripts/md2pdf.py: ali o PDF e desenhado pelo reportlab e serve para peca de
texto corrido. Este aqui existe para documento diagramado (capa, cartoes, tabela que repete
cabecalho na virada de pagina), onde quem manda no layout e o motor CSS/print do navegador.

Conferir SEMPRE depois de gerar: pdfinfo (paginas), pdftoppm -png -r 90 + vision_analyze nas
paginas com tabela/anexo, e `pdftotext out.pdf - | grep -c '\*\*'` = 0 (markdown nao convertido).
"""
from __future__ import annotations

import argparse
import html
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
]

CSS = """
@page { size: A4; margin: 18mm 16mm 16mm; }
* { box-sizing: border-box; }
body { font: 10.5pt/1.5 "Segoe UI", Arial, sans-serif; color:#1a1f24; margin:0; }
header.cover { border-left:5px solid #1f6feb; padding:6px 0 6px 16px; margin-bottom:22px; }
header.cover h1 { font-size:22pt; margin:0 0 4px; letter-spacing:-.3px; }
header.cover p { margin:0; color:#5b6672; font-size:10pt; }
.meta { display:flex; gap:10px; margin:14px 0 26px; }
.meta div { flex:1; border:1px solid #e2e6ea; border-radius:6px; padding:8px 10px; }
.meta b { display:block; font-size:15pt; color:#1f6feb; }
.meta span { font-size:8.5pt; color:#5b6672; text-transform:uppercase; letter-spacing:.4px; }
h2 { font-size:13pt; margin:22px 0 8px; padding-bottom:4px; border-bottom:1px solid #e2e6ea; page-break-after:avoid; }
h3 { font-size:11pt; margin:16px 0 6px; page-break-after:avoid; }
h4 { font-size:10.5pt; margin:12px 0 4px; }
p { margin:0 0 9px; text-align:justify; }
ul, ol { margin:0 0 10px; padding-left:20px; }
li { margin-bottom:6px; text-align:justify; }
ul li::marker { color:#1f6feb; }
code { font: 9pt ui-monospace, Consolas, monospace; background:#f2f4f7; padding:1px 4px; border-radius:3px; color:#9a3412; }
pre { background:#f6f8fa; border:1px solid #e2e6ea; border-radius:6px; padding:10px; overflow:auto; }
blockquote { margin:0 0 10px; padding:8px 12px; background:#f6f9ff; border-left:3px solid #1f6feb; }
table { width:100%; border-collapse:collapse; margin:0 0 12px; font-size:9.5pt; }
th { background:#f2f4f7; text-align:left; font-size:9pt; text-transform:uppercase; letter-spacing:.3px; color:#45505c; }
th, td { border:1px solid #e2e6ea; padding:5px 8px; vertical-align:top; }
tr { page-break-inside:avoid; }
td.f { font: 8.6pt ui-monospace, Consolas, monospace; color:#0b5cad; }
td.n { text-align:right; color:#7a8794; }
.pb { page-break-before:always; }
footer { margin-top:26px; border-top:1px solid #e2e6ea; padding-top:8px; font-size:8pt; color:#8b97a3; }
"""


def inline(t: str) -> str:
    """Escape primeiro, marcadores depois: inverter a ordem faz o `<` do texto virar tag."""
    t = html.escape(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r'(?<!["=>])(https?://[^\s<)]+)', r'<a href="\1">\1</a>', t)
    return t.replace("...", "\u2026")


def _is_table_sep(s: str) -> bool:
    return bool(re.fullmatch(r"\s*\|?[\s:|-]+\|[\s:|-]*", s)) and "-" in s


def md_to_html(body: str) -> str:
    lines = body.split("\n")
    out: list[str] = []
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].rstrip()
        if not s.strip():
            i += 1
            continue

        if s.startswith("#"):
            lvl = len(s) - len(s.lstrip("#"))
            tag = f"h{min(lvl, 4)}"
            out.append(f"<{tag}>{inline(s[lvl:].strip())}</{tag}>")
            i += 1
            continue

        if s.lstrip().startswith("|") and i + 1 < n and _is_table_sep(lines[i + 1]):
            header = [c.strip() for c in s.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            t = ["<table><thead><tr>"] + [f"<th>{inline(c)}</th>" for c in header] + ["</tr></thead><tbody>"]
            for r in rows:
                t.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            t.append("</tbody></table>")
            out.append("".join(t))
            continue

        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", s)
        if m:
            ordered = m.group(2)[0].isdigit()
            tag = "ol" if ordered else "ul"
            first = m.group(2)
            buf = m.group(3)
            items: list[str] = []
            i += 1
            while i < n:
                nxt = lines[i]
                if not nxt.strip():
                    j = i + 1
                    while j < n and not lines[j].strip():
                        j += 1
                    if j < n and (re.match(r"^\s+", lines[j]) or re.match(r"^\s*([-*]|\d+\.)\s+", lines[j])):
                        i = j
                        continue
                    break
                mm = re.match(r"^\s*([-*]|\d+\.)\s+(.*)$", nxt)
                if mm:
                    items.append(buf)
                    buf = mm.group(2)
                    i += 1
                    continue
                if re.match(r"^\s+\S", nxt):
                    buf += " " + nxt.strip()
                    i += 1
                    continue
                break
            items.append(buf)
            # <ol> renumerа a partir de 1: lista que comeca em 0. precisa de start="0".
            start = f' start="{first[0]}"' if ordered and first[0] != "1" else ""
            out.append(f"<{tag}{start}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
            continue

        if s.startswith(">"):
            buf = []
            while i < n and lines[i].startswith(">"):
                buf.append(lines[i].lstrip(">").strip())
                i += 1
            out.append("<blockquote>" + inline(" ".join(buf)) + "</blockquote>")
            continue

        if s.startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].startswith("```"):
                buf.append(html.escape(lines[i]))
                i += 1
            i += 1
            out.append("<pre><code>" + "\n".join(buf) + "</code></pre>")
            continue

        buf = [s]
        i += 1
        while i < n and lines[i].strip() and not re.match(r"^\s*([-*]|\d+\.)\s+|^#|^\||^>", lines[i]):
            buf.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline(' '.join(buf))}</p>")

    return "\n".join(out)


SKIP_PREFIXES = (
    "#", "---", "name:", "description:", "version:", "author:", "license:",
    "platforms:", "metadata:", "hermes:", "tags:",
)


def appendix_table(root: pathlib.Path) -> tuple[str, int, int]:
    rows, total = [], 0
    for d in ("references", "templates", "scripts"):
        p = root / d
        if not p.is_dir():
            continue
        for f in sorted(p.glob("*")):
            if not f.is_file():
                continue
            txt = f.read_text(encoding="utf-8", errors="replace")
            desc = ""
            for line in txt.split("\n"):
                line = line.strip()
                if line and not line.startswith(SKIP_PREFIXES):
                    desc = line
                    break
            # ** e * sao marcadores de markdown: sem tirar, a tabela sai com asterisco literal.
            desc = re.sub(r"\*\*?", "", desc)[:150]
            n_lines = len(txt.split("\n"))
            total += n_lines
            rows.append((f"{d}/{f.name}", n_lines, desc))
    body = "\n".join(
        f'<tr><td class="f">{html.escape(a)}</td><td class="n">{b}</td><td>{html.escape(c)}</td></tr>'
        for a, b, c in rows
    )
    table = (
        '<table><thead><tr><th style="width:26%">arquivo</th><th style="width:7%">linhas</th>'
        f"<th>do que trata</th></tr></thead><tbody>{body}</tbody></table>"
    )
    return table, len(rows), total


def build(md_text: str, title: str, subtitle: str, appendix: pathlib.Path | None, footer: str) -> str:
    body = md_text
    if md_text.startswith("---"):
        body = md_text.split("---", 2)[2]
    rendered = md_to_html(body)
    parts = [
        '<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">',
        f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body>",
        '<header class="cover">',
        f"<h1>{html.escape(title)}</h1>",
    ]
    if subtitle:
        parts.append(f"<p>{inline(subtitle)}</p>")
    parts.append("</header>")
    parts.append(rendered)
    if appendix is not None:
        table, n_files, total_lines = appendix_table(appendix)
        parts.append('<div class="pb"></div>')
        parts.append(f"<h2>Anexo &mdash; arquivos de apoio ({n_files} arquivos, {total_lines} linhas)</h2>")
        parts.append(table)
    if footer:
        parts.append(f"<footer>{html.escape(footer)}</footer>")
    parts.append("</body></html>")
    return "\n".join(parts)


def chrome_path(explicit: str | None) -> str:
    if explicit:
        return explicit
    for c in CHROME_CANDIDATES:
        if pathlib.Path(c).exists():
            return c
    for name in ("google-chrome", "chromium", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    sys.exit("nenhum Chrome/Edge encontrado: passe --chrome PATH ou use --html-only")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Markdown -> HTML -> PDF sem dependencia externa")
    ap.add_argument("input", type=pathlib.Path)
    ap.add_argument("-o", "--output", type=pathlib.Path)
    ap.add_argument("--title")
    ap.add_argument("--subtitle", default="")
    ap.add_argument("--appendix", type=pathlib.Path)
    ap.add_argument("--footer", default="")
    ap.add_argument("--html-only", action="store_true")
    ap.add_argument("--keep-html", action="store_true")
    ap.add_argument("--chrome")
    a = ap.parse_args(argv)

    md_text = a.input.read_text(encoding="utf-8")
    title = a.title or a.input.stem
    doc = build(md_text, title, a.subtitle, a.appendix, a.footer)

    if a.keep_html or a.html_only:
        html_path = a.input.with_suffix(".html")
    else:
        html_path = pathlib.Path(tempfile.mkdtemp(prefix="md2html-")) / (a.input.stem + ".html")
    html_path.write_text(doc, encoding="utf-8")

    if a.html_only:
        print(html_path)
        return 0

    out = a.output or a.input.with_suffix(".pdf")
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        chrome_path(a.chrome),
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        f"--print-to-pdf={out.resolve()}",
        html_path.resolve().as_uri(),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not out.exists():
        sys.stderr.write(r.stdout + r.stderr)
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
