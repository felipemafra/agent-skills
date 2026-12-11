"""Acesso rapido ao SEI em UMA chamada: estado, login, abrir <numero>, doc <id>, caixa.

Transporte CDP (Chrome DevTools Protocol) direto, sem Playwright/Selenium: cliente WebSocket
minimo sobre socket/stdlib, sessao "flatten", mundo isolado por frame (o SEI serve CSP que
derruba `Runtime.evaluate` no mundo principal) e Page.navigate. Zero dependencia externa.

Vantagem sobre o transporte Playwright: nao precisa instalar playwright nem baixar navegador;
o navegador ja aberto e reaproveitado entre chamadas (login pago uma vez). Para uma varredura
completa de unidades, o transporte Playwright mede menos tempo.

Ambiente (nada de instalacao no codigo):
    SEI_URL            raiz do SEI (default https://sei.ebserh.gov.br/)
    SEI_ORGAO          texto do orgao em #selOrgao; sem ele o login e recusado. Se faltar,
                       o script lista as opcoes da instancia em vez de adivinhar.
    SEI_ITEM_HINT      opcional: termo para achar o item no cofre (o URI do item ja e o criterio)
    SEI_CDP_PORTA      porta CDP do navegador (default 9333)
    BW_URL             daemon do Bitwarden (default http://localhost:8087)

Somente leitura: nao tramita, nao assina, nao atribui nada.

Uso:
    py sei_cdp.py estado
    py sei_cdp.py login [orgao]
    py sei_cdp.py abrir 12345.678901/2026-99
    py sei_cdp.py abrir 12345.678901/2026-99 --andamento      # + Consultar Andamento (1a pagina)
    py sei_cdp.py doc <id_documento>
    py sei_cdp.py caixa
"""
import base64
import json
import os
import socket
import struct
import sys
import time
import urllib.request
from urllib.parse import urlsplit

URL_PADRAO = "https://sei.ebserh.gov.br/"   # instancia publica da Rede Ebserh: nao e segredo


def _cfg_path():
    """Arquivo de config local, gravado por `configurar` (so URL e orgao: nada de credencial)."""
    if os.environ.get("SEI_CDP_CONFIG"):
        return os.environ["SEI_CDP_CONFIG"]
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "sei-cdp", "config.json")


def ler_config():
    try:
        with open(_cfg_path(), encoding="utf-8") as fh:
            dados = json.load(fh)
        return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def salvar_config(**campos):
    caminho = _cfg_path()
    dados = ler_config()
    dados.update({k: v for k, v in campos.items() if v})
    os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=1)
    try:
        os.chmod(caminho, 0o600)
    except Exception:
        pass
    return caminho


def _dotenv_caminhos():
    """`.env` ao lado do script e no diretorio atual; `SEI_CDP_ENV` aponta para outro arquivo."""
    forcado = os.environ.get("SEI_CDP_ENV")
    if forcado:
        return [forcado]
    return [os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"),
            os.path.join(os.getcwd(), ".env")]


def ler_dotenv():
    """Le KEY=VALOR de `.env` (comentario com #, aspas opcionais, `export` tolerado).

    O primeiro arquivo que define a chave vence. Nao sobrescreve o ambiente real: variavel de
    ambiente do processo sempre manda, senao rodar num shell ajustado deixaria de funcionar.
    """
    dados = {}
    for caminho in _dotenv_caminhos():
        try:
            with open(caminho, encoding="utf-8") as fh:
                for linha in fh:
                    linha = linha.strip()
                    if not linha or linha.startswith("#") or "=" not in linha:
                        continue
                    chave, _, valor = linha.partition("=")
                    chave = chave.strip()
                    if chave.startswith("export "):
                        chave = chave[7:].strip()
                    dados.setdefault(chave, valor.strip().strip('"').strip("'"))
        except Exception:
            continue
    return dados


_CHAVE_CFG = {"SEI_URL": "sei_url", "SEI_ORGAO": "sei_orgao", "SEI_ITEM_HINT": "sei_item_hint"}
CFG = ler_config()
DOTENV = ler_dotenv()


def _valor(nome, padrao=""):
    """Precedencia: ambiente do processo > .env > config local (`configurar`) > padrao."""
    return (os.environ.get(nome) or DOTENV.get(nome)
            or CFG.get(_CHAVE_CFG.get(nome, ""), "") or padrao)


# `SEI_CDP_PORT` e o nome documentado no catalogo `sei-brasil`; `SEI_CDP_PORTA` e o desta skill.
# Aceitar os dois evita "configurado e nao pega", que e o pior tipo de divergencia entre copias.
PORTA = int(_valor("SEI_CDP_PORTA") or _valor("SEI_CDP_PORT") or 9333)
RAIZ = (_valor("SEI_URL", URL_PADRAO)).rstrip("/") + "/"
HOST = urlsplit(RAIZ).hostname or ""
DAEMON = (_valor("BW_URL") or _valor("HERMES_BW_URL")
          or "http://localhost:8087")
