---
name: blocked-page-recovery
description: "Use when a fetch fails: 403/429, paywall, WAF, bot wall."
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [Research, Archives, Wayback, Paywall, WAF, Fallback]
    related_skills: [grounded-citations]
---

# Blocked-Page Recovery

When a page won't fetch — 403/429, Cloudflare "Just a moment...", a paywall,
or a bot-detection interstitial — don't give up and don't loop on the same
URL. Third-party services often hold a **copy** of the page. Work down this
ladder, cheapest first.

## The ladder

```
0. Check the URL itself — a garbled filename, not a block (see "Rung -1" below)
0. Public mirror    — the same doc on the vendor's open docs site (docs.<vendor>)
1. Wayback Machine  — archive.org "available" API  (snapshot + timestamp)
2. archive.today    — domain rotation: archive.ph → .md → .li → .is
3. Jina Reader      — only if JINA_API_KEY is set  (live server-side render)
4. API-first pivot  — look for /api/, /graphql, .json, or RSS on the same host
5. Real browser     — browser tool as the last, most expensive resort
6. User's own browser — account walls, and when EVERY mirror is WAF-gated
```

**Rung 0 first for corporate documentation.** A "customer portal" URL (support base, KB article,
solution) is usually a *subscription* wall, while the same product documentation lives openly on the
vendor's docs site — `access.redhat.com/documentation/...` → `docs.redhat.com`, `support.huawei.com`
→ the public product doc, `docs.vmware.com`, `docs.dell.com`. Search `site:docs.<vendor> <topic>
<release>` before spending a rung on archives: the public version is current, citable and not a
snapshot. Only the *support KB* article ("Solution") tends to have no public equivalent — for that,
say plainly that the body is subscriber-only and offer the theme plus the public doc that covers it,
rather than presenting an inaccessible link as a reference.

### Rung -1: the URL is wrong, not blocked

A `.pdf`/`.xlsx`/`.zip` URL that answers **HTTP 200 with a small HTML body** is almost never a
block — it is a 404/spa page served with status 200, and the usual cause is a filename that
search engines and readers silently *normalize*. Before spending a single recovery rung, look at
the bytes:

```bash
curl -sL -A "Mozilla/5.0" -o out.bin "$URL" && ls -l out.bin && head -c 8 out.bin | xxd
```

`%PDF-` / `PK\x03\x04` means it really downloaded; `<!DOCT` or `<html` means the path is wrong.
Then re-derive the path instead of re-typing it:

- Use the URL **field** of the search result, never the URL implied by the result's *title*. A
  search engine displaying `Relatório de Diagnóstico … .pdf` and a mangled slug
  `…/RelatrioDiagnstico…pdf` is showing a guess; the real file on this class of site often drops
  one letter of the word that carries the accent (`Diagnstico`), and that single character is the
  difference between 216 pages and one HTML error page.
- Best: pull the anchors out of the referring HTML page and pick the one that matches the slug
  shape — `curl -sL "$PAGE" | grep -oE 'href="[^"]*\.pdf"' | sort -u`. The href in the page's own
  markup is the authority; a hand-assembled or title-derived URL is not.
- Try the variants you can justify in one pass (with/without each accented character, `-` vs `_`,
  case) and validate magic bytes on each. Don't ask Wayback to explain a typo: a URL that was
  never crawled returns `archived_snapshots: {}`, which proves nothing about the real file.

Only when a byte-validated fetch still fails do you work down the ladder — archives and mirrors
cache the canonical URL, so a snapshot will never repair a wrong one.

Run it in one shot with the bundled script:

```bash
python3 scripts/recover_page.py "https://example.com/blocked-article" --json
```

