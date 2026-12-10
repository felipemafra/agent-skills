#!/usr/bin/env python3
"""Anonimiza dados pessoais de documentos antes de enviar texto a um LLM externo.

Regra de ouro: o conteudo BRUTO nunca sai para stdout por padrao.
Saida padrao = apenas relatorio de contagens. O texto anonimizado vai para arquivo.

Uso:
  python anonimizar.py <arquivo> [-o saida.txt] [--relatorio-json]
  python anonimizar.py <arquivo> --check          # gate: exit 3 se achar PII
  python anonimizar.py <arquivo> --stdout         # mostra o texto anonimizado
  python anonimizar.py <arquivo> --restaurar <mapa.json> [-o original.txt]

Formatos de entrada: .pdf (pdftotext), .docx/.xlsx/.pptx (unzip+xml), .html/.htm, .txt/.md
Mapa de reidentificacao: %LOCALAPPDATA%/sei-pii/maps/ (FORA do repositorio, nao sincroniza).
"""
from __future__ import annotations

import argparse
import hashlib
import html
from html.parser import HTMLParser
from html import unescape
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

# ---------------------------------------------------------------- extracao

def _extract_pdf(path: Path) -> str:
    for exe in ("pdftotext", "pdftotext.exe"):
        try:
            with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tmp:
                out = tmp.name
            subprocess.run([exe, "-layout", "-enc", "UTF-8", str(path), out],
                           check=True, capture_output=True)
            txt = Path(out).read_text(encoding="utf-8", errors="replace")
            os.unlink(out)
            return txt
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
    raise RuntimeError("pdftotext nao encontrado no PATH (instale poppler)")


def _extract_ooxml(path: Path) -> str:
    """docx/pptx/xlsx: concatena o texto dos XML internos (stdlib puro)."""
    parts: list[str] = []
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist()
                 if re.match(r"(word/document|word/(header|footer)\d*|ppt/slides/slide\d+|xl/sharedStrings)\.xml$", n)
                 or n.startswith("xl/worksheets/sheet")]
        for n in sorted(names):
            raw = z.read(n).decode("utf-8", "replace")
            raw = re.sub(r"</(w:p|a:p|row)>", "\n", raw)
            parts.append(unescape(re.sub(r"<[^>]+>", "", raw)))
    return "\n".join(parts)


class _HTMLText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.buf: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._skip += 1
        if tag in ("p", "div", "br", "tr", "li", "h1", "h2", "h3", "td"):
            self.buf.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.buf.append(data)


def _read_exact(path: Path) -> str:
    with path.open(encoding="utf-8", errors="replace", newline="") as fh:
        return fh.read()


def _write_exact(path: Path, texto: str) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(texto)


def extract_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _extract_pdf(path)
    if suffix in (".docx", ".pptx", ".xlsx"):
        return _extract_ooxml(path)
    if suffix in (".html", ".htm"):
        p = _HTMLText()
        p.feed(path.read_text(encoding="utf-8", errors="replace"))
        return "".join(p.buf)
    return _read_exact(path)

# ---------------------------------------------------------------- validadores

def cpf_valido(d: str) -> bool:
    d = re.sub(r"\D", "", d)
    if len(d) != 11 or len(set(d)) == 1:
        return False
    for i in (9, 10):
        s = sum(int(d[n]) * ((i + 1) - n) for n in range(i))
        if int(d[i]) != (s * 10) % 11 % 10:
            return False
    return True


def cnpj_valido(d: str) -> bool:
    d = re.sub(r"\D", "", d)
    if len(d) != 14 or len(set(d)) == 1:
        return False
    for i, pesos in ((12, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]),
                     (13, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])):
        s = sum(int(d[n]) * pesos[n] for n in range(i))
        r = s % 11
        if int(d[i]) != (0 if r < 2 else 11 - r):
            return False
    return True

# ---------------------------------------------------------------- regras PII

