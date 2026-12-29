#!/usr/bin/env python3
"""Converte um arquivo Markdown em PDF (reportlab), com tabelas de célula que quebra linha.

Uso: python md2pdf.py entrada.md saida.pdf ["Título no rodapé"]
Suporta: #/##/###, parágrafos, listas (- e 1.), citação (>), régua (---), tabelas com pipes,
negrito **x**, código `x`, itálico *x*.
"""
from __future__ import annotations

import re
import sys
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

ACCENT = colors.HexColor("#1f4e79")
GREY = colors.HexColor("#666666")
LINE = colors.HexColor("#c9c9c9")
HEAD_BG = colors.HexColor("#e8eef5")

# Helvetica não tem seta nem pictograma; Segoe UI tem, e é a fonte nativa do Windows.
FONT, FONT_B, FONT_I, FONT_BI = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Helvetica-BoldOblique"
try:
    reg = {"segoeui.ttf": "SegoeUI", "segoeuib.ttf": "SegoeUI-Bold",
           "segoeuii.ttf": "SegoeUI-Italic", "segoeuiz.ttf": "SegoeUI-BoldItalic"}
    for fn, name in reg.items():
        pdfmetrics.registerFont(TTFont(name, rf"C:\Windows\Fonts\{fn}"))
    pdfmetrics.registerFontFamily("SegoeUI", normal="SegoeUI", bold="SegoeUI-Bold",
                                  italic="SegoeUI-Italic", boldItalic="SegoeUI-BoldItalic")
    FONT, FONT_B, FONT_I, FONT_BI = "SegoeUI", "SegoeUI-Bold", "SegoeUI-Italic", "SegoeUI-BoldItalic"
except Exception:  # fonte ausente: cai para a base, trocando os glifos exóticos no inline()
    pass

BODY = ParagraphStyle("body", fontName=FONT, fontSize=9.5, leading=13.5,
                      alignment=TA_JUSTIFY, spaceAfter=4)
BULLET = ParagraphStyle("bullet", parent=BODY, leftIndent=10, bulletIndent=2, alignment=TA_LEFT)
QUOTE = ParagraphStyle("quote", parent=BODY, leftIndent=10, textColor=colors.HexColor("#333333"),
                       fontName=FONT_I)
H1 = ParagraphStyle("h1", fontName=FONT_B, fontSize=17, leading=21, textColor=ACCENT,
                    spaceAfter=8, keepWithNext=1)
H2 = ParagraphStyle("h2", fontName=FONT_B, fontSize=12.5, leading=16, textColor=ACCENT,
                    spaceBefore=10, spaceAfter=5, keepWithNext=1)
H3 = ParagraphStyle("h3", fontName=FONT_B, fontSize=10.5, leading=14,
                    textColor=colors.HexColor("#333333"), spaceBefore=8, spaceAfter=3, keepWithNext=1)
TCELL = ParagraphStyle("cell", fontName=FONT, fontSize=8.2, leading=10.4)
THEAD = ParagraphStyle("cellh", fontName=FONT_B, fontSize=8.2, leading=10.4,
                       textColor=colors.black)


