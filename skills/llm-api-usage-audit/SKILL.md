---
name: llm-api-usage-audit
description: "Use when asked about LLM API spend, billing, or token usage across providers."
version: 1.1.0
license: MIT
platforms: [linux, macos, windows]
tags: [costs, tokens, billing, providers, deepseek, openai, anthropic, openrouter]
---

# LLM API Usage & Cost Audit

## When to Use

- "Você está consumindo muitos tokens hoje" / "quanto gastei?"
- The user pastes a provider billing or usage dashboard screenshot.
- A top-up or spend-ceiling decision is on the table (saldo, crédito, orçamento).
- "Qual modelo é financeiramente mais vantajoso para o meu perfil de uso?" —
  price the real usage table against the live catalog (see the section below);
  never answer this from remembered list prices.
- The agent itself is suspected of burning credit — this is where that gets measured.

## Core stance

When the user says "você está consumindo muitos tokens", shows a provider
billing screenshot, or asks whether to top up: answer with the cost drivers,
not the raw token count. A dashboard total is the least informative number on
it — a week's worth of input tokens can be cheaper than one day of output.

## Procedure

1. **Never reason from the screenshot alone.** The overview gives total
   tokens / requests / cost and nothing about modality. Say that limit and get
   the export before recommending a top-up.
2. **Pull the export from the provider console** with the user's own browser
   session (see `blocked-page-recovery`, rung 5-6 — provider consoles sit
   behind CloudFront/WAF and reject a fresh Chromium). Launch Firefox, click
   Export, then confirm the file landed in `~/Downloads`; the page will not
   change (see the download pitfall in that skill).
3. **Unzip and aggregate in code** — never eyeball hourly rows. The export is
   usually one file per metric (amount + cost), hourly, UTF-8 **with BOM**:
   open with `encoding='utf-8-sig'` or the first column name gains `\ufeff`.
4. **Split tokens by modality and compute each modality's share of cost** with
   the `price` column from the file itself, not remembered list prices.
5. **Cross-check the recount against the dashboard.** A small mismatch is
   normal (hourly buckets, up-to-5-minute delay); report the delta and label
   it unexplained instead of forcing the numbers to agree.
6. **Attribute by API key** when more than one exists (e.g. one key per
   machine). This is what tells the user *where* the spend comes from.
7. **Answer in the standard 4-part shape**: driver + numbers table + the
   unverified delta + one decision (top-up amount or a spend ceiling), with
   the days-of-runway computed from today's actual cost.

## "Qual modelo é financeiramente mais vantajoso para o meu perfil?"

This is a cost question, not a benchmark question — answer it from the user's
own usage table priced against the provider's **live** catalog, never from
remembered list prices.

1. **Profile first** (read-only query on the agent's history DB, `sessions`
   table): group by `model` and sum `input_tokens`, `cache_read_tokens`,
   `cache_write_tokens`, `output_tokens`, `api_call_count`. The `model` with
   the most calls is the profile to price.
2. **Price the catalog with cache rates**: `GET /v1/models` on the provider
   base URL exposes `pricing` per model including `input_cache_read` — the
   portal's HTML table does not. Auth: the access token is usually nested in
   the agent's `auth.json`/credentials file (see `find_token` in the script).
3. **Cost the whole profile**: `in*pin + cache_read*pcr + cache_write*pcw +
   out*pout`. With a cache-heavy profile the `cache_read` rate decides the
   ranking, not the output price — a cheap-output model can lose.
4. **Rank and report position**: state the current model's rank out of the
   usable candidates and its ratio vs the winner, so the user sees whether
   switching is worth anything at all. A model already in the top ~10 of
   hundreds makes a swap a marginal saving against a real quality risk.
5. **Recommend a cheaper sibling of the model already in use** (same family =
   low behavior risk) over the absolute cheapest. Then say in one line that the
   simulation prices tokens and does **not** measure quality, and that a promo
   price can vanish.
6. **Cross-check** the simulated total against the cost already recorded for
   the dominant model (`estimated_cost_usd`-style column) — same order of
   magnitude means the sim is sane.

`scripts/model_cost_sim.py` runs steps 1-4 end to end:

```bash
python scripts/model_cost_sim.py --db /caminho/history.db \
  --base-url https://<provedor>/v1 --token-env LLM_API_TOKEN [--model <id>]
```

The default query expects a `sessions` table with those columns; another schema
goes in `--sql` (columns in the same order).

## The rule that makes the report useful

Cache-read tokens dominate volume and cost almost nothing; **cost is driven by
cache-miss input + output**. Measured on deepseek-flash: 85% of tokens were
cache hits but 7% of the cost, while 12% miss + 3% output were 93%.

Consequences to state plainly:

- "Sessão longa" is a weak explanation — a long stable session is mostly cache
  hits. The real levers are **fresh context per call** (files read, tool output
  pasted in) and **generated output** (long answers, verbose detail).
- Per-call averages (`tokens / requests`) are the useful unit: they tell
  whether the cost is many cheap calls or few expensive ones.
- Don't recommend `/new` as the fix without checking the split first; it
  addresses cache hits, which are the cheap part.

## Pitfalls

- **Prices per token in the export are strings in dollars per token**
  (`0.00000015` = US$ 0.15/M). Multiply raw token counts by them; do not
  rescale twice.
- **`request_count` is a row type in the amount CSV**, mixed in with the token
  types. Exclude it from any token sum (it is why a naive `sum(amount)` gives a
  total inflated by exactly the request count).
- **Balance runway** = balance / today's cost, and it is linear extrapolation:
  say so. Same for "US$ 20 lasts N days".
- Report cache-hit tokens with their price so the user doesn't read the big
  number as waste.
- **Traffic-mirror and async variants carry their own price** (`:tee` mirrored,
  `:batch`). Filter them out by id; when the catalog only lists `endpoints` on
  those variants, filtering on "endpoints contains /chat/completions" silently
  drops every interactive model and leaves the 2-4x-priced ones — and never
  `next()` a bare substring match on a model name (a `-flash` query also
  matches `-flash:tee`).
- **`sessions.started_at`/`ended_at` are epoch floats**, not ISO dates. Group
  months with `strftime('%Y-%m', started_at, 'unixepoch')`; a
  `substr(started_at,1,7)` returns timestamp fragments that look plausible.
- **Tiered `overrides` in `pricing` carry `min_prompt_tokens`**: apply the tier
  the profile's real per-call prompt falls into, or the rate is off by several x.
- **Cache pricing is per model and per family.** A model swap discards the warm
  cache prefix, so the first calls after switching cost full input.
- **`estimated_cost_usd` rows are only as good as their `cost_source`**
  (`provider_models_api` = live catalog, `official_docs_snapshot` = remembered
  list price). When comparing across models, say which source each side uses.

Reference for the DeepSeek console export columns: `references/deepseek-usage-export.md`.