MUNDO = _valor("SEI_CDP_MUNDO", "sei_cdp") or "sei_cdp"
ORGAO_PADRAO = (_valor("SEI_ORGAO") or "").strip()
HINT_PADRAO = _valor("SEI_ITEM_HINT") or ""


# ---------------------------------------------------------------- WebSocket minimo
class WS:
    def __init__(self, url, timeout=40):
        u = urlsplit(url)
        self.sock = socket.create_connection((u.hostname, u.port or 80), timeout=timeout)
        self.sock.settimeout(timeout)
        chave = base64.b64encode(os.urandom(16)).decode()
        caminho = u.path or "/"
        if u.query:
            caminho += "?" + u.query
        req = (
            "GET %s HTTP/1.1\r\nHost: %s:%s\r\nUpgrade: websocket\r\n"
            "Connection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n"
            % (caminho, u.hostname, u.port or 80, chave)
        )
        self.sock.sendall(req.encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            pedaco = self.sock.recv(4096)
            if not pedaco:
                raise RuntimeError("handshake websocket falhou")
            buf += pedaco
        cab, _, resto = buf.partition(b"\r\n\r\n")
        if b" 101 " not in cab.split(b"\r\n")[0]:
            raise RuntimeError("handshake recusado: %r" % cab.split(b"\r\n")[0])
        self.buf = resto

    # -- leitura crua
    def _ler(self, n):
        while len(self.buf) < n:
            pedaco = self.sock.recv(65536)
            if not pedaco:
                raise RuntimeError("conexao CDP fechada")
            self.buf += pedaco
        saida, self.buf = self.buf[:n], self.buf[n:]
        return saida

    def _enviar_frame(self, opcode, dados):
        cab = bytearray([0x80 | opcode])
        n = len(dados)
        if n < 126:
            cab.append(0x80 | n)
        elif n < 65536:
            cab.append(0x80 | 126)
            cab += struct.pack(">H", n)
        else:
            cab.append(0x80 | 127)
            cab += struct.pack(">Q", n)
        mascara = os.urandom(4)
        cab += mascara
        cab += bytes(b ^ mascara[i % 4] for i, b in enumerate(dados))
        self.sock.sendall(bytes(cab))

    def enviar(self, texto):
        self._enviar_frame(1, texto.encode())

    def receber(self):
        pedacos = []
        while True:
            b1, b2 = self._ler(2)
            fin, opcode = b1 >> 7, b1 & 0x0F
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._ler(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._ler(8))[0]
            mascara = self._ler(4) if b2 >> 7 else None
            dados = self._ler(n) if n else b""
            if mascara:
                dados = bytes(b ^ mascara[i % 4] for i, b in enumerate(dados))
            if opcode == 9:  # ping
                self._enviar_frame(10, dados)
                continue
            if opcode == 8:
                raise RuntimeError("websocket fechado pelo navegador")
            pedacos.append(dados)
            if fin:
                return b"".join(pedacos).decode("utf-8", "replace")

    def fechar(self):
        try:
            self.sock.close()
        except Exception:
            pass


# ---------------------------------------------------------------- CDP
def porta_do_harness():
    """Porta do Chromium de automacao lida de DevToolsActivePort (o harness usa porta efemera).

    Fallback para quando `SEI_CDP_PORTA` nao responde: o perfil temporario do harness e apagado
    ao fim da sessao, entao a porta NAO pode ser constante — e redescoberta a cada conexao.
    """
    import glob
    base = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "chromium")
    achados = sorted(glob.glob(os.path.join(base, "*", "DevToolsActivePort")),
                     key=os.path.getmtime, reverse=True)
    for arquivo in achados:
        try:
            with open(arquivo) as fh:
                porta = int(fh.read().split()[0])
            with urllib.request.urlopen("http://127.0.0.1:%d/json/version" % porta, timeout=3):
                return porta
        except Exception:
            continue
    return None


def http_json(caminho, metodo="GET"):
    global PORTA
    try:
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (PORTA, caminho), method=metodo)
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)
    except Exception:
        achada = porta_do_harness()
        if not achada or achada == PORTA:
            raise
        PORTA = achada
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (PORTA, caminho), method=metodo)
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)


def alvos():
    """Abas/janelas do navegador: [{id, tipo, url}]. Substitui o antigo cdp_tabs.list_targets()."""
    return [{"id": t.get("id"), "tipo": t.get("type"), "url": t.get("url")}
            for t in http_json("/json/list")]


def criar_alvo(url, janela=False):
    """Abre aba (janela=False) ou janela nova; devolve o id do alvo."""
    lista = http_json("/json/version")
    ws = WS(lista["webSocketDebuggerUrl"])
    try:
        ws.enviar(json.dumps({"id": 1, "method": "Target.createTarget",
                              "params": {"url": url, "newWindow": bool(janela)}}))
        while True:
            msg = json.loads(ws.receber())
            if msg.get("id") == 1:
                return (msg.get("result") or {}).get("targetId")
    finally:
        ws.fechar()


