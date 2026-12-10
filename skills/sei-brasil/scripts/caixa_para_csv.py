# -*- coding: utf-8 -*-
"""Monta o CSV da caixa do SEI a partir das páginas da visão detalhada.

Uso:
    python caixa_para_csv.py paginas.jsonl "C:/Users/<user>/Downloads/SEI_<unidade>_processos.csv"

Formato do JSONL (uma linha por página, na ordem em que foi extraída):
    {"pagina": 1, "rows": [[...cells...], ...]}

Gera CSV ';' + utf-8-sig (abre direto no Excel pt-BR) e imprime as checagens
antes de entregar: linhas == total do caption do SEI, números únicos, nenhuma
linha sem processo ou sem tipo.
"""
import csv
import json
import os
import sys

# Índices de cells da tblProcessosDetalhado (SEI 4.0.12)
CAMPOS = [
    ("processo", 2),
    ("tipo", 5),
    ("especificacao", 6),
    ("atribuicao", 3),
    ("interessados", 7),
    ("marcadores", 12),
    ("observacao", 8),
    ("anotacao", 4),
]


def carregar(caminho_jsonl):
    recs = []
    for linha in open(caminho_jsonl, encoding="utf-8"):
        linha = linha.strip()
        if not linha:
            continue
        for cells in json.loads(linha).get("rows", []):
            rec = {nome: (cells[i].strip() if i < len(cells) else "") for nome, i in CAMPOS}
            recs.append(rec)
    return recs


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    origem, destino = sys.argv[1], sys.argv[2]
    recs = carregar(origem)

    nums = [r["processo"] for r in recs]
    repetidos = sorted({n for n in nums if nums.count(n) > 1})
    print("linhas extraidas:", len(recs))
    print("processos unicos:", len(set(nums)))
    print("repetidos:", repetidos)
    print("sem processo:", sum(1 for r in recs if not r["processo"]))
    print("sem tipo:", sum(1 for r in recs if not r["tipo"]))
    print("com atribuicao:", sum(1 for r in recs if r["atribuicao"]))
    if repetidos or any(not r["processo"] for r in recs):
        print("ATENCAO: conferir paginacao/total do caption antes de entregar")

    recs.sort(key=lambda r: r["processo"], reverse=True)
    os.makedirs(os.path.dirname(os.path.abspath(destino)), exist_ok=True)
    with open(destino, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[n for n, _ in CAMPOS], delimiter=";")
        w.writeheader()
        w.writerows(recs)
    print("gravado:", os.path.abspath(destino), "| bytes:", os.path.getsize(destino), "| linhas:", len(recs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
