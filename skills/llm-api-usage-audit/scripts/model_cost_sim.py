"""Cost of every catalog model applied to a real usage profile.

Uso:
  python model_cost_sim.py --db <history.sqlite> [--model <id>] \
      [--base-url https://api.exemplo.com/v1] \
      [--token-env LLM_API_TOKEN | --token-file <caminho>]

Le o perfil agregado (input / cache_read / cache_write / output / calls) de um
banco SQLite de historico, busca o catalogo AO VIVO do provedor (que traz
`pricing` por modelo, incluindo `input_cache_read`) e ranqueia os modelos pelo
custo do perfil inteiro. So precos -- nao mede qualidade; ver SKILL.md.

A consulta padrao espera uma tabela `sessions` com as colunas
`model, input_tokens, cache_read_tokens, cache_write_tokens, output_tokens,
api_call_count`. Para outro esquema, passe a consulta em `--sql` (as colunas
devem sair nessa ordem).
"""
import argparse
import json
import os
import sqlite3
import sys
import urllib.request

DEFAULT_SQL = (
    "select model,sum(input_tokens),sum(cache_read_tokens),"
    "sum(cache_write_tokens),sum(output_tokens),sum(api_call_count),count(*) "
    "from sessions group by model order by sum(api_call_count) desc"
)


# ---------------------------------------------------------------- perfil real
def load_profile(db, sql=DEFAULT_SQL, model=None):
    """Agrega in/cache_read/cache_write/out/calls. Se model=None, usa o modelo
    com mais chamadas (o perfil dominante)."""
    con = sqlite3.connect("file:" + db.replace("\\", "/") + "?mode=ro", uri=True)
    rows = con.execute(sql).fetchall()
    con.close()
    if not rows:
        raise SystemExit("nenhuma linha na tabela de sessoes -- confira --db e --sql")
    row = next((r for r in rows if model and r[0] == model), None) if model else rows[0]
    if row is None:
        raise SystemExit("modelo %r nao aparece no perfil; disponiveis: %s"
                         % (model, ", ".join(str(r[0]) for r in rows[:10])))
    return row, rows


# ------------------------------------------------------------ catalogo (precos)
def fetch_catalog(base, token):
    req = urllib.request.Request(base.rstrip("/") + "/models",
                                 headers={"Authorization": "Bearer " + token})
    return json.load(urllib.request.urlopen(req, timeout=60))["data"]