def fechar_alvo(alvo_id):
    """Fecha a aba pelo endpoint HTTP /json/close (nao precisa de sessao CDP)."""
    req = urllib.request.Request("http://127.0.0.1:%d/json/close/%s" % (PORTA, alvo_id))
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read().decode("utf-8", "replace").strip() or "ok"


def js_livre(expr, frame=None, nav=None, espera=None, match=None):
    """Avalia `expr` na aba aberta (opcionalmente navegando antes). Substitui o antigo sei_cdp.py.

    E o caminho de escape quando o resto do fluxo nao cobre o caso: leitura pontual, conferencia
    de campo, clique em link que a propria pagina trouxe. Nao autentica nada.
    """
    aba = Aba(match=match or HOST)
    try:
        if nav:
            aba.navegar(nav, espera=float(espera or 5.0))
        fid = None
        if frame:
            for f in aba.frames():
                if frame in (f.get("url") or ""):
                    fid = f["id"]
                    break
            if fid is None:
                return {"erro": "frame %r nao encontrado" % frame,
                        "frames": [f.get("url") for f in aba.frames()][:10]}
        bruto = aba.js(expr, fid)
        try:
            return {"valor": json.loads(bruto)}
        except Exception:
            return {"valor": bruto}
    finally:
        try:
            aba.fechar()
        finally:
            pass


class Aba:
    """Sessao CDP 'flatten' numa aba, com avaliacao por frame em mundo isolado."""

    def __init__(self, match=None, criar=False):
        match = match or HOST
        self.ws = None
        self._id = 0
        self.sessao = None
        alvo = None
        for t in http_json("/json/list"):
            if t.get("type") == "page" and match in (t.get("url") or ""):
                alvo = t
                break
        if alvo is None and criar:
            alvo = self._nova_aba(RAIZ)
        if alvo is None:
            paginas = [t for t in http_json("/json/list") if t.get("type") == "page"]
            alvo = paginas[0] if paginas else None
        if alvo is None:
            raise SystemExit("nenhuma aba de pagina no CDP (navegador aberto?)")
        self.ws = WS(alvo["webSocketDebuggerUrl"])
        self._id = 0
        self.sessao = None
        self.alvo = alvo
        self._anexar(alvo.get("targetId") or alvo.get("id"))

    def _nova_aba(self, url):
        lista = http_json("/json/version")
        ws = WS(lista["webSocketDebuggerUrl"])
        try:
            resp = self._chamar_em(ws, "Target.createTarget", {"url": url})
            novo = resp["result"]["targetId"]
        finally:
            ws.fechar()
        time.sleep(1.5)
        for t in http_json("/json/list"):
            if novo in (t.get("id"), t.get("targetId")):
                t["targetId"] = t.get("targetId") or t.get("id")
                return t
        raise RuntimeError("nao consegui criar aba")

    def _chamar_em(self, ws, metodo, params, sessao=None):
        self._id += 1
        ident = self._id
        msg = {"id": ident, "method": metodo, "params": params or {}}
        if sessao:
            msg["sessionId"] = sessao
        ws.enviar(json.dumps(msg))
        while True:
            resp = json.loads(ws.receber())
            if resp.get("id") == ident:
                return resp

    def cdp(self, metodo, **params):
        return self._chamar_em(self.ws, metodo, params, self.sessao)

    def _anexar(self, target_id):
        # aba em segundo plano congela o renderer: sem ativar, Page.enable/Runtime.enable travam
        try:
            self._chamar_em(self.ws, "Target.activateTarget", {"targetId": target_id})
        except Exception:
            pass
        resp = self._chamar_em(self.ws, "Target.attachToTarget", {"targetId": target_id, "flatten": True})
        self.sessao = resp["result"]["sessionId"]
        self.cdp("Page.enable")
        self.cdp("Runtime.enable")

    # -- frames
    def frames(self):
        arvore = self.cdp("Page.getFrameTree")["result"]["frameTree"]
        saida = []

        def anda(no):
            f = no["frame"]
            saida.append({"id": f["id"], "url": f.get("url", ""), "nome": f.get("name", "")})
            for filho in no.get("childFrames", []) or []:
                anda(filho)

        anda(arvore)
        return saida

    def _contexto(self, frame_id):
        resp = self.cdp("Page.createIsolatedWorld", frameId=frame_id, worldName=MUNDO)
        return resp.get("result", {}).get("executionContextId")

    def js(self, expr, frame_id=None):
        params = {"expression": expr, "returnByValue": True, "awaitPromise": True}
        if frame_id:
            ctx = self._contexto(frame_id)
            if not ctx:
                return None
            params["contextId"] = ctx
        resp = self.cdp("Runtime.evaluate", **params)
        res = resp.get("result", {})
        if res.get("exceptionDetails"):
            return {"__erro": str(res["exceptionDetails"].get("exception", {}).get("description", ""))[:200]}
        return res.get("result", {}).get("value")

    def principal(self):
        return self.frames()[0]["id"]

    def navegar(self, url, espera=5.0):
        self.cdp("Page.navigate", url=url)
        time.sleep(espera)

    def esperar_frame(self, trecho, timeout=25):
        limite = time.time() + timeout
        while time.time() < limite:
            for f in self.frames():
                if trecho in f["url"]:
                    return f
            time.sleep(1.0)
        return None

    def fechar(self):
        self.ws.fechar()


