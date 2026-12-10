#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Login e leitura da caixa do SEI 4.x — adaptador genérico de tela de login.

O SEI/SIP mantém o CONTRATO do formulário (`#frmLogin`, `#txtUsuario`, `#pwdSenha`,
`#selOrgao`, senha mascarada por `MaskedPassword`, `onsubmit="return acaoLogin(2)"`).
O que muda de instalação para instalação é a ENTREGA: id do botão (`sbmAcessar`,
`Acessar`, …), se `selOrgao` traz lista de órgãos, captcha depois da primeira falha e,
em algumas instâncias, login por SSO (gov.br) sem campo nenhum. Este script não assume
id de botão nem presença de `selOrgao`; ele detecta, e para quando encontra SSO/captcha
em vez de tentar adivinhar.

Uso:
    python sei_login.py caixa            # loga e lista a caixa da unidade atual
    python sei_login.py caixa --json
    python sei_login.py tela             # só diagnostica a tela de login (não autentica)

Ambiente:
    SEI_URL         (obrigatório) ex.: https://sei.exemplo.gov.br
    SEI_ORGAO       substring do órgão no `#selOrgao` (ex.: "HUSE-Unirio"). Obrigatório
                    quando a instância lista mais de um órgão; ignorado quando não há lista.
    SEI_USUARIO     alternativa ao cofre. Login SEM domínio: o SEI recusa
    SEI_SENHA       "usuario@dominio" e a mensagem é "Usuário ou Senha Inválida".
    SEI_ITEM_HINT   termo para localizar o item no cofre (padrão "sei")
    BW_URL          daemon do Bitwarden (padrão http://localhost:8087);
                    HERMES_BW_URL continua aceito por compatibilidade
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BW_URL = (os.environ.get("BW_URL") or os.environ.get("HERMES_BW_URL")
          or "http://localhost:8087").rstrip("/")


# ------------------------------------------------------------------ credencial
def credencial(hint=None):
    """Usuário/senha do daemon do Bitwarden; cai para SEI_USUARIO/SEI_SENHA.

    Nunca imprime a senha. O usuário é devolvido SEM domínio — o SEI recusa o login
    e-mailado devolvendo a mesma frase de senha inválida.
    """
    usu = os.environ.get("SEI_USUARIO")
    sen = os.environ.get("SEI_SENHA")
    if usu and sen:
        return {"origem": "env", "usuario": usu.split("@")[0], "senha": sen}
    hint = hint or os.environ.get("SEI_ITEM_HINT", "sei")
    try:
        url = f"{BW_URL}/list/object/items?search={urllib.parse.quote(hint)}"
        with urllib.request.urlopen(url, timeout=10) as r:
            itens = json.loads(r.read().decode("utf-8")).get("data", {}).get("data", [])
    except (urllib.error.URLError, OSError) as exc:
        raise RuntimeError(f"cofre inacessível em {BW_URL} ({exc}); rode `bw serve` ou use SEI_USUARIO/SEI_SENHA")
    host = urllib.parse.urlsplit(os.environ.get("SEI_URL", "")).hostname or ""
    escolhido = None
    for it in itens:
        lg = it.get("login") or {}
        if it.get("type") != 1 or not lg.get("password"):
            continue
        uris = " ".join((u.get("uri") or "") for u in (lg.get("uris") or []))
        if host and host in uris:
            escolhido = it
            break
        escolhido = escolhido or it
    if not escolhido:
        raise RuntimeError(f"nenhum item com senha no cofre para '{hint}' (nem SEI_USUARIO/SEI_SENHA)")
    lg = escolhido["login"]
    return {"origem": f"cofre:{escolhido.get('name')}", "usuario": (lg.get("username") or "").split("@")[0],
            "senha": lg.get("password")}


# ------------------------------------------------------------------ detecção
JS_CAMPOS = """(() => {
  const q = s => document.querySelector(s);
  const frm = q('#frmLogin') || q('form[action*="login"]');
  const botoes = frm ? [...frm.querySelectorAll('button[type=submit],input[type=submit]')].map(b => ({id: b.id, txt: (b.value || b.innerText || '').trim()})) : [];
  const sel = q('#selOrgao');
  return {
    url: location.href,
    temForm: !!frm,
    usuario: !!q('#txtUsuario') || !!q('input[name=txtUsuario]'),
    senhaOculta: !!q('input[type=password][name=pwdSenha]'),
    senhaVisivel: !!q('#pwdSenha'),
    mascara: typeof MaskedPassword !== 'undefined',
    orgaos: sel ? [...sel.options].map(o => ({value: o.value, text: o.textContent.trim()})) : [],
    botoes: botoes,
    captcha: !!q('#txtInfraCaptcha') || !!q('img[src*="captcha"]'),
    sso: !!q('a[href*="sso"],a[href*="gov.br"],a[href*="icpbrasil"],form[action*="sso"]') ||
         (!q('#txtUsuario') && /entrar com|gov\\.br|sso|login único/i.test(document.body.innerText || ''))
  };
})()"""


def tela(page):
    """Diagnóstico da tela de login, sem autenticar."""
    return page.evaluate(JS_CAMPOS)


# ------------------------------------------------------------------ login
def logar(page, orgao=None, cred=None):
    """Autentica. Devolve {ok, tela, unidade, url, motivo?} — nunca a senha."""
    cred = cred or credencial()
    page.goto(os.environ["SEI_URL"], wait_until="domcontentloaded", timeout=45000)
    info = tela(page)

    if info["sso"] and not info["usuario"]:
        return {"ok": False, "motivo": "login por SSO/gov.br: esta skill não automatiza SSO — "
                                       "autentique no navegador e use os scripts de CDP",
                "tela": info}
    if info["captcha"]:
        return {"ok": False, "motivo": "captcha na tela de login: resolva no navegador e "
                                       "reuse a sessão pelos scripts de CDP", "tela": info}
    if not info["temForm"] or not info["usuario"]:
        return {"ok": False, "motivo": "formulário de login não reconhecido (instância com "
                                       "tela própria?): inspecione e registre em references/login-adapters.md",
                "tela": info}

    if len(info["orgaos"]) > 1:
        alvo = (orgao or "").upper()
        match = [o for o in info["orgaos"] if alvo and alvo in o["text"].upper()]
        if not match:
            return {"ok": False, "motivo": "escolha o órgão com SEI_ORGAO (substring de um item da lista)",
                    "orgaos": [o["text"] for o in info["orgaos"]], "tela": {"url": info["url"]}}
        orgao_valor = match[0]["value"]
        orgao_texto = match[0]["text"]
    else:
        orgao_valor = info["orgaos"][0]["value"] if info["orgaos"] else None
        orgao_texto = info["orgaos"][0]["text"] if info["orgaos"] else None

    # preenche os DOIS campos de senha: o visível é mascarado (MaskedPassword) e o
    # que o servidor recebe é o `input[name=pwdSenha]`; em algumas instalações os
    # papéis se invertem, então o mesmo valor vai nos dois.
    preenchido = page.evaluate("""(d) => {
      const set = (el, v) => {
        if (!el) return false;
        const desc = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), 'value');
        if (desc && desc.set) desc.set.call(el, v); else el.value = v;
        el.dispatchEvent(new Event('input', {bubbles: true}));
        el.dispatchEvent(new Event('change', {bubbles: true}));
        return true;
      };
      const okU = set(document.querySelector('#txtUsuario') || document.querySelector('input[name=txtUsuario]'), d.u);
      const sel = document.querySelector('#selOrgao');
      if (sel && d.orgao) {
        const op = [...sel.options].find(o => o.value === d.orgao);
        if (op) { sel.value = op.value; sel.dispatchEvent(new Event('change', {bubbles: true})); }
      }
      const vis = document.querySelector('#pwdSenha');
      const oculta = document.querySelector('input[type=password][name=pwdSenha]');
      if (vis && vis !== oculta) set(vis, d.s);
      if (oculta) set(oculta, d.s);
      return {usuario: okU, lenVis: vis ? vis.value.length : -1,
              lenOculta: oculta ? oculta.value.length : -1,
              orgao: sel ? sel.value : null};
    }""", {"u": cred["usuario"], "s": cred["senha"], "orgao": orgao_valor})

    if preenchido.get("lenOculta") == 0 and preenchido.get("lenVis") == 0:
        return {"ok": False, "motivo": "senha não chegou aos campos (cofre travado? credencial vazia?)",
                "preenchido": {k: v for k, v in preenchido.items() if k != "s"}, "tela": {"url": info["url"]}}

    # submete pelo próprio form: não depende do id do botão, que muda por instalação
    submeteu = page.evaluate("""() => {
      const frm = document.querySelector('#frmLogin');
      if (!frm) return 'sem form';
      if (frm.requestSubmit) { try { frm.requestSubmit(); return 'requestSubmit'; } catch (e) {} }
      frm.submit(); return 'submit';
    }""")
    limite, unidade = time.time() + 45, None
    while time.time() < limite:
        time.sleep(1.5)
        try:
            unidade = page.inner_text("#lnkInfraUnidade").strip() or None
            if unidade:
                break
        except Exception:
            pass
        if re.search(r"login\.php", page.url) and "Senha Inválida" in page.content():
            return {"ok": False, "motivo": "Usuário ou Senha Inválida — confira o login SEM domínio "
                                           "e o órgão selecionado antes de culpar a senha",
                    "usuario_enviado": cred["usuario"], "orgao": orgao_texto,
                    "preenchido": preenchido}
    return {"ok": bool(unidade), "unidade": unidade, "url": page.url,
            "orgao": orgao_texto, "submit": submeteu, "credencial": cred["origem"],
            "preenchido": preenchido}


# ------------------------------------------------------------------ caixa
JS_CAIXA = """(() => {
  const norm = s => (s || '').replace(/\\s+/g, ' ').trim();
  const tabs = [...document.querySelectorAll('table.infraTable')].map(t => {
    const cap = t.querySelector('caption');
    return {
      caption: cap ? norm(cap.innerText) : null,
      head: t.rows.length ? [...t.rows[0].cells].map(c => norm(c.innerText)) : [],
      rows: [...t.rows].slice(1).map(r => [...r.cells].map(c => norm(c.innerText)))
                  .filter(r => r.length > 1 && r.some(c => c))
    };
  });
  const e = document.getElementById('lnkInfraUnidade');
  return {unidade: e ? norm(e.innerText) : null, url: location.href, tabelas: tabs};
})()"""


def ler_caixa(page):
    """Caixa da unidade atual: captions, cabeçalhos e linhas das tabelas presentes."""
    try:
        page.click("text=Controle de Processos", timeout=8000)
    except Exception:
        pass
    page.wait_for_load_state("networkidle", timeout=30000)
    time.sleep(4)
    dados = page.evaluate(JS_CAIXA)
    dados["total_linhas"] = sum(len(t["rows"]) for t in dados["tabelas"])
    dados["captions"] = [t["caption"] for t in dados["tabelas"] if t["caption"]]
    return dados


def abrir_navegador(p, headless=True):
    browser = p.chromium.launch(headless=headless)
    page = browser.new_page(viewport={"width": 1400, "height": 1000}, locale="pt-BR")
    return browser, page


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "caixa"
    if not os.environ.get("SEI_URL"):
        print("defina SEI_URL (ex.: https://sei.exemplo.gov.br)", file=sys.stderr)
        return 2
    as_json = "--json" in argv
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser, page = abrir_navegador(p, headless="--headed" not in argv)
        try:
            if cmd == "tela":
                page.goto(os.environ["SEI_URL"], wait_until="domcontentloaded", timeout=45000)
                info = tela(page)
                print(json.dumps(info, ensure_ascii=False, indent=1))
                return 0
            log = logar(page, orgao=os.environ.get("SEI_ORGAO"))
            if not log.get("ok"):
                print(json.dumps({"login": log}, ensure_ascii=False, indent=1))
                return 3
            saida = {"login": {k: log.get(k) for k in ("unidade", "orgao", "credencial", "submit")}}
            if cmd == "caixa":
                saida.update(ler_caixa(page))
            print(json.dumps(saida, ensure_ascii=False, indent=1) if as_json or cmd != "caixa"
                  else _texto_caixa(saida))
            return 0
        finally:
            browser.close()


def _texto_caixa(saida):
    d = saida
    linhas = [f"--- UNIDADE: {d.get('unidade')} | captions: {d.get('captions')} | linhas: {d.get('total_linhas')}"]
    for t in d.get("tabelas", []):
        linhas.append(f"[{t['caption']}] {t['head']}")
        for r in t["rows"]:
            linhas.append("   " + " | ".join(r))
    return "\n".join(linhas)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