def find_token(obj):
    """Acha o access_token onde ele estiver aninhado (auth.json de um agente,
    resposta de OAuth, config)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("access_token", "token", "api_key") and isinstance(v, str) and len(v) > 20:
                return v
            found = find_token(v)
            if found:
                return found
    elif isinstance(obj, list):
        for v in obj:
            found = find_token(v)
            if found:
                return found
    return None


def token_from_file(path):
    texto = open(path, encoding="utf-8").read()
    try:
        return find_token(json.loads(texto))
    except json.JSONDecodeError:
        return texto.strip() or None


def rates(model, per_call):
    """US$ por token efetivos para o tamanho de prompt do perfil, aplicando os
    tiers de `overrides` (min_prompt_tokens). Tier que omite `input_cache_read`
    cobra cache a tarifa de prompt do tier: nunca subestima o custo."""
    p = model["pricing"]
    pin, pout = float(p["prompt"]), float(p["completion"])
    pcr = float(p.get("input_cache_read") or pin)
    pcw = float(p.get("input_cache_write") or 0)
    for o in (p.get("overrides") or []):
        if per_call >= o.get("min_prompt_tokens", 0):
            pin, pout = float(o["prompt"]), float(o["completion"])
            pcr = float(o.get("input_cache_read") or pin)
            pcw = float(o.get("input_cache_write") or pcw)
    return pin, pcr, pout, pcw


def usable(model):
    """Modelos servidos de verdade. Variantes de espelho de trafego (`:tee`) e
    assincronas (`:batch`) sao cobradas a parte e nao substituem o interativo;
    quando o catalogo so lista `endpoints` nas variantes, filtrar por
    'endpoints contem chat/completions' descarta TODOS os utilizaveis."""
    mid = model["id"]
    if ":tee" in mid or ":batch" in mid:
        return False
    eps = model.get("endpoints")
    if eps and not any(e.endswith(("chat/completions", "messages", "responses")) for e in eps):
        return False
    return "tools" in (model.get("supported_parameters") or [])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default=os.environ.get("AGENT_HISTORY_DB"),
                    help="SQLite com o historico de uso (ou $AGENT_HISTORY_DB)")
    ap.add_argument("--model", default=None, help="modelo atual (padrao: o de mais chamadas)")
    ap.add_argument("--base-url", default=os.environ.get("LLM_BASE_URL", "https://inference-api.nousresearch.com/v1"),
                    help="raiz OpenAI-compativel que exponha /models com pricing")
    ap.add_argument("--token-env", default="LLM_API_TOKEN")
    ap.add_argument("--token-file", default=None,
                    help="arquivo com o token (JSON aninhado ou texto puro)")
    ap.add_argument("--sql", default=DEFAULT_SQL)
    a = ap.parse_args()
    if not a.db:
        raise SystemExit("defina --db <history.sqlite> ou AGENT_HISTORY_DB")
    token = os.environ.get(a.token_env) or (token_from_file(a.token_file) if a.token_file else None)
    if not token:
        raise SystemExit("sem token: exporte %s ou passe --token-file" % a.token_env)

    (mid, IN, CACHE_R, CACHE_W, OUT, CALLS, sess), all_models = load_profile(a.db, a.sql, a.model)
    IN, CACHE_R, CACHE_W, OUT, CALLS = (int(x or 0) for x in (IN, CACHE_R, CACHE_W, OUT, CALLS))
    per_call = (IN + CACHE_R) / max(CALLS, 1)
    print("perfil dominante: %s  (%s sessoes)\n"
          "in %.1fM | cache_read %.1fM (%.1f%% do prompt) | out %.1fM | %s calls | %.0fk tok/call\n"
          % (mid, sess, IN / 1e6, CACHE_R / 1e6, CACHE_R / max(IN + CACHE_R, 1) * 100,
             OUT / 1e6, CALLS, per_call / 1000))
    print("perfil por modelo:")
    for m in all_models[:6]:
        print("  %-46s calls %6s  in %6.1fM  cr %7.1fM  out %5.1fM"
              % (str(m[0]), m[5] or 0, (m[1] or 0) / 1e6, (m[2] or 0) / 1e6, (m[4] or 0) / 1e6))

    rows = []
    for m in fetch_catalog(a.base_url, token):
        if not usable(m):
            continue
        pin, pcr, pout, pcw = rates(m, per_call)
        cost = IN * pin + CACHE_R * pcr + CACHE_W * pcw + OUT * pout
        rows.append((cost, m["id"], pin * 1e6, pcr * 1e6, pout * 1e6, m["context_length"]))
    if not rows:
        raise SystemExit("catalogo sem modelo utilizavel (tools + chat/completions)")
    rows.sort()

    cur = next((r for r in rows if r[1] == mid), None)
    if cur is None:
        raise SystemExit("modelo atual %r nao esta entre os %d utilizaveis do catalogo"
                         % (mid, len(rows)))
    ci = rows.index(cur)
    print("\ncandidatos utilizaveis (chat/completions + tools, sem :tee/:batch): %d" % len(rows))
    print("%3s %-46s %7s %7s %8s %9s %10s %8s"
          % ("#", "modelo", "$/M in", "$cr/M", "$/M out", "ctx", "custo USD", "x atual"))
    for n, (c, i2, i, cr, o, ctx) in enumerate(rows[:15], 1):
        print("%3d %-46s %7.3f %7.4f %8.2f %9s %10.2f %7.2fx"
              % (n, i2, i, cr, o, ctx, c, c / cur[0]))
    print("\natual %s: in $%.3f/M cr $%.4f/M out $%.2f/M -> $%.2f | posicao %d/%d"
          % (cur[1], cur[2], cur[3], cur[4], cur[0], ci + 1, len(rows)))
    print("melhor %s: $%.2f (%.0f%% do atual)" % (rows[0][1], rows[0][0], rows[0][0] / cur[0] * 100))
    print("\nconfira a ordem de grandeza contra o custo estimado ja gravado no historico "
          "antes de concluir.")


if __name__ == "__main__":
    main()