REGRAS: list[tuple[str, re.Pattern, object | None]] = [
    ("CPF",     re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b"), cpf_valido),
    ("CNPJ",    re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b"), cnpj_valido),
    ("EMAIL",   re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]{2,}\b"), None),
    ("CNS",     re.compile(r"\b\d{3}\s?\d{4}\s?\d{4}\s?\d{4}\b"), None),
    ("TEL",     re.compile(r"(?:\+55[\s-]?)?(?:\(\d{2}\)\s*9?\d{4}[-\s]?\d{4}"
                           r"|\b\d{2}9?\d{4}-\d{4}\b"
                           r"|\b9?\d{4}-\d{4}\b)"), None),
    ("CEP",     re.compile(r"\b\d{5}-\d{3}\b"), None),
    ("PROC",    re.compile(r"\b\d{5}\.\d{6}/\d{4}-\d{2}\b"), None),
    ("SIAPE",   re.compile(r"(?i)\b(?:matr[íi]cula|siape|mat\.)\s*[:\s]*\d{5,9}\b"), None),
    ("RG",      re.compile(r"(?i)\b(?:RG|identidade)\s*(?:n[ºo°.]*)?\s*[:\s]*[\d.\-]{5,14}\b"), None),
]

# Nomes: capturados por gatilho de contexto (evita falso positivo em texto tecnico)
# O gatilho e case-insensitive, o NOME nao: sem isso "(?i)" fazia "assinatura por"
# casar como se "por" fosse sobrenome. Cue e nome em escopos separados.
_CUE = (r"\b(?:Sr\.?|Sra\.?|Srta\.?|Dr\.?|Dra\.?|servidor(?:a)?|paciente|requerente|"
        r"interessad[oa]|respons[áa]vel|nome(?: completo)?|em favor d[eo]|assinado por|"
        r"CPF de|autor(?:a)?)\b")
_NOME_PESSOA = (r"((?:[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]{1,})(?:\s+(?:(?:d[aeo]s?)\s+)?"
                r"(?:[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]{1,})){1,4})")
CTA_NOME = re.compile(rf"(?i:{_CUE})\s*[:\-]?\s*{_NOME_PESSOA}")


def carregar_nomes(extra: Path | None) -> list[str]:
    """Lista opcional de nomes conhecidos, um por linha."""
    if not extra or not extra.exists():
        return []
    return [l.strip() for l in extra.read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith("#")]


def anonimizar(texto: str, nomes: list[str], manter_processo: bool = False,
               cpf_permissivo: bool = False,
               mascarar_nomes: bool = False) -> tuple[str, dict[str, str], dict[str, int]]:
    mapa: dict[str, str] = {}
    contagem: dict[str, int] = {}
    invertido: dict[str, str] = {}

    def novo(tipo: str, bruto: str) -> str:
        chave = (tipo, bruto.strip())
        if chave in invertido:
            return invertido[chave]
        n = contagem.get(tipo, 0) + 1
        contagem[tipo] = n
        tag = f"[{tipo}_{n}]"
        mapa[tag] = bruto.strip()
        invertido[chave] = tag
        return tag

    for tipo, rx, validador in REGRAS:
        if tipo == "PROC" and manter_processo:
            continue
        if tipo == "CPF" and cpf_permissivo:
            validador = None  # CPF digitado errado tambem identifica: mascara de todo jeito

        def _sub(m: re.Match, tipo=tipo, validador=validador) -> str:
            bruto = m.group(0)
            if validador and not validador(bruto):
                return bruto
            return novo(tipo, bruto)
        texto = rx.sub(_sub, texto)

    # Nome NAO e dado sensivel (art. 5, II) e so e mascarado quando pedido explicitamente:
    # CPF/matricula/CNS/e-mail ja tiram a identificacao, e [NOME_1] destruiria o rascunho.
    if mascarar_nomes:
        for nome in sorted(nomes, key=len, reverse=True):
            texto = re.sub(rf"\b{re.escape(nome)}\b",
                           lambda m: novo("NOME", m.group(0)), texto)
        texto = CTA_NOME.sub(
            lambda m: m.group(0).replace(m.group(1), novo("NOME", m.group(1))), texto)
    return texto, mapa, contagem


def restaurar(texto: str, mapa: dict[str, str]) -> str:
    for tag, bruto in sorted(mapa.items(), key=lambda kv: -len(kv[0])):
        texto = texto.replace(tag, bruto)
    return texto

# ---------------------------------------------------------------- mapa

def dir_mapas() -> Path:
    """Precedencia: SEI_PII_DIR > config.json > %LOCALAPPDATA%/sei-pii/maps.

    config.json ({"dir": "..."}) fica em %LOCALAPPDATA%/sei-pii/config.json e serve para
    apontar o mapa para a pasta sincronizada corporativa sem depender de variavel de ambiente.
    """
    base = os.environ.get("SEI_PII_DIR")
    if base:
        return Path(base)
    lad = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
    cfg = Path(lad) / "sei-pii" / "config.json"
    if cfg.exists():
        try:
            destino = json.loads(cfg.read_text(encoding="utf-8")).get("dir")
            if destino:
                return Path(destino)
        except (json.JSONDecodeError, OSError):
            pass
    return Path(lad) / "sei-pii" / "maps"


def gravar_mapa(mapa: dict[str, str], origem: Path) -> Path:
    d = dir_mapas()
    d.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha1(str(origem.resolve()).encode()).hexdigest()[:10]
    destino = d / f"{origem.stem[:40]}-{h}.json"
    destino.write_text(json.dumps({"origem": str(origem), "mapa": mapa},
                                  ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        os.chmod(destino, 0o600)
    except OSError:
        pass
    return destino

# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description="Anonimiza PII de documentos antes do envio ao LLM.")
    ap.add_argument("arquivo", nargs="?", default="-", help="documento de entrada (ou '-' para stdin)")
    ap.add_argument("-o", "--saida", help="arquivo de saida (default: <nome>.anon.txt)")
    ap.add_argument("--stdout", action="store_true", help="imprime o texto ANONIMIZADO (nunca o bruto)")
    ap.add_argument("--check", action="store_true", help="nao grava nada; exit 3 se houver PII")
    ap.add_argument("--nomes", type=Path, help="lista extra de nomes conhecidos, um por linha")
    ap.add_argument("--relatorio-json", action="store_true", help="relatorio em JSON")
    ap.add_argument("--restaurar", type=Path, metavar="MAPA", help="reverte usando um mapa salvo")
    ap.add_argument("--mascarar-nomes", action="store_true",
                    help="mascara nomes de pessoas (usar em saude/sigiloso; padrao: manter)")
    ap.add_argument("--cpf-permissivo", action="store_true",
                    help="mascara CPF mesmo com digito verificador invalido (documento digitalizado/erro de digitacao)")
    ap.add_argument("--manter-processo", action="store_true",
                    help="nao mascara o numero do processo SEI (nao e dado pessoal)")
    args = ap.parse_args()

    # modo restauracao
    if args.restaurar:
        dados = json.loads(args.restaurar.read_text(encoding="utf-8"))
        entrada = (sys.stdin.read() if args.arquivo == "-"
                   else _read_exact(Path(args.arquivo)))
        saida = restaurar(entrada, dados["mapa"])
        if args.saida:
            _write_exact(Path(args.saida), saida)
            print(f"restaurado -> {args.saida}")
        else:
            sys.stdout.write(saida)
        return 0

    if args.arquivo == "-":
        bruto, origem = sys.stdin.read(), Path("stdin.txt")
    else:
        origem = Path(args.arquivo)
        if not origem.exists():
            print(f"ERRO: {origem} nao existe", file=sys.stderr)
            return 2
        bruto = extract_text(origem)

    anon, mapa, contagem = anonimizar(bruto, carregar_nomes(args.nomes),
                                      manter_processo=args.manter_processo,
                                      mascarar_nomes=args.mascarar_nomes,
                                      cpf_permissivo=args.cpf_permissivo)
    total = sum(contagem.values())

    if args.check:
        res = {"origem": str(origem), "pii": contagem, "total": total,
               "classificacao": "RESTRITO" if total else "SEM_PII"}
        print(json.dumps(res, ensure_ascii=False) if args.relatorio_json
              else f"{origem.name}: {total} ocorrencia(s) {contagem or '{}'} -> "
                   f"{'RESTRITO' if total else 'SEM_PII'}")
        return 3 if total else 0

    if args.stdout:
        sys.stdout.write(anon)
        if not anon.endswith("\n"):
            sys.stdout.write("\n")

    destino_mapa = gravar_mapa(mapa, origem) if mapa else None
    if args.saida or not args.stdout:
        saida = Path(args.saida) if args.saida else origem.with_suffix(".anon.txt")
        _write_exact(saida, anon)

    rel = {"origem": str(origem), "pii": contagem, "total": total,
           "saida": str(args.saida) if args.saida else (None if args.stdout else str(origem.with_suffix(".anon.txt"))),
           "mapa": str(destino_mapa) if destino_mapa else None}
    if args.relatorio_json:
        print(json.dumps(rel, ensure_ascii=False, indent=1))
    else:
        print(f"{origem.name}: {len(bruto.split())} palavras, {total} PII {contagem or '{}'}")
        if rel["saida"]:
            print(f"anonimizado -> {rel['saida']}")
        if rel["mapa"]:
            sinc = re.search(r"(?i)onedrive|meu drive|my drive|google drive", rel["mapa"])
            print(f"mapa ({'SINCRONIZADO' if sinc else 'local, nao sincronizar'}) -> {rel['mapa']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
