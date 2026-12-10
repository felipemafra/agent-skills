#!/usr/bin/env python3
"""CDP por ALVO: ler/agir numa aba ou janela especÃ­fica do Chromium de automaÃ§Ã£o.

Por que existe: no browser_exec, `js()` e `cdp(...)` avaliam no alvo ATIVO, nÃ£o no que vocÃª
mandou. Medir duas abas assim devolve o mesmo resultado nas duas (viÃ©s do alvo ativo) e ja
rendeu diagnostico errado. Aqui cada alvo tem sessao propria (Target.attachToTarget,
flatten=True) e o Runtime.evaluate vai com `sessionId`.

Uso tipico (rodar de terminal, nao no browser_exec):

    import asyncio, sys; sys.path.insert(0, r'scripts')
    from cdp_tabs import Browser, list_targets

    async def main():
        async with Browser() as b:
            t = [x[0] for x in list_targets() if x[1] == 'page'][0]
            print(await b.evaluate(t, "location.href"))
            nova = await b.new_target(os.environ.get("SEI_URL", "https://sei.orgao.gov.br/"), window=True)
            await asyncio.sleep(7)
            print(await b.evaluate(nova, "document.title"))
    asyncio.run(main())

Nota de ciclo de vida: o harness apaga o diretorio de perfil temporario do Chromium quando a
sessao de automacao encerra, e com ele o DevToolsActivePort â€” por isso a porta e redescoberta a
cada conexao (glob pelo arquivo mais recente), nunca fixada em constante. Se o glob nao achar
nada, o navegador de automacao esta morto: refaca o login, nao depure o SEI.
"""
import asyncio
import glob
import json
import os
import urllib.request

import websockets

PROBE_LOGADO = (
    "[document.title,"
    " (document.querySelector('input[name=pwdSenha]')?'FORM-LOGIN':'logado'),"
    " (document.querySelector('#lnkInfraUnidade')||{innerText:'SEM-MENU'}).innerText.trim(),"
    " location.href]"
)


def port_and_browser():
    """(porta, ws_url_do_browser) do Chromium de automacao mais recente."""
    root = os.path.expandvars(r"%LOCALAPPDATA%\\chromium")
    cands = sorted(glob.glob(os.path.join(root, "*", "DevToolsActivePort")),
                   key=os.path.getmtime, reverse=True)
    if not cands:
        raise RuntimeError("DevToolsActivePort nao encontrado em %s (navegador morto?)" % root)
    port, path = open(cands[0]).read().split()[:2]
    return int(port), "ws://127.0.0.1:%s%s" % (port, path)


def list_targets():
    """[(id, type, url), ...] direto de /json/list."""
    port, _ = port_and_browser()
    data = json.load(urllib.request.urlopen("http://127.0.0.1:%s/json/list" % port, timeout=5))
    return [(x["id"], x["type"], x["url"]) for x in data]


class Browser:
    def __init__(self, ws_url=None):
        self.ws_url = ws_url or port_and_browser()[1]
        self.ws = None
        self._id = 0

    async def __aenter__(self):
        self.ws = await websockets.connect(self.ws_url, max_size=64 * 1024 * 1024)
        return self

    async def __aexit__(self, *exc):
        if self.ws:
            await self.ws.close()

    async def send(self, method, params=None, session=None):
        self._id += 1
        msg = {"id": self._id, "method": method, "params": params or {}}
        if session:
            msg["sessionId"] = session
        await self.ws.send(json.dumps(msg))
        while True:
            r = json.loads(await self.ws.recv())
            if r.get("id") == self._id:
                if "error" in r:
                    raise RuntimeError("%s: %s" % (method, r["error"]))
                return r.get("result", {})

    async def attach(self, target_id):
        return (await self.send("Target.attachToTarget",
                                {"targetId": target_id, "flatten": True}))["sessionId"]

    async def evaluate(self, target_id, expr, await_promise=False):
        """Avalia `expr` NO alvo indicado (sessao propria), nunca no alvo ativo."""
        sid = await self.attach(target_id)
        r = await self.send("Runtime.evaluate",
                            {"expression": expr, "returnByValue": True,
                             "awaitPromise": await_promise}, session=sid)
        res = r.get("result", {})
        if r.get("exceptionDetails"):
            raise RuntimeError("JS: %s" % r["exceptionDetails"].get("text"))
        return res.get("value")

    async def new_target(self, url, window=False):
        """Abre aba (window=False) ou JANELA nova (window=True). Devolve targetId."""
        r = await self.send("Target.createTarget", {"url": url, "newWindow": bool(window)})
        return r["targetId"]

    async def close_target(self, target_id):
        return await self.send("Target.closeTarget", {"targetId": target_id})
