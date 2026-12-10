#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Caixa de uma unidade do SEI (Controle de Processos) — visão detalhada, paginada.

Uso:
    python sei_caixa.py                                  # unidade atual, todas as páginas
    python sei_caixa.py --unidade <SUBSTR>               # troca de unidade antes de ler
    python sei_caixa.py --usuario <login>                # filtra em qualquer coluna e
                                                         # relata hits_por_coluna
    python sei_caixa.py --jsonl paginas.jsonl            # entrada para caixa_para_csv.py
    python sei_caixa.py --max-paginas 3 --json

Regras que o script já cumpre, e que quem ler isto não precisa repetir:
  - colunas são identificadas pelo TEXTO do cabeçalho (a mesma tela tem 11 colunas numa
    instalação e 14 em outra; índice fixo lê a coluna errada sem avisar);
  - o total de referência é o `<caption>` ("N registros"), não o número de `<tr>`;
  - ao fim compara linhas lidas com o caption e diz se diverge.

Ambiente: o mesmo de `sei_login.py` (SEI_URL, SEI_ORGAO, SEI_USUARIO/SEI_SENHA,
SEI_ITEM_HINT, BW_URL). Somente leitura.
"""
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sei_login as sl  # noqa: E402


def js_ev(page, expr, tentativas=4):
    """page.evaluate tolerante a navegação em curso (context destroyed)."""
    for i in range(tentativas):
        try:
            return page.evaluate(expr)
        except Exception:
            time.sleep(1 + i)
    return None


def _ir_troca(page):
    """Navega para a tela 'Unidades com Permissão' pelo href assinado do link do topo."""
    abriu = js_ev(page, """() => {
      const els = [...document.querySelectorAll('#lnkInfraUnidade')];
      const e = els.find(x => x.offsetParent !== null) || els[0];
      if (!e) return false;
      const m = (e.getAttribute('onclick') || '').match(/href='([^']+)'/);
      if (!m) { e.click(); return true; }
      location.href = m[1];
      return true;
    }""")
    if not abriu:
        return None
    try:
        page.wait_for_load_state("networkidle", timeout=30000)
    except Exception:
        pass
    time.sleep(2)
    return js_ev(page, """() => [...document.querySelectorAll('input[name=chkInfraItem]')]
        .map(r => ({id: r.id, valor: r.value, titulo: r.title}))""")


def _unidade_atual(page):
    return (js_ev(page, """() => {const e = document.getElementById('lnkInfraUnidade');
        return e ? e.innerText.trim() : '';}""") or "").strip()


def trocar_unidade(page, alvo):
    """Troca para a unidade cujo título contém `alvo`. Confirma pelo texto do topo.

    A tela de troca é reaberta a cada tentativa: o `infra_hash` e os radios daquela página
    morrem na primeira navegação, então reaproveitar o id clica em nada.
    """
    antes = _unidade_atual(page)
    for tentativa in (1, 2):
        opcoes = _ir_troca(page)
        if opcoes is None:
            return {"ok": False, "motivo": "link de unidade não encontrado", "unidade": antes}
        achou = [o for o in opcoes if alvo.lower() in (o["titulo"] or "").lower()]
        if not achou:
            return {"ok": False, "motivo": f"unidade não encontrada para '{alvo}'",
                    "unidade": antes, "unidades": [o["titulo"] for o in opcoes]}
        js_ev(page, "document.getElementById('%s').click()" % achou[0]["id"])
        limite = time.time() + 25
        while time.time() < limite:
            time.sleep(1)
            atual = _unidade_atual(page)
            if alvo.lower() in atual.lower():
                try:
                    page.wait_for_load_state("networkidle", timeout=15000)
                except Exception:
                    pass
                return {"ok": True, "unidade": atual, "escolhida": achou[0]["titulo"],
                        "antes": antes, "tentativa": tentativa}
    return {"ok": False, "motivo": "troca não confirmada pelo topo", "unidade": _unidade_atual(page),
            "escolhida": achou[0]["titulo"], "antes": antes}


JS_PAGINA = """() => {
  const t = document.getElementById('tblProcessosDetalhado');
  if (!t) return null;
  const norm = s => (s || '').replace(/\\s+/g, ' ').trim();
  const cab = t.rows.length ? [...t.rows[0].cells].map(c => norm(c.innerText)) : [];
  const n = cab.length;
  const linhas = [...t.rows].slice(1).map(r => [...r.cells].map(c => norm(c.innerText)))
                   .filter(r => r.length === n && r.some(c => c));
  const caps = [...document.querySelectorAll('caption')].map(c => norm(c.innerText));
  const prox = [...document.querySelectorAll('a')]
      .find(a => /infraAcaoPaginar\\('\\+'/.test(a.getAttribute('onclick') || ''));
  return {cab, linhas, caps, temProxima: !!prox && prox.offsetParent !== null};
}"""


def ler_pagina(page):
    return js_ev(page, JS_PAGINA, tentativas=2)


def _clicar_controle(page):
    """Clica o link 'Controle de Processos' pelo elemento (o clique do Playwright falha
    quando há mais de um link com esse texto)."""
    return js_ev(page, """() => {
      const els = [...document.querySelectorAll('a')]
        .filter(a => /controle de processos/i.test(a.innerText || ''));
      const vis = els.filter(a => a.offsetParent !== null);
      const e = vis[0] || els[0];
      if (!e) return false;
      const m = (e.getAttribute('onclick') || '').match(/href='([^']+)'/);
      if (m) { location.href = m[1]; return true; }
      e.click(); return true;
    }""")


def diagnostico(page):
    return js_ev(page, """() => ({
      url: location.href,
      titulo: document.title,
      tabelas: [...document.querySelectorAll('table')].map(t => t.id || t.className),
      captions: [...document.querySelectorAll('caption')].map(c => c.innerText.trim()),
      temControle: [...document.querySelectorAll('a')].some(a => /controle de processos/i.test(a.innerText||''))
    })""")


def abrir_controle(page):
    """Abre o Controle de Processos, força a visão detalhada e espera a tabela aparecer."""
    ultimo = None
    for tentativa in (1, 2, 3):
        if tentativa > 1:  # já estamos na página: volta pelas vias normais
            _clicar_controle(page)
        else:
            _clicar_controle(page)
        try:
            page.wait_for_load_state("networkidle", timeout=30000)
        except Exception:
            pass
        time.sleep(2)
        js_ev(page, "() => { try { trocarVisualizacao('D'); } catch (e) {} }")
        limite = time.time() + 20
        while time.time() < limite:
            dados = ler_pagina(page)
            if dados:
                return dados
            time.sleep(0.75)
        ultimo = diagnostico(page)
    return {"_falhou": True, "diagnostico": ultimo}


def total_do_caption(caps):
    """Total declarado pelo SEI no <caption> ('N registros') — mais confiável que contar <tr>."""
    for c in caps or []:
        m = re.search(r"([\d.]+)\s*registro", c or "", re.I)
        if m:
            return int(m.group(1).replace(".", ""))
    return None


def coletar(page, max_paginas=None):
    paginas, vistos, pagina = [], set(), 1
    dados = ler_pagina(page)
    if not dados:
        return paginas, {"erro": "tblProcessosDetalhado ausente (visão detalhada não abriu)"}
    while dados and pagina <= (max_paginas or 999):
        paginas.append({"pagina": pagina, "cab": dados["cab"], "rows": dados["linhas"]})
        if not dados["temProxima"]:
            break
        antes = [r[2] if len(r) > 2 else "" for r in dados["linhas"][:3]]
        page.evaluate("() => { try { infraAcaoPaginar('+', 0, 'Infra', null); } catch (e) {} }")
        limite = time.time() + 25
        while time.time() < limite:
            time.sleep(0.5)
            novo = ler_pagina(page)
            if not novo:
                break
            agora = [r[2] if len(r) > 2 else "" for r in novo["linhas"][:3]]
            if agora != antes and agora:
                dados = novo
                break
        else:
            break  # não avançou: última página ou erro de JS anterior
        if not dados:
            break
        pagina += 1
    return paginas, {"paginas": len(paginas), "total_caption": total_do_caption(dados and dados["caps"])}


def main(argv):
    if not os.environ.get("SEI_URL"):
        print("defina SEI_URL", file=sys.stderr)
        return 2
    def arg(nome, padrao=""):
        """Valor seguinte a `nome` na linha de comando (ou `padrao`)."""
        if nome in argv[:-1]:
            return argv[argv.index(nome) + 1]
        return padrao

    unidade, usuario = arg("--unidade"), arg("--usuario")
    max_paginas = int(arg("--max-paginas", "0") or 0) or None

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("falta playwright: pip install -r requirements.txt && python -m playwright install chromium",
              file=sys.stderr)
        return 4

    with sync_playwright() as p:
        browser, page = sl.abrir_navegador(p, headless="--headed" not in argv)
        try:
            log = sl.logar(page, orgao=os.environ.get("SEI_ORGAO"))
            if not log.get("ok"):
                print(json.dumps({"login": log}, ensure_ascii=False, indent=1))
                return 3
            info_unidade = {"unidade": log.get("unidade")}
            if unidade:
                info_unidade = trocar_unidade(page, unidade)
                if not info_unidade.get("ok"):
                    print(json.dumps({"troca": info_unidade}, ensure_ascii=False, indent=1))
                    return 5
            dados = abrir_controle(page)
            if isinstance(dados, dict) and dados.get("_falhou"):
                print(json.dumps({"erro": "tblProcessosDetalhado nao apareceu",
                                  "unidade": info_unidade.get("unidade"),
                                  "diagnostico": dados.get("diagnostico")},
                                 ensure_ascii=False, indent=1))
                return 6
            paginas, meta = coletar(page, max_paginas)
        finally:
            browser.close()

    linhas = [l for pg in paginas for l in pg["rows"]]
    cab = paginas[0]["cab"] if paginas else []
    lidas = len(linhas)
    total = meta.get("total_caption")
    resultado = {"unidade": info_unidade.get("unidade"), "cabecalho": cab,
                 "paginas": meta.get("paginas"), "linhas_lidas": lidas,
                 "total_caption": total,
                 "diverge": (total is not None and total != lidas),
                 "linhas": linhas}

    if usuario:
        idx = {h: i for i, h in enumerate(cab)}
        hits, por_coluna = [], {}
        for l in linhas:
            casou = False
            for h, i in idx.items():
                if i < len(l) and usuario.lower() in l[i].lower():
                    por_coluna[h] = por_coluna.get(h, 0) + 1
                    casou = True
            if casou:
                hits.append(l)
        resultado.update({"usuario_filtro": usuario, "hits": len(hits),
                          "hits_por_coluna": por_coluna, "linhas_usuario": hits})

    destino = arg("--jsonl")
    if destino:
        with open(destino, "w", encoding="utf-8") as f:
            for pg in paginas:
                f.write(json.dumps(pg, ensure_ascii=False) + "\n")
        resultado["jsonl"] = os.path.abspath(destino)
    if "--json" in argv:
        print(json.dumps(resultado, ensure_ascii=False, indent=1))
        return 0

    print(f"unidade: {resultado['unidade']} | cabeçalho: {len(cab)} colunas")
    print(f"páginas: {resultado['paginas']} | linhas lidas: {lidas} | caption: {total}"
          + ("  <<< DIVERGE" if resultado["diverge"] else ""))
    if usuario:
        print(f"filtro '{usuario}': {resultado['hits']} linhas | por coluna: {resultado['hits_por_coluna']}")
    for l in (resultado.get("linhas_usuario") or linhas)[:40]:
        print("   " + " | ".join(l))
    if lidas > 40 and not usuario:
        print(f"   … mais {lidas - 40} linhas (use --json ou --jsonl para o conjunto completo)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
