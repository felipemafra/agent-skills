#!/usr/bin/env python3
"""Perfil de uso de tokens do Hermes (state.db) para estimar custo por provedor.

Imprime VOLUMES ja projetados para um mes (nao contem precos): multiplique pela tabela
vigente do provedor. Assim o script nao envelhece quando o preco muda.

Uso:
    python scripts/token_usage_profile.py              # todos os modelos
    python scripts/token_usage_profile.py --model deepseek-flash
    python scripts/token_usage_profile.py --days 30    # forca a janela de projecao
    python scripts/token_usage_profile.py --db <caminho do state.db>
"""
import argparse, datetime as dt, os, sqlite3, sys


def find_db(explicit=None):
    if explicit:
        return explicit
    for base in (os.environ.get("HERMES_HOME"),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "hermes"),
                 os.path.expanduser("~/.hermes")):
        if base:
            p = os.path.join(base, "state.db")
            if os.path.exists(p):
                return p
    sys.exit("state.db nao encontrado; use --db")


def peak_windows(provider):
    """Janelas de pico em UTC, (inicio, fim) horas, so dias uteis. Ajustar por provedor.
    DeepSeek: 01-04 e 06-10 UTC, seg-sex."""
    return [(1, 4), (6, 10)] if provider == "deepseek" else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--model")
    ap.add_argument("--days", type=float, default=30.0)
    a = ap.parse_args()

    c = sqlite3.connect("file:%s?mode=ro" % find_db(a.db), uri=True)
    where, params = "", []
    if a.model:
        where, params = "where model=?", [a.model]

    rows = c.execute(
        "select model, billing_provider, count(distinct session_id), sum(api_call_count),"
        " sum(input_tokens), sum(cache_read_tokens), sum(output_tokens), sum(reasoning_tokens),"
        " sum(estimated_cost_usd), min(first_seen), max(last_seen)"
        " from session_model_usage %s group by model, billing_provider" % where, params).fetchall()

    for model, prov, sessions, calls, miss, hit, out, reas, usd, t0, t1 in rows:
        dias = max((t1 - t0) / 86400.0, 1.0)
        k = a.days / dias
        f = lambda v: (v or 0) * k / 1e6
        print("\n=== %s (%s)" % (model, prov or "?"))
        print("  janela %.1f dias | %d sessoes | %.0f chamadas -> projecao %.0f/mes"
              % (dias, sessions, calls or 0, (calls or 0) * k))
        print("  prompt miss  %8.1f M  | cache hit %9.1f M  (hit %.2f%%)"
              % (f(miss), f(hit), 100.0 * (hit or 0) / max((miss or 0) + (hit or 0), 1)))
        print("  saida        %8.1f M  | raciocinio %8.1f M (%.1f%% da saida)"
              % (f(out), f(reas), 100.0 * (reas or 0) / max(out or 1, 1)))
        print("  custo medido US$ %.2f -> US$ %.2f/mes" % (usd or 0, (usd or 0) * k))

        # re-injecao do CoT: cada token de raciocinio relido nas chamadas seguintes
        reinj = 0.0
        q = ("select session_id, sum(api_call_count), sum(reasoning_tokens) from"
             " session_model_usage where model=? group by session_id")
        for _, cl, r in c.execute(q, [model]):
            reinj += (r or 0) * max((cl or 0) - 1, 0) / 2.0
        print("  re-injecao CoT ~%.0f M/mes (estimativa: pular se o harness nao reenvia o CoT)"
              % (reinj * k / 1e6))

        janelas = peak_windows((prov or "").lower())
        if janelas:
            pk = tot = 0
            for (ts,) in c.execute("select timestamp from messages where role='assistant'"):
                try:
                    d = dt.datetime.fromtimestamp(float(ts), dt.UTC)
                except (TypeError, ValueError):
                    continue
                tot += 1
                if d.weekday() < 5 and any(s <= d.hour < e for s, e in janelas):
                    pk += 1
            if tot:
                print("  share em pico %.1f%% (%d de %d chamadas) -> preco de pico pesa pouco"
                      % (100.0 * pk / tot, pk, tot))

    print("\nMultiplique os volumes pela tabela de precos vigente (miss / hit / saida).")


if __name__ == "__main__":
    main()