# ---------------------------------------------------------------- extracoes
JS_LOGADO = """(() => {
  const t = document.body ? document.body.innerText : '';
  const unidade = document.getElementById('lnkInfraUnidade');
  return JSON.stringify({
    url: location.href,
    login: !!document.getElementById('txtUsuario'),
    unidade: unidade ? unidade.innerText.trim() : null,
    temPesquisa: !!document.getElementById('txtPesquisaRapida'),
    texto: t.slice(0, 400)
  });
})()"""


def estado(aba):
    topo = aba.js(JS_LOGADO, aba.principal())
    if isinstance(topo, str):
        try:
            topo = json.loads(topo)
        except Exception:
            topo = {"bruto": topo[:300]}
    topo = topo or {}
    topo["logado"] = bool(topo.get("temPesquisa")) and not topo.get("login")
    topo["frames"] = [f["url"][:120] for f in aba.frames()]
    return topo


def garantir_sessao(aba):
    """Devolve estado; se nao logado, navega para a raiz e reavalia."""
    est = estado(aba)
    if est.get("logado"):
        return est
    aba.navegar(RAIZ, espera=6.0)
    return estado(aba)


def abrir(aba, numero, andamento=False):
    limpo = numero.strip()
    est = garantir_sessao(aba)
    if not est.get("logado"):
        return {"logado": False, "estado": est,
                "dica": "sem sessao SEI: login via Bitwarden (browser_vault unlock backend=bitwarden + fill)"}

    script = """(() => {
      const c = document.getElementById('txtPesquisaRapida');
      if (!c) return 'sem campo';
      c.value = %s;
      c.form.submit();
      return 'enviado';
    })()""" % json.dumps(limpo)
    envio = aba.js(script, aba.principal())

    frame_proc = aba.esperar_frame("procedimento_trabalhar", timeout=30) or aba.esperar_frame("arvore_visualizar", timeout=5)
    if not frame_proc:
        return {"logado": True, "enviado": envio, "achou": False,
                "frames": [f["url"][:140] for f in aba.frames()],
                "dica": "pesquisa nao navegou; conferir numero ou tela com dialogo pendente"}

    # 1a linha do visualizador (unidade / atribuicao / restricao)
    vis = aba.js(
        """(() => {
          const t = document.body ? document.body.innerText : '';
          return JSON.stringify({url: location.href, inicio: t.slice(0, 600).split('\\n').slice(0, 6)});
        })()""",
        frame_proc["id"],
    )
    try:
        vis = json.loads(vis) if isinstance(vis, str) else (vis or {})
    except Exception:
        vis = {"bruto": str(vis)[:300]}

    # arvore
    frame_arv = aba.esperar_frame("arvore", timeout=10)
    nos = []
    if frame_arv:
        bruto = aba.js(
            """(() => {
              const out = [];
              document.querySelectorAll('a.infraArvoreNo').forEach(a => {
                out.push({txt: (a.innerText || '').trim(), id: a.id || '',
                          href: (a.getAttribute('href') || '').slice(0, 60),
                          vazio: (a.getAttribute('href') || '') === 'about:blank'});
              });
              return JSON.stringify({total: out.length, nos: out.slice(0, 120)});
            })()""",
            frame_arv["id"],
        )
        try:
            nos = json.loads(bruto)
        except Exception:
            nos = {"erro": str(bruto)[:200]}

    saida = {"logado": True, "numero": limpo, "achou": True,
             "visualizacao": vis, "arvore": nos}

    if andamento:
        # clica DENTRO do frame da arvore (sem cruzar janelas: CSP/origem nao atrapalham)
        clicou = "sem frame arvore"
        if frame_arv:
            clicou = aba.js(
                """(() => {
                  const alvos = [...document.querySelectorAll('a')].filter(a =>
                    /consultar andamento/i.test(a.innerText || '') ||
                    /andamento/i.test(a.getAttribute('href') || ''));
                  if (!alvos.length) return 'sem link';
                  alvos[0].click();
                  return 'clicado:' + (alvos[0].innerText || '').trim();
                })()""",
                frame_arv["id"],
            )
        alvo, limite = None, time.time() + 18
        while time.time() < limite:
            for f in aba.frames():
                if "andamento" in f["url"]:
                    alvo = f
                    break
            if alvo:
                break
            time.sleep(1.2)
        if not alvo and frame_proc:
            alvo = frame_proc  # SEI costuma reaproveitar o frame de visualizacao
        texto = aba.js("document.body ? document.body.innerText.slice(0, 4000) : ''", alvo["id"]) if alvo else ""
        saida["andamento"] = {"clicou": clicou, "frame": (alvo or {}).get("url", "")[:100],
                              "texto": (texto or "")[:4000]}
    return saida


