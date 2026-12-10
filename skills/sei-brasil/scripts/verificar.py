#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Diz, item por item, o que falta para consultar o SEI neste ambiente.

    python verificar.py          # tabela legível
    python verificar.py --json   # para automação/CI

Exit 0 = pode rodar `sei_login.py tela`; exit 1 = falta algo (a lista diz o quê).
Não autentica, não lê credencial, não imprime senha.
"""
import json
import os
import shutil
import socket
import sys
import urllib.request

ITENS = []


def add(nome, ok, detalhe, como_resolver=""):
    ITENS.append({"item": nome, "ok": bool(ok), "detalhe": detalhe, "resolver": como_resolver})


def checar_python():
    v = sys.version_info
    add("python>=3.9", v >= (3, 9), f"{v.major}.{v.minor}.{v.micro}",
        "instale Python 3.9+ (testado em 3.13/3.14)")


def checar_playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        add("playwright", False, "módulo ausente",
            "pip install -r requirements.txt")
        add("chromium (playwright)", False, "não verificável sem playwright",
            "python -m playwright install chromium")
        return
    add("playwright", True, "importa OK", "")
    try:
        with sync_playwright() as p:
            exe = p.chromium.executable_path
        existe = bool(exe) and os.path.exists(exe)
        add("chromium (playwright)", existe, exe or "sem caminho",
            "python -m playwright install chromium")
    except Exception as e:  # navegador não baixado, versão incompatível
        add("chromium (playwright)", False, f"{type(e).__name__}: {str(e)[:90]}",
            "python -m playwright install chromium")


def checar_env():
    url = os.environ.get("SEI_URL", "")
    add("SEI_URL", bool(url), url or "não definido",
        "export SEI_URL=https://<host-do-sei>")
    orgao = os.environ.get("SEI_ORGAO", "")
    add("SEI_ORGAO", bool(orgao), orgao or "não definido (só é obrigatório se o "
        "seletor de órgão existir)", "export SEI_ORGAO=<sigla do órgão>")


def checar_credencial():
    if os.environ.get("SEI_USUARIO") and os.environ.get("SEI_SENHA"):
        add("credencial", True, "por SEI_USUARIO/SEI_SENHA", "")
        return
    bw = (os.environ.get("BW_URL") or os.environ.get("HERMES_BW_URL")
          or "http://localhost:8087")
    try:
        with urllib.request.urlopen(bw.rstrip("/") + "/status", timeout=4) as r:
            dados = json.loads(r.read().decode())
        tpl = (dados.get("data") or {}).get("template") or {}
        estado = tpl.get("status") or dados.get("status") or "desconhecido"
        add("credencial", estado == "unlocked",
            f"cofre em {bw}: {estado}"
            + (f" (usuário {tpl.get('userEmail')})" if tpl.get("userEmail") else ""),
            "bw unlock && BW_SESSION=... bw serve   (ou use SEI_USUARIO/SEI_SENHA)")
    except Exception:
        add("credencial", False, f"sem SEI_USUARIO/SEI_SENHA e cofre inacessível em {bw}",
            "suba `bw serve` em " + bw + " com o item do SEI, ou defina SEI_USUARIO/SEI_SENHA")


def _classe_ip(ip):
    if ip.startswith(("10.", "192.168.", "127.")) or ip.startswith("172.16.") or \
       any(ip.startswith(f"172.{n}.") for n in range(17, 32)):
        return "privado (split-DNS interno)"
    return "público"


def checar_rede(url):
    if not url:
        add("rede até o SEI", False, "SEI_URL vazio", "")
        return
    host = url.split("//")[-1].split("/")[0].split(":")[0]
    try:
        ip = socket.gethostbyname(host)
        alvo = f"{host} -> {ip} [{_classe_ip(ip)}]"
    except Exception:
        alvo = f"{host} -> DNS não resolveu"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "verificar/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            corpo = r.read()
        add("rede até o SEI", r.status == 200,
            f"HTTP {r.status}, {len(corpo)} bytes, {alvo}",
            "se falhar: proxy/DNS do local bloqueando (o SEI é acessível pela internet)")
    except Exception as e:
        add("rede até o SEI", False, f"{type(e).__name__}: {str(e)[:90]} | {alvo}",
            "verifique proxy/DNS do local; o SEI é acessível pela internet, sem VPN")


def checar_opcionais():
    tem = shutil.which("pdftotext")
    add("pdftotext (opcional)", True if tem else True,
        tem or "ausente — só afeta anonimização de PDF", "instale poppler se for ler PDF")


def main():
    checar_python()
    checar_playwright()
    checar_env()
    checar_credencial()
    checar_rede(os.environ.get("SEI_URL", ""))
    checar_opcionais()

    pronto = all(i["ok"] for i in ITENS if i["item"] != "pdftotext (opcional)")
    if "--json" in sys.argv:
        print(json.dumps({"pronto": pronto, "itens": ITENS}, ensure_ascii=False, indent=1))
        return 0 if pronto else 1

    print(f"{'OK ' if 0 else ''}ambiente: {sys.platform} / python {sys.version.split()[0]}")
    for i in ITENS:
        marca = "OK  " if i["ok"] else "FALTA"
        print(f"[{marca}] {i['item']}: {i['detalhe']}")
        if not i["ok"] and i["resolver"]:
            print(f"         -> {i['resolver']}")
    print()
    if pronto:
        print("pronto: rode `python sei_login.py tela` e depois `python sei_caixa.py`")
    else:
        print("falta item acima; nada foi executado contra o SEI")
    return 0 if pronto else 1


if __name__ == "__main__":
    sys.exit(main())
