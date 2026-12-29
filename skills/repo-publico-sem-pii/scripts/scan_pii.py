"""Varredura de PII/dados de instalação num repositório antes de publicar.

Uso:
    python scan_pii.py <dir>            # contagem por categoria
    python scan_pii.py <dir> --lista    # arquivo:linha:trecho de cada acerto
    python scan_pii.py <dir> --ext .md,.py

Só stdlib. Ignora .git, __pycache__, venv, node_modules, binários.
Exit 0 = nada achado; exit 3 = achou algo (para uso em gate de script).
"""
import os
import re
import sys

IGNORAR_DIR = {".git", "__pycache__", ".venv", "venv", "node_modules", "dist", "build"}
EXT_PADRAO = ("md", "py", "json", "yaml", "yml", "toml", "sh", "ps1", "txt", "cfg", "ini")

REGRAS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "cpf_cnpj": re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|\b\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}\b"),
    # matrícula/SIAPE: com e sem mascaramento
    "matricula": re.compile(r"(?i)(?:matr[ií]cula|siape)[^\n]{0,20}?(\d{2,3}\*{3,4}\d{0,2}|\d{5,9})"),
    "telefone": re.compile(r"\(?\d{2}\)?\s?\d{4,5}-\d{4}"),
    "cep": re.compile(r"\b\d{5}-\d{3}\b"),
    "path_usuario": re.compile(r"[A-Za-z]:[\\/]Users[\\/][^\\/\s\"'<>]+|/home/[\w.-]+|/Users/[\w.-]+"),
    "login_colega": re.compile(r"\b[a-z]{3,12}\.[a-z]{3,15}\b"),
    "select_unidade": re.compile(r"selOrgao\s*=\s*\d+|selOrgaoPesquisa\[\]\s*=\s*\d+"),
    "processo_sei": re.compile(r"\b\d{5}\.\d{6}/\d{4}-\d{2}\b"),
    "nome_proprio": re.compile(
        r"\b(?:[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]{2,})\s+(?:d[aeo]s?\s+)?"
        r"(?:[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]{2,})\b"
    ),
}


def iter_arquivos(raiz, exts):
    for base, dirs, arqs in os.walk(raiz):
        dirs[:] = [d for d in dirs if d not in IGNORAR_DIR]
        for a in arqs:
            if exts and not a.lower().endswith(tuple("." + e.lstrip(".") for e in exts)):
                continue
            p = os.path.join(base, a)
            try:
                if os.path.getsize(p) > 2_000_000:
                    continue
            except OSError:
                continue
            yield p


def varrer(raiz, exts):
    """Uma linha conta no máximo uma vez (primeira regra que casa)."""
    total = {k: 0 for k in REGRAS}
    acertos = []
    for p in iter_arquivos(raiz, exts):
        rel = os.path.relpath(p, raiz)
        try:
            with open(p, encoding="utf-8", errors="replace") as fh:
                for n, linha in enumerate(fh, 1):
                    for nome, rx in REGRAS.items():
                        if rx.search(linha):
                            total[nome] += 1
                            acertos.append((nome, rel, n, linha.strip()[:160]))
                            break
        except OSError as e:
            print(f"! {rel}: {e}", file=sys.stderr)
    return total, acertos


def main(argv):
    if len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    raiz = argv[1]
    exts = EXT_PADRAO
    lista = "--lista" in argv
    if "--ext" in argv:
        exts = tuple(x.strip().lstrip(".") for x in argv[argv.index("--ext") + 1].split(","))

    total, acertos = varrer(raiz, exts)
    if lista:
        for nome, rel, n, trecho in acertos:
            print(f"{rel}:{n}: [{nome}] {trecho}")
        print("-" * 40)
    for nome in sorted(total, key=lambda k: -total[k]):
        print(f"{nome}: {total[nome]}")
    print(f"total de linhas sinalizadas: {len(acertos)}")
    return 3 if acertos else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
