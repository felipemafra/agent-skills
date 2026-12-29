"""Captura o `code` do OAuth Google por loopback, sem copiar da barra de endereço.

Uso (depois de rodar `setup.py --auth-url` UMA vez, que cria o pending):

    python scripts/oauth_loopback.py                     # porta 8899, abre o Firefox, espera 15 min
    python scripts/oauth_loopback.py --port 8912 --timeout 1800
    python scripts/oauth_loopback.py --no-browser        # imprime a URL e você abre na mão

Saída: imprime a URL, grava o `code` em $HERMES_HOME/cache/scratch/oauth_code.json e no fim do
stdout emite a linha `CODE_FILE=<caminho>`. Complete a autorização com:

    python scripts/setup.py --auth-code "<code>"
    python scripts/setup.py --check          # tem de dizer AUTHENTICATED

Por que existe: o redirect padrão `http://localhost:1` é porta bloqueada no Firefox ("Esse endereço
tem restrição") e o `code` fica truncado na tela. Como o client é do tipo *Desktop*, qualquer porta
de loopback é aceita — trocar o `redirect_uri` do pending não invalida o PKCE, desde que o mesmo
valor seja usado na URL e no `--auth-code` (setup.py lê do pending, então casa sozinho).

Não rode `setup.py --auth-url` de novo depois de abrir a URL: isso sobrescreve o `code_verifier` e
invalida a aba que o usuário já está vendo.
"""
import argparse
import ast
import base64
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BROWSERS = [
    r"C:\Program Files\Mozilla Firefox\firefox.exe",
    r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
]


def hermes_home():
    hh = os.environ.get("HERMES_HOME")
    if not hh:
        local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        hh = os.path.join(local, "hermes")
        if not os.path.isdir(hh):
            hh = os.path.join(os.path.expanduser("~"), ".hermes")
    return hh


def scopes_from_setup():
    """Extrai a lista SCOPES de setup.py sem importar (import executaria main)."""
    path = os.path.join(HERE, "setup.py")
    try:
        tree = ast.parse(open(path, encoding="utf-8").read())
    except OSError:
        return None
    for node in tree.body:
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        for t in targets:
            if isinstance(t, ast.Name) and t.id == "SCOPES":
                try:
                    val = ast.literal_eval(node.value)
                except Exception:
                    return None
                if isinstance(val, list):
                    return [str(s) for s in val]
    return None


def scopes_from_token(hh):
    p = os.path.join(hh, "google_token.json")
    try:
        return json.load(open(p, encoding="utf-8")).get("scopes")
    except (OSError, ValueError):
        return None


def port_free(port):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8899)
    ap.add_argument("--timeout", type=int, default=900, help="segundos de espera pelo consentimento")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--browser", default=None, help="executável do navegador a abrir")
    a = ap.parse_args()

    hh = hermes_home()
    pending_path = os.path.join(hh, "google_oauth_pending.json")
    cs_path = os.path.join(hh, "google_client_secret.json")
    scratch = os.path.join(hh, "cache", "scratch")
    os.makedirs(scratch, exist_ok=True)
    out = os.path.join(scratch, "oauth_code.json")

    if not os.path.exists(pending_path):
        sys.exit(f"sem {pending_path}: rode `setup.py --auth-url` uma vez e repita")
    if not os.path.exists(cs_path):
        sys.exit(f"sem {cs_path}: rode `setup.py --client-secret <arquivo>` primeiro")
    if not port_free(a.port):
        sys.exit(f"porta {a.port} ocupada — escolha outra com --port (redirect sem servidor perde o code)")

    pending = json.load(open(pending_path, encoding="utf-8"))
    redirect_uri = f"http://127.0.0.1:{a.port}"
    pending["redirect_uri"] = redirect_uri
    json.dump(pending, open(pending_path, "w", encoding="utf-8"), indent=2)

    cs = json.load(open(cs_path, encoding="utf-8"))
    blk = cs.get("installed") or cs.get("web") or cs
    client_id = blk["client_id"]
    client_secret = blk.get("client_secret", "")

    scopes = scopes_from_setup() or scopes_from_token(hh)
    if not scopes:
        sys.exit("não achei SCOPES em setup.py nem em google_token.json — passe a lista à mão")
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(pending["code_verifier"].encode()).digest()).decode().rstrip("=")

    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": " ".join(scopes),
        "state": pending["state"],
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "access_type": "offline",
        "prompt": "consent",
    }
    url = "https://accounts.google.com/o/oauth2/auth?" + urllib.parse.urlencode(params)

    got = threading.Event()

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            js = {
                "code": (q.get("code") or [""])[0],
                "state": (q.get("state") or [""])[0],
                "error": (q.get("error") or [""])[0],
                "at": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            json.dump(js, open(out, "w", encoding="utf-8"))
            print(f"[loopback] code recebido len={len(js['code'])} erro={js['error'] or '-'}", flush=True)
            body = ("<h2>Autorização recebida. Pode fechar esta aba.</h2>" if js["code"]
                    else "<h2>Sem code no retorno; veja o log.</h2>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))
            got.set()

        def log_message(self, *args):
            pass

    if os.path.exists(out):
        os.remove(out)
    srv = HTTPServer(("127.0.0.1", a.port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(url, flush=True)

    if not a.no_browser:
        exe = a.browser or next((p for p in DEFAULT_BROWSERS if os.path.exists(p)), None)
        if exe:
            subprocess.Popen([exe, "-new-tab", url])
        else:
            print("[loopback] navegador não encontrado; abra a URL acima manualmente", flush=True)

    if not got.wait(a.timeout):
        print("[loopback] timeout sem consentimento; o pending continua válido", flush=True)
    srv.shutdown()
    if os.path.exists(out):
        print("CODE_FILE=" + out, flush=True)
        js = json.load(open(out, encoding="utf-8"))
        if js.get("code"):
            print('Agora: setup.py --auth-code "%s"' % js["code"], flush=True)
    if client_secret and not client_secret.strip():
        print("[loopback] client_secret vazio — client provavelmente é público/PKCE", flush=True)


if __name__ == "__main__":
    main()
