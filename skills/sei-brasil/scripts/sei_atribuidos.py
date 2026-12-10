#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Lista os processos atribuídos ao usuário logado, em todas as unidades dele.

Usa o filtro nativo do SEI (`Ver processos atribuídos a mim` → `tipo_filtro=`), na
visão detalhada, e percorre a `Lista de Unidades com Permissão` relendo a tela de
troca a cada iteração — os radios e o `infra_hash` dela não sobrevivem a uma navegação.

Uso:
    python sei_atribuidos.py                 # resumo legível
    python sei_atribuidos.py --com-data      # inclui data da última modificação
    python sei_atribuidos.py --json          # JSON (uma entrada por designação)
    python sei_atribuidos.py --jsonl saida.jsonl

Ambiente: o mesmo de `sei_login.py` (SEI_URL, SEI_ORGAO, SEI_USUARIO/SEI_SENHA,
SEI_ITEM_HINT, BW_URL).

Só leitura: não tramita, não atribui, não assina nada.
"""
import json
import os
import re
import sys
import time
def dorme(segundos):
    """Espera fixa calibrável: SEI_ESPERA_FACTOR escala as pausas (padrão 0.3, medido).

    As pausas existem porque o SEI renderiza por ajax; o fator permite medir o mínimo
    seguro por unidade em vez de chutar. Ver references/desempenho.md.
    """
    f = float(os.environ.get("SEI_ESPERA_FACTOR", "0.3") or 0.3)
    time.sleep(segundos * f)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sei_login as sl  # noqa: E402


def clique_texto(page, texto, exato=True, timeout=15):
    """Clica no primeiro <a> cujo texto casa (o SEI usa onclick, não href)."""
    ok = page.evaluate("""(d) => {
      const t = d.t, exato = d.exato;
      const a = [...document.querySelectorAll('a')].find(x => {
        const s = (x.innerText || '').replace(/\\s+/g, ' ').trim();
        return exato ? s === t : s.indexOf(t) >= 0;
      });
      if (!a) return false;
      a.click(); return true;
    }""", {"t": texto, "exato": exato})
    if ok:
        dorme(2)
        try:
            page.wait_for_load_state("networkidle", timeout=timeout * 1000)
        except Exception:
            pass
    return ok


def abrir_troca(page):
    """Navega para 'Trocar Unidade' pela própria URL assinada do link (nunca montada à mão).

    `#lnkInfraUnidade` aparece DUPLICADO no DOM (barra fixa e barra responsiva) e o
    `page.click` do Playwright trava no primeiro, invisível: use o href do `onclick`.
    """
    abriu = page.evaluate("""() => {
      const els = [...document.querySelectorAll('#lnkInfraUnidade')];
      const e = els.find(x => x.offsetParent !== null) || els[0];
      if (!e) return false;
      const m = (e.getAttribute('onclick') || '').match(/href='([^']+)'/);
      if (!m) { e.click(); return true; }
      location.href = m[1];
      return true;
    }""")
    if not abriu:
        return False
    try:
        page.wait_for_load_state("networkidle", timeout=30000)
    except Exception:
        pass
    dorme(2)
    return bool(page.query_selector("input[name=chkInfraItem]"))


def unidades(page):
    """Abre 'Trocar Unidade' e devolve [{id, valor, titulo}]."""
    abrir_troca(page)
    return page.evaluate("""() => [...document.querySelectorAll('input[name=chkInfraItem]')]
        .map(r => ({id: r.id, valor: r.value, titulo: r.title}))""")


def ir_para_troca(page):
    """Volta à tela de troca de unidade (o hash muda a cada página)."""
    if page.query_selector("input[name=chkInfraItem]"):
        return True
    clique_texto(page, "Controle de Processos")
    return False


def ler_detalhada(page):
    """Cabeçalho + linhas da visão detalhada; devolve (cabecalho, linhas, hrefs)."""
    dados = page.evaluate("""() => {
      const t = document.getElementById('tblProcessosDetalhado');
      if (!t) return null;
      const norm = s => (s || '').replace(/\\s+/g, ' ').trim();
      const cab = [...t.rows[0].cells].map(c => norm(c.innerText));
      const n = cab.length;
      const linhas = [];
      const hrefs = [];
      for (const r of [...t.rows].slice(1)) {
        const cells = [...r.cells];
        if (cells.length !== n) continue;
        linhas.push(cells.map(c => norm(c.innerText)));
        const a = r.querySelector('a[href*="procedimento_trabalhar"]');
        hrefs.push(a ? new URL(a.getAttribute('href'), location.href).href : null);
      }
      return {cab, linhas, hrefs};
    }""")
    return (dados or {}).get("cab"), (dados or {}).get("linhas"), (dados or {}).get("hrefs")


def ultima_modificacao(page, href):
    """Abre o processo na página atual e lê a data/hora mais recente do histórico."""
    if not href:
        return ""
    try:
        page.goto(href, wait_until="domcontentloaded", timeout=25000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        dorme(1.5)
        clicou = False
        for fr in [page.main_frame] + list(page.frames):
            try:
                ok = fr.evaluate("""() => {
                  const el = document.querySelector('a[href*="procedimento_consultar_historico"], img[title*="Consultar Andamento"], a[title*="Consultar Andamento"]');
                  if (!el) return false;
                  const a = el.tagName === 'A' ? el : el.closest('a');
                  if (a) { a.click(); return true; }
                  el.click(); return true;
                }""")
                if ok:
                    clicou = True
                    break
            except Exception:
                continue
        if not clicou:
            return ""
        dorme(2)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:
            pass
        for fr in [page.main_frame] + list(page.frames):
            try:
                data = fr.evaluate("""() => {
                  const t = document.getElementById('tblHistorico');
                  if (!t || t.rows.length < 2) return '';
                  return (t.rows[1].cells[0]?.innerText || '').replace(/\\s+/g, ' ').trim();
                }""")
                if data:
                    return data
            except Exception:
                continue
        return ""
    except Exception:
        return ""


def mapear(cab, linha):
    """Converte a linha em dict pelo TEXTO do cabeçalho (índice fixo quebra por instalação)."""
    d = {}
    for i, h in enumerate(cab):
        h = (h or "").replace("\xa0", " ").strip()
        if not h or h in d:
            continue
        d[h] = linha[i]
    if not d.get("Processo") and len(linha) > 2:
        d["Processo"] = linha[2]
    if not d.get("Atribuição") and len(linha) > 3:
        d["Atribuição"] = linha[3]
    return d


def coletar(page, com_data=False):
    """Percorre as unidades e devolve [{unidade, processo, ...}]."""
    registro = []
    cache_data = {}
    lista = unidades(page)
    if not lista:
        return registro, {"erro": "lista de unidades vazia"}
    for u in lista:
        if not ir_para_troca(page):
            abrir_troca(page)
        atual = page.evaluate("""() => {
          const r = [...document.querySelectorAll('input[name=chkInfraItem]')]
                     .find(x => x.value === %s);
          return r ? r.id : null;
        }""" % json.dumps(u["valor"]))
        if not atual:
            continue
        page.evaluate("document.getElementById('%s').click()" % atual)
        dorme(6)
        try:
            page.wait_for_load_state("networkidle", timeout=20000)
        except Exception:
            pass
        unidade = (page.inner_text("#lnkInfraUnidade") or "").strip() or u["titulo"]

        clique_texto(page, "Controle de Processos")
        teve_link = clique_texto(page, "Ver processos atribuídos a mim", exato=False)
        dorme(4)
        # visão detalhada é função da página (mundo principal do frame)
        page.evaluate("() => { try { trocarVisualizacao('D'); } catch (e) {} }")
        dorme(5)
        cab, linhas, hrefs = ler_detalhada(page)
        if cab is None:
            page.wait_for_load_state("networkidle", timeout=20000)
            dorme(6)
            cab, linhas, hrefs = ler_detalhada(page)
        if cab is None:
            registro.append({"unidade": unidade, "vazio": True, "link_filtro": teve_link,
                             "captions": page.evaluate("[...document.querySelectorAll('caption')].map(c=>c.innerText.trim())")})
            continue
        for idx, linha in enumerate(linhas or []):
            item = mapear(cab, linha)
            item["unidade"] = unidade
            if com_data:
                proc = item.get("Processo", "")
                if proc not in cache_data:
                    href = hrefs[idx] if hrefs and idx < len(hrefs) else None
                    cache_data[proc] = ultima_modificacao(page, href)
                item["Última Modificação"] = cache_data[proc]
            registro.append(item)
    return registro, {"unidades": [u["titulo"] for u in lista]}


def main(argv):
    if not os.environ.get("SEI_URL"):
        print("defina SEI_URL", file=sys.stderr)
        return 2
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser, page = sl.abrir_navegador(p, headless="--headed" not in argv)
        try:
            log = sl.logar(page, orgao=os.environ.get("SEI_ORGAO"))
            if not log.get("ok"):
                print(json.dumps({"login": log}, ensure_ascii=False, indent=1))
                return 3
            registro, meta = coletar(page, com_data="--com-data" in argv)
        finally:
            browser.close()

    if "--jsonl" in argv:
        destino = argv[argv.index("--jsonl") + 1]
        with open(destino, "w", encoding="utf-8") as f:
            for r in registro:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if "--json" in argv:
        print(json.dumps({"login": log.get("unidade"), "meta": meta, "registros": registro},
                         ensure_ascii=False, indent=1))
        return 0

    processos = [r for r in registro if r.get("Processo")]
    distintos = {r["Processo"] for r in processos}
    vazias = [r["unidade"] for r in registro if r.get("vazio")]
    print(f"{len(processos)} designações, {len(distintos)} processos distintos")
    for r in processos:
        extra = f" | {r.get('Última Modificação', '')}" if "--com-data" in argv else ""
        print(f"  {r.get('Processo')} | {r.get('unidade')} | {r.get('Tipo', '')} | "
              f"{r.get('Especificação', '')} | {r.get('Marcadores', '')}{extra}")
    for v in vazias:
        print(f"  (nenhum atribuído em {v})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