def doc(aba, doc_id):
    """Abre documento pelo id usando a pesquisa do topo do SEI (link que a propria pagina traz)."""
    est = garantir_sessao(aba)
    if not est.get("logado"):
        return {"logado": False, "dica": "sem sessao SEI"}
    script = """(() => {
      const a = document.querySelector('a[id="lnkSei%s"], a[href*="id_documento=%s"]');
      if (a) { a.click(); return 'click'; }
      const c = document.getElementById('txtPesquisaRapida');
      if (c) { c.value = '%s'; c.form.submit(); return 'pesquisa'; }
      return 'sem alvo';
    })()""" % (doc_id, doc_id, doc_id)
    acao = aba.js(script, aba.principal())
    alvo, melhor = None, 0
    limite = time.time() + 30
    while time.time() < limite:
        for f in aba.frames():
            if "documento" in f["url"] or "visualizar" in f["url"]:
                alvo = f
                break
        if alvo:
            break
        time.sleep(1.0)
    if not alvo:
        return {"documento": doc_id, "acao": acao, "achou": False,
                "frames": [f["url"][:140] for f in aba.frames()]}
    texto = aba.js("document.body ? document.body.innerText : ''", alvo["id"]) or ""
    return {"documento": doc_id, "acao": acao, "achou": bool(texto),
            "url": alvo["url"][:160], "chars": len(texto), "texto": texto[:6000]}


def caixa(aba):
    est = garantir_sessao(aba)
    if not est.get("logado"):
        return {"logado": False}
    frame = aba.esperar_frame("procedimento_controlar", timeout=6) or aba.esperar_frame("controlador", timeout=6)
    fid = frame["id"] if frame else aba.principal()
    bruto = aba.js(
        """(() => {
          const linhas = [...document.querySelectorAll('table.infraTable tr')].map(tr =>
            [...tr.querySelectorAll('td')].map(td => (td.innerText || '').trim().replace(/\\s+/g, ' ')));
          const cab = document.querySelector('caption, .infraCaption');
          return JSON.stringify({caption: cab ? cab.innerText.trim() : null, linhas: linhas.slice(0, 60)});
        })()""",
        fid,
    )
    try:
        return json.loads(bruto)
    except Exception:
        return {"erro": str(bruto)[:300]}


def credencial_sei(trecho=None, url_host=None, daemon=None):
    """Pega usuario/senha do cofre via daemon local do Bitwarden (`bw serve`).
    Criterio: URI do item == host do SEI (o mais confiavel); `trecho` (SEI_ITEM_HINT) e
    apenas desempate pelo nome do item. Nunca imprime a senha: quem usa passa direto ao JS."""
    trecho = trecho if trecho is not None else HINT_PADRAO
    url_host = url_host or HOST
    daemon = daemon or DAEMON
    with urllib.request.urlopen(daemon + "/list/object/items", timeout=20) as r:
        itens = json.load(r)["data"]["data"]
    melhor = None
    for it in itens:
        lg = it.get("login") or {}
        uris = " ".join((u.get("uri") or "") for u in lg.get("uris", []))
        nome = (it.get("name") or "").lower()
        if not lg.get("password"):
            continue
        if (url_host and url_host in uris) or (trecho and trecho.lower() in nome):
            if url_host and url_host in uris:
                melhor = (it, lg)
                break
            melhor = melhor or (it, lg)
    if not melhor:
        return None
    it, lg = melhor
    usu = (lg.get("username") or "").split("@")[0]   # SEI recusa o login com dominio
    return {"item": it.get("name"), "usuario": usu, "senha": lg.get("password"),
            "totp": lg.get("totp")}


def orgao_valido(orgao, lista):
    """Casa o orgao com um item de #selOrgao: exato primeiro, depois substring (case-insensitive)."""
    alvo = (orgao or "").strip().upper()
    if not alvo:
        return False
    return any(o.strip().upper() == alvo for o in lista) or         any(alvo in o.upper() for o in lista)


