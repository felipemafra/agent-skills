"""Acha um item no cofre pelo daemon `bw serve` sem imprimir segredo.

Uso:
    python bwfind.py <termo> [termo2 ...]      # casa em name ou nas URIs
    python bwfind.py --uri exemplo.com        # casa só nas URIs

Saída por item: id | nome | usuario | uris | senha?(sim/nao)
Nunca imprime password nem totp -- seguro para o contexto do agente.

Daemon: BW_SERVE_URL (default http://localhost:8087).
"""
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("BW_SERVE_URL", "http://localhost:8087")


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def itens():
    corpo = get("/list/object/items")
    data = corpo.get("data", corpo) if isinstance(corpo, dict) else corpo
    if isinstance(data, dict):
        data = data.get("data") or []
    return data or []


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    so_uri = argv[0] == "--uri"
    termos = [a.strip().lower() for a in (argv[1:] if so_uri else argv) if a.strip()]
    if not termos:
        print(__doc__)
        return 2

    achados = 0
    for it in itens():
        login = it.get("login") or {}
        uris = [u.get("uri") or "" for u in (login.get("uris") or [])]
        alvo = " ".join(uris) if so_uri else (it.get("name", "") + " " + " ".join(uris))
        alvo = alvo.lower()
        if not any(t in alvo for t in termos):
            continue
        achados += 1
        print(
            "%s | %s | %s | %s | senha:%s"
            % (
                it.get("id"),
                it.get("name"),
                login.get("username") or "-",
                ",".join(u for u in uris if u) or "-",
                "sim" if login.get("password") else "nao",
            )
        )
    if not achados:
        print("nenhum item casou com %r (verifique se o cofre está desbloqueado)" % (termos,))
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except urllib.error.URLError as e:
        sys.exit("daemon fora do ar em %s (%s) -- inicie com `bw serve`" % (BASE, e.reason))
