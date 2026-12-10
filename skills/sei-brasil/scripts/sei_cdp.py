"""Avalia JavaScript na aba do SEI por CDP puro (sem browser_exec/browser_harness).

Uso:
    py sei_cdp.py "location.href"
    py sei_cdp.py "[...document.querySelectorAll('caption')].map(c=>c.innerText)"
    py sei_cdp.py "document.body.innerText.slice(0,800)" --nav "https://...controlador.php?..." --wait 9

Por que existe: quando o daemon do harness trava (Runtime.evaluate timed out em 5 s, js() em
about:blank) ou quando a saÃ­da do browser_exec estÃ¡ grande demais, este cliente fala direto com o
Chromium jÃ¡ aberto na porta de depuraÃ§Ã£o e devolve o valor de Runtime.evaluate (returnByValue).
NÃ£o abre aba nova: usa a aba 'page' cuja URL contÃ©m --match (default 'sei').

Requisitos: o Chromium escutando em 127.0.0.1:<porta> (default 9333) e o pacote
`websockets` no interpretador usado. A senha nunca passa por aqui: autentique antes
(references/login-e-unidades.md) e use este helper sÃ³ para navegar/ler.
"""
import asyncio
import json
import sys
import urllib.request


def targets(port=9333):
    with urllib.request.urlopen("http://127.0.0.1:%d/json/list" % port, timeout=5) as r:
        return json.load(r)


def ws_url(port=9333, match="sei"):
    pages = [t for t in targets(port) if t.get("type") == "page"]
    for t in pages:
        if match in (t.get("url") or ""):
            return t["webSocketDebuggerUrl"]
    if pages:
        return pages[0]["webSocketDebuggerUrl"]
    raise SystemExit("sem aba 'page' no CDP; o navegador esta aberto?")


async def _run(expr, nav=None, wait=9.0, port=9333, match="sei"):
    import websockets

    async with websockets.connect(ws_url(port, match), max_size=50_000_000) as ws:
        state = {"id": 0}

        async def call(method, **params):
            state["id"] += 1
            ident = state["id"]
            await ws.send(json.dumps({"id": ident, "method": method, "params": params}))
            while True:
                msg = json.loads(await ws.recv())
                if msg.get("id") == ident:
                    return msg

        if nav:
            await call("Page.navigate", url=nav)
            await asyncio.sleep(wait)
        resp = await call(
            "Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True
        )
        res = resp.get("result", {})
        if "exceptionDetails" in res:
            return "ERRO: " + json.dumps(res["exceptionDetails"].get("exception", {}), ensure_ascii=False)
        return res.get("result", {}).get("value")


def run(expr, nav=None, wait=9.0, port=9333, match="sei"):
    return asyncio.run(_run(expr, nav=nav, wait=wait, port=port, match=match))


def main(argv):
    expr = argv[1]
    nav, wait, port, match = None, 9.0, 9333, "sei"
    rest = argv[2:]
    i = 0
    while i < len(rest):
        if rest[i] == "--nav":
            nav = rest[i + 1]; i += 2
        elif rest[i] == "--wait":
            wait = float(rest[i + 1]); i += 2
        elif rest[i] == "--port":
            port = int(rest[i + 1]); i += 2
        elif rest[i] == "--match":
            match = rest[i + 1]; i += 2
        else:
            i += 1
    out = run(expr, nav=nav, wait=wait, port=port, match=match)
    print(out if isinstance(out, str) else json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv)