def inline(text: str) -> str:
    """Escapa XML e aplica negrito/código/itálico sem quebrar o que já é marcação."""
    text = escape(text)
    if FONT == "Helvetica":
        text = text.replace("→", "->")
    text = text.replace("⚠", '<b>[ATENÇÃO]</b>')
    text = re.sub(r"`([^`]+)`", r'<font name="Courier" size="8.6">\1</font>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", text)
    return text


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def is_block_start(text: str) -> bool:
    return (not text or text.startswith(("#", "|", ">", "- ", "* "))
            or bool(re.fullmatch(r"-{3,}", text)) or bool(re.match(r"\d+[.)]\s", text)))


def gather(first: str, lines: list[str], idx: int) -> tuple[str, int]:
    """Junta a linha do item de lista com as linhas de continuação (as que vêm indentadas)."""
    buf = [first]
    j = idx + 1
    while j < len(lines):
        nxt = lines[j].strip()
        if is_block_start(nxt):
            break
        buf.append(nxt)
        j += 1
    return " ".join(buf), j


def build(md_path: str, out_path: str, footer_title: str, header_right: str = "") -> dict:
    with open(md_path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()

    story: list = []
    i = 0
    title = "Documento"
    doc_title = None
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # régua
        if re.fullmatch(r"-{3,}", stripped):
            story.append(Spacer(1, 6))
            i += 1
            continue

        # títulos
        m = re.match(r"(#{1,3})\s+(.*)", stripped)
        if m:
            level, txt = len(m.group(1)), m.group(2).strip()
            if doc_title is None:
                doc_title = re.sub(r"\*\*|`", "", txt)
            story.append(Paragraph(inline(txt), {1: H1, 2: H2, 3: H3}[level]))
            i += 1
            continue

        # tabela
        if stripped.startswith("|") and i + 1 < len(lines) and re.match(
                r"^\|[\s:|-]+\|$", lines[i + 1].strip()):
            header = split_row(stripped)
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i].strip()))
                i += 1
            ncols = max([len(header)] + [len(r) for r in rows])
            header += [""] * (ncols - len(header))
            rows = [r + [""] * (ncols - len(r)) for r in rows]
            # largura proporcional ao texto, com piso e teto
            comp = []
            for c in range(ncols):
                longest = max(len(header[c]), *(len(r[c]) for r in rows))
                comp.append(min(max(longest, 8), 60))
            total = sum(comp)
            avail = A4[0] - 36 * mm
            widths = [avail * c / total for c in comp]
            data = [[Paragraph(inline(c), THEAD) for c in header]] + \
                   [[Paragraph(inline(c), TCELL) for c in r] for r in rows]
            t = Table(data, colWidths=widths, repeatRows=1)
            t.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]))
            story.append(t)
            story.append(Spacer(1, 8))
            continue

        # lista com marcador
        m = re.match(r"[-*]\s+(.*)", stripped)
        if m:
            txt, i = gather(m.group(1), lines, i)
            story.append(Paragraph(inline(txt), BULLET, bulletText="•"))
            continue

        # lista numerada
        m = re.match(r"(\d+)[.)]\s+(.*)", stripped)
        if m:
            txt, i = gather(m.group(2), lines, i)
            story.append(Paragraph(inline(txt), BULLET, bulletText=m.group(1) + "."))
            continue

        # citação
        if stripped.startswith(">"):
            story.append(Paragraph(inline(stripped.lstrip("> ").strip()), QUOTE))
            i += 1
            continue

        # parágrafo (junta linhas até linha vazia / próximo bloco)
        txt, i = gather(stripped, lines, i)
        # justificar linha com URL longa cria rios de espaço; esses parágrafos vão à esquerda
        estilo = BODY
        if any(len(tok) > 45 for tok in txt.split()):
            estilo = ParagraphStyle("body-left", parent=BODY, alignment=TA_LEFT)
        if re.fullmatch(r"\*\*.+\*\*", txt.strip()):
            # "Bloco A — ..." (rótulo em negrito) não pode ficar sozinho no pé da página
            estilo = ParagraphStyle("label", parent=estilo, keepWithNext=1)
        story.append(Paragraph(inline(txt), estilo))

    def decorate(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.5)
        canvas.line(18 * mm, A4[1] - 14 * mm, A4[0] - 18 * mm, A4[1] - 14 * mm)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GREY)
        canvas.drawString(18 * mm, A4[1] - 12 * mm, footer_title)
        canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 12 * mm, header_right)
        canvas.line(18 * mm, 14 * mm, A4[0] - 18 * mm, 14 * mm)
        canvas.drawCentredString(A4[0] / 2, 9 * mm, f"Página {doc.page}")
        canvas.restoreState()

    doc = BaseDocTemplate(out_path, pagesize=A4, title=doc_title or title,
                          author="Hermes Agent",
                          leftMargin=18 * mm, rightMargin=18 * mm,
                          topMargin=20 * mm, bottomMargin=18 * mm)
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=decorate)])
    doc.build(story)
    return {"pdf": out_path, "blocos": len(story), "titulo": doc_title}


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        raise SystemExit(2)
    print(build(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "Documento",
                sys.argv[4] if len(sys.argv) > 4 else ""))