def opcoes_orgao_http(url=None):
    """Lista #selOrgao lendo o HTML do login por HTTP: nao precisa de navegador nem de sessao.

    E o caminho do primeiro uso (`configurar` / `orgaos`): antes de haver Chromium com CDP,
    a unica coisa que falta e saber o texto exato do orgao.
    """
    import html as _html
    import re as _re

    url = url or RAIZ
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        pagina = r.read().decode("utf-8", "replace")
    sel = _re.search(r'<select[^>]*id="selOrgao"[^>]*>(.*?)</select>', pagina, _re.S | _re.I)
    if not sel:
        return {"erro": "sem #selOrgao no HTML de %s (instancia com SSO ou layout diferente?)" % url}
    ops = []
    for valor, texto in _re.findall(r'<option[^>]*value="([^"]*)"[^>]*>(.*?)</option>',
                                    sel.group(1), _re.S | _re.I):
        limpo = _html.unescape(_re.sub(r"<[^>]+>", "", texto)).replace("\xa0", " ").strip()
        if limpo and (valor or "").strip().lower() not in ("", "null"):
            ops.append(limpo)
    return {"total": len(ops), "opcoes": ops}


def opcoes_orgao(aba):
    """Lista os itens de #selOrgao da instancia. Sem eles o login e recusado como senha invalida."""
    if not estado(aba).get("login"):
        aba.navegar(RAIZ, espera=4.0)
    bruto = aba.js(
        """(() => {
          const sel = document.getElementById('selOrgao');
          if (!sel) return JSON.stringify({erro: 'sem #selOrgao nesta tela'});
          return JSON.stringify({total: sel.options.length,
            opcoes: [...sel.options].map(o => o.textContent.trim()).filter(Boolean).slice(0, 80)});
        })()""",
        aba.principal(),
    )
    try:
        return json.loads(bruto)
    except Exception:
        return {"erro": str(bruto)[:200]}


def login(aba, orgao=None, daemon=None):
    """Autentica no SEI com a credencial do cofre (daemon local). Devolve estado logado.

    `orgao`: texto de um item de #selOrgao (substring basta). Sem argumento usa SEI_ORGAO;
    sem nenhum dos dois, devolve as opcoes da instancia em vez de tentar adivinhar.
    """
    orgao = (orgao or ORGAO_PADRAO).strip()
    est = estado(aba)
    if est.get("logado"):
        return {"ja_logado": True, "unidade": est.get("unidade")}
    if not est.get("login"):
        aba.navegar(RAIZ, espera=4.0)
        est = estado(aba)
    if not orgao:
        return {"erro": "SEI_ORGAO nao definido: sem o orgao o SEI recusa o login como senha invalida",
                "opcoes": opcoes_orgao(aba), "dica": "export SEI_ORGAO='<item de opcoes>'"}
    # valida o orgao ANTES de digitar a senha: orgao errado volta como "senha invalida" e
    # manda o diagnostico para o lado errado (cofre) em vez do seletor
    opcoes = opcoes_orgao(aba)
    lista = (opcoes or {}).get("opcoes") or []
    if lista and not orgao_valido(orgao, lista):
        return {"erro": "orgao %r nao existe em #selOrgao desta instancia" % orgao,
                "opcoes": opcoes, "dica": "use um dos itens de opcoes (substring basta)"}

    cred = credencial_sei(daemon=daemon)
    if not cred:
        return {"erro": "sem credencial no cofre para %s (ou daemon %s fora do ar); "
                        "suba `bw serve` e desbloqueie o cofre" % (HOST, DAEMON)}

    # preenche pelo mundo isolado, com eventos nativos (o SEI usa mascara em pwdSenha)
    js = """((dados) => {
      const set = (el, v) => {
        if (!el) return false;
        const proto = Object.getPrototypeOf(el);
        const desc = Object.getOwnPropertyDescriptor(proto, 'value');
        if (desc && desc.set) desc.set.call(el, v); else el.value = v;
        el.dispatchEvent(new Event('input', {bubbles: true}));
        el.dispatchEvent(new Event('change', {bubbles: true}));
        return true;
      };
      const okU = set(document.getElementById('txtUsuario'), dados.u);
      const sel = document.getElementById('selOrgao');
      let op = null;
      if (sel) {
        const alvo = (dados.organ || '').trim().toUpperCase();
        const ops = [...sel.options];
        op = ops.find(o => o.textContent.trim().toUpperCase() === alvo)
          || ops.find(o => o.textContent.trim().toUpperCase().includes(alvo));
        if (op) { sel.value = op.value;
          sel.dispatchEvent(new Event('change', {bubbles: true})); }
      }
      const txt = document.getElementById('pwdSenha');                      // mascara visivel
      const pwd = document.querySelector('input[type=password][name=pwdSenha]');
      if (txt) set(txt, dados.s);
      if (pwd) set(pwd, dados.s);
      return JSON.stringify({usuario: okU, senhaLen: (pwd ? pwd.value.length : 0),
                             orgao: op ? op.textContent.trim() : (sel ? sel.value : null),
                             acao: !!document.getElementById('sbmAcessar')});
    })"""
    preenchido = aba.js(js + "(%s)" % json.dumps({"u": cred["usuario"], "s": cred["senha"], "organ": orgao}),
                        aba.principal())
    aba.js("(() => { const b = document.getElementById('sbmAcessar'); if (b) b.click(); return 1; })()",
           aba.principal())
    limite = time.time() + 30
    while time.time() < limite:
        time.sleep(1.5)
        est = estado(aba)
        if est.get("logado"):
            break
        if est.get("login") and "infra" in (est.get("texto") or "").lower():
            pass
    return {"enviado": preenchido, "logado": bool(est.get("logado")),
            "unidade": est.get("unidade"), "url": est.get("url"),
            "texto": (est.get("texto") or "")[:300]}


