# -*- coding: utf-8 -*-
"""Monta o CSV da caixa do SEI a partir das páginas da visão detalhada.

Uso:
    python caixa_para_csv.py paginas.jsonl "C:/Users/<user>/Downloads/SEI_<unidade>_processos.csv"

Formato do JSONL (uma linha por página, na ordem em que foi extraída — gerado por
`sei_caixa.py --jsonl`):
    {"pagina": 1, "cab": ["...", ...], "rows": [[...cells...], ...]}

As colunas saem do **texto do cabeçalho** de cada página. Se o JSONL vier sem `cab`
(formato antigo), cai no mapa posicional do SEI 4.0.12, que só vale para a instalação de
11 colunas e **lê a coluna errada** quando a tela tem 14 — nesse caso o script avisa.

Gera CSV ';' + utf-8-sig (abre direto no Excel pt-BR) e imprime as checagens antes de
entregar.
"""
import csv
import json
import os
import sys

ALIASES = {
    "processo": ["processo"],
    "tipo": ["tipo"],
    "especificacao": ["especificação", "especificacao"],
    "atribuicao": ["atribuição", "atribuicao"],
    "interessados": ["interessados"],
    "marcadores": ["marcadores", "marcador"],
    "observacao": ["observação", "observacao", "observações"],
    "anotacao": ["anotação", "anotacao"],
}
# fallback posicional (SEI 4.0.12 com 11 colunas) — usado só se o JSONL não trouxer `cab`
POSICIONAL = {"processo": 2, "tipo": 5, "especificacao": 6, "atribuicao": 3,
              "interessados": 7, "marcadores": 12, "observacao": 8, "anotacao": 4}
CAMPOS = list(ALIASES)


def mapa_do_cabecalho(cab):
    norm = [c.strip().lower() for c in cab]
    mapa = {}
    for campo, nomes in ALIASES.items():
        for nome in nomes:
            if nome in norm:
                mapa[campo] = norm.index(nome)
                break
    return mapa


def carregar(caminho_jsonl):
    recs, avisos = [], []
    for linha in open(caminho_jsonl, encoding="utf-8"):
        linha = linha.strip()
        if not linha:
            continue
        pg = json.loads(linha)
        cab = pg.get("cab") or []
        if cab:
            mapa = mapa_do_cabecalho(cab)
            faltando = [c for c in CAMPOS if c not in mapa]
            if faltando:
                avisos.append(f"página {pg.get('pagina')}: colunas ausentes no cabeçalho: {faltando}")
        else:
            mapa = POSICIONAL
            avisos.append(f"página {pg.get('pagina')}: JSONL sem cabeçalho, usando mapa posicional "
                          f"do SEI 4.0.12 (confira se a tabela tem 11 colunas)")
        for cells in pg.get("rows", []):
            rec = {c: (cells[mapa[c]].strip() if c in mapa and mapa[c] < len(cells) else "") for c in CAMPOS}
            if not rec["tipo"] and len(cells) > 5:
                rec["tipo"] = cells[5].strip()
            recs.append(rec)
    return recs, avisos


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    origem, destino = sys.argv[1], sys.argv[2]
    recs, avisos = carregar(origem)
    for a in sorted(set(avisos)):
        print("aviso:", a)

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
    os.makedirs(os.path.dirname(os.path.abspath(destino)) or ".", exist_ok=True)
    with open(destino, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, delimiter=";")
        w.writeheader()
        w.writerows(recs)
    print("gravado:", os.path.abspath(destino), "| bytes:", os.path.getsize(destino), "| linhas:", len(recs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
