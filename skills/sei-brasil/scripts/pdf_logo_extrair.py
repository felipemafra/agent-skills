#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extrai a faixa de logotipos do topo de um PDF exportado do SEI para PNG.

Por que existe: o documento que se monta fora do SEI para anexar ao processo tem de sair com
o mesmo cabecalho do export da unidade (faixa de logotipos + bloco de endereco no pe da
pagina 1). A faixa e um /XObject de imagem da pagina 1 e, nas instalacoes medidas, ela tem
/SMask: os pixels "vazios" sao PRETO no canal RGB. Salvar a imagem sem compor sobre branco
entrega a faixa com fundo preto -- defeito que ja voltou pelo usuario.

Uso:
  python pdf_logo_extrair.py export_do_sei.pdf              # -> export_do_sei.logo.png
  python pdf_logo_extrair.py export_do_sei.pdf -o faixa.png
  python pdf_logo_extrair.py export_do_sei.pdf --pagina 1 --listar
  python pdf_logo_extrair.py export_do_sei.pdf --min-proporcao 4

Codigos de saida: 0 extraiu; 1 nao achou imagem candidata; 2 faltou dependencia.
"""
import argparse
import io
import os
import sys


def dependencias():
    """Import dentro da funcao: --help tem de funcionar sem pypdf/Pillow instalados."""
    try:
        from pypdf import PdfReader  # noqa
        from PIL import Image  # noqa
    except ImportError as exc:
        print(f"falta dependencia: {exc.name}")
        print("  pip install pypdf pillow")
        raise SystemExit(2)
    return PdfReader, Image


def imagens(reader, pagina):
    """(nome, objeto) de cada /XObject de imagem da pagina."""
    try:
        pg = reader.pages[pagina - 1]
    except IndexError:
        raise SystemExit(f"o PDF tem {len(reader.pages)} pagina(s): nao existe a pagina {pagina}")
    xo = (pg.get("/Resources") or {}).get("/XObject") or {}
    saida = []
    for nome, ref in xo.items():
        obj = ref.get_object() if hasattr(ref, "get_object") else ref
        if obj.get("/Subtype") == "/Image":
            saida.append((nome, obj))
    return saida


def para_rgb(obj, Image):
    """Decodifica a imagem compondo sobre BRANCO quando ha /SMask (transparencia)."""
    base = Image.open(io.BytesIO(obj.get_data())).convert("RGB")
    smask = obj.get("/SMask")
    if smask is not None:
        mascara = smask.get_object() if hasattr(smask, "get_object") else smask
        dados = mascara.get_data()
        w, h = base.size
        try:
            alpha = Image.frombytes("L", (w, h), dados)
        except Exception:
            alpha = Image.open(io.BytesIO(dados)).convert("L")
        fundo = Image.new("RGB", (w, h), (255, 255, 255))
        fundo.paste(base, mask=alpha)
        base = fundo
    return base


def main():
    ap = argparse.ArgumentParser(description="Extrai a faixa de logotipos do topo de um PDF exportado do SEI.")
    ap.add_argument("pdf", help="PDF exportado do SEI (o documento irmao serve de referencia)")
    ap.add_argument("-o", "--saida", help="PNG de saida (padrao: <pdf>.logo.png)")
    ap.add_argument("--pagina", type=int, default=1, help="pagina onde esta a faixa (padrao: 1)")
    ap.add_argument("--min-proporcao", dest="proporcao", type=float, default=6.0,
                    help="largura/altura minima para aceitar a imagem como faixa (padrao: 6)")
    ap.add_argument("--listar", action="store_true", help="lista as imagens da pagina e nao grava nada")
    a = ap.parse_args()

    PdfReader, Image = dependencias()
    if not os.path.exists(a.pdf):
        print(f"nao encontrei {a.pdf}")
        return 1
    reader = PdfReader(a.pdf)
    cands = imagens(reader, a.pagina)
    if not cands:
        print(f"pagina {a.pagina} sem imagem: a faixa esta em outra pagina? (--pagina N)")
        return 1
    linhas = []
    for nome, obj in cands:
        w, h = int(obj.get("/Width")), int(obj.get("/Height"))
        linhas.append((nome, obj, w, h, w / h if h else 0, obj.get("/SMask") is not None))
    if a.listar:
        for nome, _, w, h, prop, tem in linhas:
            print(f"{nome}  {w}x{h}  proporcao {prop:.1f}  SMask={'sim' if tem else 'nao'}")
        return 0
    largas = [x for x in linhas if x[4] >= a.proporcao]
    if not largas:
        print(f"nenhuma imagem com proporcao >= {a.proporcao} nesta pagina; use --listar e ajuste --min-proporcao")
        return 1
    nome, obj, w, h, prop, tem = max(largas, key=lambda x: x[2] * x[3])
    img = para_rgb(obj, Image)
    saida = a.saida or os.path.splitext(a.pdf)[0] + ".logo.png"
    img.save(saida)
    canto = img.getpixel((0, 0))
    print(f"{saida} | {img.size[0]}x{img.size[1]} px | origem {nome} proporcao {prop:.1f} | SMask={'sim' if tem else 'nao'}")
    if min(canto) < 200:
        print(f"aviso: canto superior esquerdo = {canto}, nao e branco; confira se a faixa tem fundo proprio")
    else:
        print("canto superior esquerdo branco: fundo OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