def pesquisa_form(aba):
    """Abre a tela de Pesquisa do SEI e despeja os campos (para achar o filtro 'em meu nome')."""
    if not estado(aba).get("logado"):
        return {"logado": False}
    aba.navegar(RAIZ + "controlador.php?acao=procedimento_pesquisar", espera=5.0)
    frame = aba.esperar_frame("procedimento_pesquisar", timeout=15) or aba.esperar_frame("pesquisar", timeout=8)
    fid = (frame or {}).get("id") or aba.principal()
    bruto = aba.js(
        """(() => {
          const campos = [...document.querySelectorAll('input,select,textarea')].map(e => ({
            tag: e.tagName, id: e.id, name: e.name, type: e.type,
            txt: (e.innerText || '').trim().slice(0, 60),
            ops: e.tagName === 'SELECT' ? [...e.options].map(o => o.textContent.trim()).slice(0, 12) : undefined
          }));
          const links = [...document.querySelectorAll('a')].map(a => (a.innerText || '').trim())
            .filter(t => /nome|interessad|atribuid/i.test(t)).slice(0, 20);
          return JSON.stringify({url: location.href, total: campos.length, campos: campos.slice(0, 40), links});
        })()""",
        fid,
    )
    try:
        return json.loads(bruto)
    except Exception:
        return {"erro": str(bruto)[:400], "frame": fid}


def configurar(url=None, orgao=None):
    """Primeiro uso: pergunta URL e orgao UMA vez e grava em config local.

    Nunca pergunta credencial (cofre e o unico lugar de senha) e nunca pergunta unidade:
    unidade muda durante o expediente e se le da tela. Em execucao sem terminal, nao pergunta
    nada: devolve o que falta e como definir.
    """
    url = (url or _valor("SEI_URL", URL_PADRAO)).strip()
    orgao = (orgao or _valor("SEI_ORGAO") or "").strip()

    def perguntar(texto):
        """Pergunta com o prompt no stderr (stdout e JSON) e devolve None se o stdin fechar."""
        sys.stderr.write(texto)
        sys.stderr.flush()
        try:
            return input().strip()
        except (EOFError, KeyboardInterrupt):
            sys.stderr.write("\n")
            return None

    def abortar(motivo):
        return {"config": _cfg_path(), "sei_url": url, "sei_orgao": orgao or None,
                "erro": motivo,
                "falta": [k for k, v in (("SEI_URL", url), ("SEI_ORGAO", orgao)) if not v],
                "dica": "defina SEI_URL e SEI_ORGAO no ambiente, ou rode este comando num terminal"}

    sys.stderr.write("configuracao do transporte CDP do SEI — nada de senha aqui "
                     "(a credencial e do cofre).\n")
    lido = perguntar("SEI_URL [%s]: " % url)
    if lido is None:
        return abortar("sem terminal interativo: stdin fechado antes da primeira resposta")
    url = lido or url

    opcoes = []
    origem = ""
    try:
        achadas = opcoes_orgao_http(url)
        if achadas.get("opcoes"):
            opcoes, origem = achadas["opcoes"], "HTTP"
    except Exception as e:
        sys.stderr.write("  (HTTP para listar #selOrgao falhou: %s)\n" % str(e)[:80])
    if not opcoes:
        try:
            aba = Aba(match=urlsplit(url).hostname or "", criar=True)
            try:
                aba.navegar(url, espera=4.0)
                opcoes = (opcoes_orgao(aba) or {}).get("opcoes") or []
                origem = "navegador"
            finally:
                aba.fechar()
        except Exception as e:
            sys.stderr.write("  (nao consegui listar #selOrgao: %s — suba o navegador com "
                             "--remote-debugging-port=%d para a lista)\n" % (str(e)[:80], PORTA))

    if opcoes:
        sys.stderr.write("  orgaos desta instancia:\n")
        for i, o in enumerate(opcoes, 1):
            sys.stderr.write("   %2d. %s\n" % (i, o))
        sys.stderr.flush()
    entrada = perguntar("SEI_ORGAO%s [%s]: " % (" (numero ou trecho)" if opcoes else "",
                                               orgao or "obrigatorio"))
    if entrada is None:
        return abortar("sem terminal interativo: stdin fechado antes da resposta do orgao")
    if entrada:
        if entrada.isdigit() and opcoes and 1 <= int(entrada) <= len(opcoes):
            orgao = opcoes[int(entrada) - 1]
        elif entrada.isdigit() and not opcoes:
            return {"erro": "recebi um numero (%s) mas nao consegui listar #selOrgao para traduzir: "
                            "informe o texto do orgao" % entrada,
                    "config": _cfg_path()}
        else:
            orgao = entrada
    if opcoes and not orgao_valido(orgao, opcoes):
        return {"erro": "orgao %r nao casa com nenhum item de #selOrgao" % orgao,
                "opcoes": opcoes, "config": _cfg_path()}
    if not orgao:
        return {"erro": "SEI_ORGAO vazio: sem ele o SEI recusa o login", "config": _cfg_path()}

    caminho = salvar_config(sei_url=url, sei_orgao=orgao)
    out = {"gravado": caminho, "sei_url": url, "sei_orgao": orgao,
           "opcoes_listadas": len(opcoes), "origem_lista": origem or None,
           "proximo": "python sei_cdp.py login"}
    # se o ambiente ou um .env define a mesma chave, o config gravado nao e o que vale: avise
    ofuscado = [k for k in ("SEI_URL", "SEI_ORGAO") if os.environ.get(k) or DOTENV.get(k)]
    if ofuscado:
        out["aviso"] = ("ambiente ou .env definem %s: tem precedencia sobre o valor gravado; "
                        "remova a linha do .env ou a variavel para o config valer"
                        % ", ".join(ofuscado))
    return out


