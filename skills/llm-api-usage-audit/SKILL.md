---
name: llm-api-usage-audit
description: "Use when asked about LLM API spend, billing, or token usage across providers."
version: 1.0.0
license: MIT
platforms: [linux, macos, windows]
tags: [costs, tokens, billing, providers, deepseek, openai, anthropic, openrouter]
---

# LLM API Usage & Cost Audit

## When to Use

- "Você está consumindo muitos tokens hoje" / "quanto gastei?"
- The user pastes a provider billing or usage dashboard screenshot.
- A top-up or spend-ceiling decision is on the table (saldo, crédito, orçamento).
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

Reference for the DeepSeek console export columns: `references/deepseek-usage-export.md`.
