#!/usr/bin/env python3
"""Exporta o transcript de uma sessão do Hermes (state.db) para Markdown.

Uso:
    python export_transcript.py                      # sessão mais recente com mensagens
    python export_transcript.py <session_id>
    python export_transcript.py <session_id> -o ~/Desktop/conversa.md --all

Por padrão exporta só user/assistant (texto), ignora o banner de compactação
('[CONTEXT COMPACTION'), deduplica mensagens idênticas (o store repete entradas
após compressão) e informa o total.
"""
import argparse
import datetime
import os
import sqlite3
import sys


def hermes_home() -> str:
    return os.environ.get("HERMES_HOME") or os.path.join(os.path.expanduser("~"), ".hermes")


def db_path() -> str:
    for cand in (
        os.path.join(hermes_home(), "state.db"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "hermes", "state.db"),
    ):
        if cand and os.path.isfile(cand):
            return cand
    sys.exit("state.db não encontrado (defina HERMES_HOME)")


def latest_session(conn: sqlite3.Connection) -> str:
    row = conn.execute(
        "select session_id, max(timestamp) t from messages group by session_id order by t desc limit 1"
    ).fetchone()
    if not row:
        sys.exit("nenhuma mensagem encontrada em state.db")
    return row[0]


def data(ts) -> str:
    try:
        return datetime.datetime.fromtimestamp(float(ts)).strftime("%d/%m/%Y %H:%M")
    except Exception:
        return str(ts or "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("session_id", nargs="?")
    ap.add_argument("-o", "--out")
    ap.add_argument("--all", action="store_true", help="inclui system além de user/assistant")
    args = ap.parse_args()

    conn = sqlite3.connect(db_path())
    sid = args.session_id or latest_session(conn)
    roles = ("user", "assistant", "system") if args.all else ("user", "assistant")
    marks = ",".join("?" * len(roles))
    rows = conn.execute(
        f"select id, role, content, timestamp from messages where session_id=? and role in ({marks}) order by id",
        (sid, *roles),
    ).fetchall()

    vistos, blocos = set(), []
    for mid, role, content, ts in rows:
        txt = (content or "").strip()
        if not txt or txt.startswith("[CONTEXT COMPACTION"):
            continue
        chave = (role, txt)
        if chave in vistos:
            continue
        vistos.add(chave)
        blocos.append(f"## {role.upper()} — {data(ts)} (msg {mid})\n\n{txt}\n")

    out = args.out or os.path.join(os.path.expanduser("~"), "Desktop", f"transcript_{sid[:24]}.md")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as fh:
        fh.write(f"# Transcrição — sessão {sid}\n\nTotal: {len(blocos)} mensagens\n\n")
        fh.write("\n".join(blocos))
    print(f"{out}\n{len(blocos)} mensagens, {os.path.getsize(out)} bytes")


if __name__ == "__main__":
    main()