# ---------------------------------------------------------------- CLI
def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1].lower()
    arg = argv[2] if len(argv) > 2 and not argv[2].startswith("--") else None

    def opcao(nome, padrao=None):
        if nome in argv:
            i = argv.index(nome)
            return argv[i + 1] if i + 1 < len(argv) else padrao
        return padrao

    portas = opcao("--porta") or opcao("--port")
    if portas:
        global PORTA
        PORTA = int(portas)

    conhecidos = ("configurar", "config", "orgaos", "orgaos-http", "estado", "login",
                  "pesquisa", "abrir", "doc", "caixa", "js", "abas", "abrir-aba", "fechar-aba")
    if cmd not in conhecidos:
        # compatibilidade: `sei_cdp.py "location.href"` (CLI antiga) = avaliar JS
        out = js_livre(argv[1], frame=opcao("--frame"), nav=opcao("--nav"),
                       espera=opcao("--wait"), match=opcao("--match"))
        valor = out.get("valor")
        print(valor if isinstance(valor, str) else
              json.dumps(out if "valor" not in out else valor, ensure_ascii=False, indent=1))
        return 0 if "erro" not in out else 3
    if cmd in ("configurar", "config"):
        out = configurar(arg)
        out["segundos"] = 0.0
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if not out.get("erro") and not out.get("falta") else 2
    if cmd in ("orgaos", "orgaos-http"):
        out = opcoes_orgao_http(arg)
        out["config"] = _cfg_path()
        out["atual"] = ORGAO_PADRAO or None
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if out.get("opcoes") else 2
    if cmd == "abas":
        print(json.dumps({"alvos": alvos(), "porta": PORTA}, ensure_ascii=False, indent=1))
        return 0
    if cmd == "abrir-aba" and arg:
        novo = criar_alvo(arg, janela="--janela" in argv)
        print(json.dumps({"aberta": novo, "url": arg, "janela": "--janela" in argv},
                         ensure_ascii=False, indent=1))
        return 0
    if cmd == "fechar-aba" and arg:
        print(json.dumps({"fechada": arg, "resposta": fechar_alvo(arg)}, ensure_ascii=False,
                         indent=1))
        return 0
    if cmd == "js" and arg:
        out = js_livre(arg, frame=opcao("--frame"), nav=opcao("--nav"),
                       espera=opcao("--wait"), match=opcao("--match"))
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0 if "erro" not in out else 3
    t0 = time.time()
    aba = Aba(criar=(cmd in ("abrir", "doc", "estado", "login", "pesquisa")))
    try:
        if cmd == "estado":
            out = estado(aba)
        elif cmd == "login":
            out = login(aba, orgao=arg)
        elif cmd == "pesquisa":
            out = pesquisa_form(aba)
        elif cmd == "abrir" and arg:
            out = abrir(aba, arg, andamento="--andamento" in argv)
        elif cmd == "doc" and arg:
            out = doc(aba, arg)
        elif cmd == "caixa":
            out = caixa(aba)
        else:
            print("comando invalido: use configurar | orgaos | estado | login [orgao] | pesquisa | "
                  "caixa | abrir <numero> | doc <id> | js <expr> | abas | abrir-aba <url> | "
                  "fechar-aba <id>")
            return 2
    finally:
        aba.fechar()
    out["segundos"] = round(time.time() - t0, 1)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if out.get("logado") is False or out.get("erro"):
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