The script tries each route in order, validates every body (see "Fake
successes" below), and prints the first genuine hit with its provenance.

## Provenance discipline (non-negotiable)

Every recovered copy carries a provenance you MUST preserve when citing:

| Route | Provenance | How to cite |
|-------|-----------|-------------|
| Wayback / archive.today | `snapshot` | Cite WITH the snapshot date: "as archived 2026-08-06". Never present a snapshot as the live page — it may be stale. |
| Jina Reader | `live` | Server-side re-render of the live page; cite normally. |
| Live fetch / browser | `live` | Cite normally. |

If the user needs *current* data (prices, availability, breaking news), a
snapshot is context, not an answer — say so explicitly and note its age.

## Manual routes

### 1. Wayback Machine (best provenance, try first)

```bash
# Discovery: returns closest snapshot URL + timestamp as JSON
curl -sL "https://archive.org/wayback/available?url={URL}"
# Then fetch archived_snapshots.closest.url
```

For enumerating many snapshots (or recovering deleted pages), the CDX index:

```bash
curl -sL "https://web.archive.org/cdx/search/cdx?url={URL}&output=json&limit=10"
```

CDX intermittently returns 503 under load — if it does, fall back to the
`available` API; don't retry-hammer it.

Works for: any publicly crawled URL. Fails for: robots-blocked sites,
never-crawled URLs, JS-only SPAs (snapshots don't render).

### 2. archive.today (paywalls, deleted content)

User-submitted archives — often has paywalled news articles Wayback lacks.
Rate-limits aggressively (429) and rotates domains, so iterate:

```bash
for d in archive.ph archive.md archive.li archive.is; do
  curl -sL --max-time 20 "https://$d/newest/{URL}" -o ~/.hermes/cache/scratch/page.html \
    -w "%{http_code}" && break
done
```

**Validate the body, not the status code** — a 429 still ships several KB of
rate-limit HTML that looks like a success to a size check alone.

### 3. Jina Reader (requires JINA_API_KEY)

`r.jina.ai` re-renders the live page in a real browser server-side and
returns markdown. Anonymous access is dead (401 → Turnstile); a key is
required:

```bash
curl -s -H "Authorization: Bearer $JINA_API_KEY" "https://r.jina.ai/{URL}"
```

Handles JS SPAs that archives can't. Skip this route entirely when the env
var is unset.

### 4. API-first pivot

WAFs protect the HTML surface far more aggressively than the data endpoints
behind it. After 2-3 blocked attempts on a site, stop fighting the HTML and
look for:

- `/api/...`, `/graphql`, or `.json` variants of the page URL
- An RSS/Atom feed (`/feed`, `/rss`, `<link rel="alternate">` in any copy
  you did recover)
- A sitemap (`/sitemap.xml`) revealing canonical URLs that may not be gated

### 4b. File endpoint returning 5xx while the page works

When the HTML page loads but the **binary** behind it (`/file`, `/download`, `/@@download/file`,
`.../document.pdf`) answers 503/502 to `curl`, `urllib` and `web_extract` alike, retrying is
pointless: the edge is up and the file backend is what's down (or the edge caches HTML only).
Fetch it from **inside the browser, in the same origin** — the browser's own network path often
succeeds where scripted clients don't, and the bytes come to code as base64 so nothing large
enters context:

```python
new_tab("https://host/some/page/on/the/same/origin")   # CORS: origin must match the file
r = js("(async()=>{const x=await fetch(%r); if(!x.ok) return 'ERR '+x.status;\
  const b=new Uint8Array(await x.arrayBuffer()); let s=''; const CH=0x8000;\
  for(let i=0;i<b.length;i+=CH) s+=String.fromCharCode.apply(null,b.subarray(i,i+CH));\
  return 'OK '+btoa(s);})()" % url)
open(dest,'wb').write(base64.b64decode(r[3:]))
```

Rules that make it work: **one fetch per call, no retry loop with sleeps** (the `js()` channel
cuts off in seconds, so a long loop dies mid-flight and looks like a network failure);
`new_tab` onto the file's own origin first, because a cross-origin `fetch` throws and the tool
reports only a generic exception; and **validate the magic bytes** (`b'%PDF-'`, `b'PK\x03\x04'`)
before trusting the file — a login/error page saved as `.pdf` is the classic fake success.
For PDFs, extract with `pypdf` (`"{sys.executable}" -m pip install -q pypdf` when the kernel lacks
it) rather than printing bytes or screenshots.

### 5. Session walls (the user's own account)

Some "blocks" are account walls, not bot walls: the site answers fine, but
only to a signed-in session, and it refuses the automation browser outright
(Google sign-in does — "Este navegador ou app pode não ser seguro" — because
the packaged Chromium isn't a trusted client). Archives and Jina don't help;
the only copy is behind the user's login.

1. **Check the profile really has the session** before launching anything.
   Firefox keeps cookies in `cookies.sqlite` in the profile dir, but the live
   DB is locked — copy it to scratch first, then query
   `select name from moz_cookies where host like '%<domain>%'` and look for the
   site's session cookie names (`SID`, `__Secure-1PSID`, `SAPISID` on Google
   properties). Chromium-family DBs are locked *and* encrypted — skip the DB
   and just look at the window.
1b. **Replay those cookies through `curl` instead of driving the window.**
   This is the cheapest way past a Cloudflare bot wall and the only one that
   returns parseable HTML instead of screenshots. Values in `cookies.sqlite`
   are plaintext when the profile has no primary password:

   ```bash
   cp "$PROFILE/cookies.sqlite" ./ff_cookies.sqlite
   ```
   ```python
   import sqlite3
   rows = sqlite3.connect('ff_cookies.sqlite').execute(
       "select host,name,value from moz_cookies where host like '%<domain>%'").fetchall()
   open('ck.txt','w').write("; ".join(f"{n}={v}" for h,n,v in rows))
   ```
   Then `curl -sL -H "User-Agent: <the SAME Firefox version the profile runs>" -H "Cookie: $(cat ck.txt)" "<url>"`.
   Measured on a Cloudflare-fronted marketplace: automation browser got
   "Sorry, you have been blocked" (403, Ray ID) and the identical URL came back
   200 with the full listing HTML through the replayed cookies. Two rules:
   **-L is mandatory** (the first hop is often a 308 that drops path segments),
   and the UA must match Firefox, not Chrome** — Firefox cookies plus a
   Chrome UA read as a bot. When it still 403s, the challenge cookie is stale:
   open the site once in the user's Firefox and re-extract. Use the live
   session only for pages the user asked you to reach; don't replay these
   cookies against other hosts.
1c. **A freshly-minted `cf_clearance` can still be refused through curl.** The
   token is bound to the client's TLS/HTTP2 fingerprint as well as UA and IP,
   so a cookie copied seconds after the page rendered in Firefox comes back as
   another "Just a moment". Measured on Cloudflare-fronted game-stat sites.
   Re-extracting is pointless — after that single refusal, go to rung 2 and
   drive the Firefox window. Rung 1b pays off mainly on non-Cloudflare login
   walls; for Cloudflare assume the window.

2. **Open the page in the user's own browser** from the shell
   (`firefox -new-tab "<url>"`) and drive the window with `computer_use`
   (capture by `pid` + `window_id`, click by element or coordinates). This is
   the only route that carries their cookies, and it outlives bot walls that
   reject fresh browsers — measured: Cloudflare's "Executando verificação de
   segurança" never clears on the automation Chromium and passes instantly in
   the user's Firefox. Launch URLs with `firefox -new-tab "<url>"` rather than
   typing into the urlbar; typed text there is delivered unverifiably.
   On Windows git-bash `firefox` is usually NOT on PATH and `start "" firefox …`
   exits 0 while launching nothing: call the absolute binary
   (`"/c/Program Files/Mozilla Firefox/firefox.exe" -new-tab "<url>" &`) and
   confirm the window appears in `list_windows` before capturing.
   **Harvest deep URLs from the status bar.** Hovering a link or tab paints its
   target in the browser's bottom status bar; read that text off a capture and
   navigate straight to it with another `firefox -new-tab` instead of clicking
   through coordinate guesses. Section paths the site never advertises in its
   nav (e.g. `/player/<tag>/cards/levels`, `/battles`) surface this way and
   turn a dozen blind clicks into one navigation.
   **Pitfall — React/SPA pages expose almost no accessibility tree:** in Firefox
   a `computer_use` capture returns the browser chrome (tabs, urlbar, menus) and
   *nothing* of the page content, so there is no element index to click and every
   action becomes a coordinate guess on a logged-in session. Two attempts, then
   stop and ask the user to click the one control you need ("open the profile
   menu") and resume from a known screen. Also note the reverse trade-off: a
   fresh Chromium *can* drive such pages by selector and log in from the
   password manager, so the blocker there is the WAF, not the markup.
   **Pitfall — a click that triggers a download shows no visual change.**
   "Export", "Download CSV", "Print to PDF" fire a browser download: the
   capture comes back `screen_unchanged: true` and the click reports
   `effect: unverifiable`. That is success, not failure — do NOT click again
   (a second click produces a duplicate/re-export). Check the filesystem
   instead: `find ~/Downloads -newermt '-10 minutes' \( -name '*.csv' -o -name '*.zip'
   -o -name '*.xlsx' -o -name '*.pdf' \)`. The download keeps the page's own
   naming (often a `.zip` wrapping several CSVs), so list the contents rather
   than guessing the filename.
   **Pitfall — one process, several windows:** `list_windows` can report a
   window title while `capture` on that `window_id` paints a *different*
   window of the same process (a personal mailbox showed up when the target
   was a marketplace tab). Before any input, check that the pixels match the
   title you asked for, and if they don't, open your own window
   (`firefox -new-window <url>`) and work there. Never click inside an
   unrelated personal window that a mis-targeted capture revealed.
3. **Never log the automation browser in yourself** — typing a password into
   a sign-in form is off-limits, and the interstitial means the credential
   would be refused anyway.

Provenance is `live`, but say the content came from the user's signed-in view:
the page may be personalized (drafts, private files, account-scoped data) and
is not what an anonymous visitor sees.

## Fake successes — routes that LIE

These return HTTP 200 with a plausible body that is NOT the page. The script
rejects them automatically; reject them manually too:

- **Google Cache is dead** (since mid-2024). `webcache.googleusercontent.com`
  returns 200 + tens of KB, but it's a Google Search interstitial with a JS
  redirect, not a cache. Never use it.
- **AMP caches** (`*.cdn.ampproject.org`) mostly return a ~300-byte
  `<title>Redirecting</title>` meta-refresh stub pointing back at the
  original (blocked) URL. Treating that as success creates a fetch loop.
- **Rate-limit bodies**: archive.today 429 pages are multi-KB HTML. Check for
  the target's actual content (title words, expected strings), not just size.
- **Batched extraction returning a sibling page.** Fetch several URLs in one
  call and the `results` array can come back aligned to a different order (or
  carry another page's table of contents); the body looks fine and cites the
  wrong document. Before quoting anything, assert the returned title/H1
  matches the URL you asked for — and if only a navigation/TOC page came back,
  you have the index, not the chapter: fetch the chapter URL explicitly.
  Never pair results to URLs by position alone; zip by URL field.

Detection heuristics the script applies: body under a per-route byte floor;
meta-refresh/JS-redirect stubs whose target is the original host; interstitial
titles ("Just a moment", "Redirecting", "Google Search", "Attention Required").

## Reddit: all mirrors are gated, snippets are what you get

Measured 2026-12-07 (threads <24 h old): `reddit.com` and `old.reddit.com` answer the automation
browser with "Prove your humanity" (bot wall); `web_extract` on the thread and on its `.json`
returns 403 from the keyless Firecrawl/Exa backends ("we do not support this site"); redlib
mirrors give 429 (`redlib.catsarch.com`), 404 (`redlib.perennialte.ch`) or refuse
(`safereddit.com`, `redlib.freedit.eu`); `api.pullpush.io/reddit/search/comment/?link_id=<id>`
returns **0 comments** for threads under ~48 h (indexing lag) and the submission endpoint times out.

What actually yields text: the search engine's own snippets — `web_search` on the thread title plus
a keyword (`anulação`, `gabarito`, the cargo) returns the post body and top comments inside
descriptions, which is enough to report substance. Budget **two** attempts at the site, then
switch to snippets and say the reading was partial. For a thread older than a few days, retry
Wayback (`archive.org/wayback/available?url=<thread>`) — archived Reddit threads render fine.

## Proxy relays: don't

Generic "web proxy" relays are man-in-the-middle by construction. Never send
cookies or Authorization headers through one, and don't use them for anything
the user will rely on — provenance is unverifiable. Prefer archives, which at
least timestamp their copies.
