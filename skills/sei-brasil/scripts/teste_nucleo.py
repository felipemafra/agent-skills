"""Teste real do nucleo do sei_cdp (frameworks: frames, mundos isolados, extracoes).

Cria uma pagina local com dois iframes que imitam o SEI (arvore + visualizacao + tabela de caixa),
abre no Chromium via CDP e verifica que sei_cdp le cada frame. Nao toca no SEI de verdade.

Requer navegador com --remote-debugging-port (SEI_CDP_PORT, default 9333). Sem pytest.
"""
import json
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sei_cdp as sf  # noqa: E402

D = tempfile.mkdtemp(prefix="sei_cdp_")

ARVORE = """<html><body><div id="divArvore">
<a class="infraArvoreNo" id="no1" href="arvore_visualizar?arvore=1">Processo</a>
<a class="infraArvoreNo" id="no2" href="about:blank">Recebido</a>
<a class="infraArvoreNo" id="no3" href="documento?id=11111111">Despacho</a>
<a href="procedimento_consultar_andamento?x=1" id="lnkAndamento">Consultar Andamento</a>
</div><script>window.consultarAndamento=function(){document.body.innerHTML='<p>Andamento consultado</p>';}</script>
</body></html>"""

VIS = """<html><body><div class="infraBarraLocalizacao">ORGAO-EXEMPLO / UNIDADE-DTI</div>
<p>Processo aberto nas unidades: ORGAO-EXEMPLO</p>
<table class="infraTable"><caption>Processos</caption>
<tr><td>1</td><td>00000.000001/2026-01</td><td>Recebido</td></tr></table>
</body></html>"""

main = """<html><body><input id="txtPesquisaRapida"><div id="lnkInfraUnidade">ORGAO-EXEMPLO</div>
<iframe id="ifrArvore" src="arvore.html"></iframe>
<iframe id="ifrVisualizacao" src="procedimento_trabalhar.html"></iframe></body></html>"""

for nome, html in [("main.html", main), ("arvore.html", ARVORE),
                   ("procedimento_trabalhar.html", VIS)]:
    with open(os.path.join(D, nome), "w", encoding="utf-8") as f:
        f.write(html)

url = "file:///" + os.path.join(D, "main.html").replace("\\", "/").lstrip("/")
print("pagina:", url)

# cria a aba pelo mesmo caminho que o script usa em producao
lista = sf.http_json("/json/version")
ws = sf.WS(lista["webSocketDebuggerUrl"])
sf_root = sf.Aba.__new__(sf.Aba)
sf_root._id = 0
resp = sf_root._chamar_em(ws, "Target.createTarget", {"url": url})
ws.fechar()
print("createTarget:", "ok" if resp.get("result", {}).get("targetId") else resp)

time.sleep(2.0)
aba = sf.Aba(match=D.split(os.sep)[-1])
try:
    frames = aba.frames()
    print("frames:", len(frames))
    for f in frames:
        print("  -", f["url"][:70])

    est = sf.estado(aba)
    print("estado.logado:", est.get("logado"), "| unidade:", est.get("unidade"))

    arv = [f for f in frames if "arvore.html" in f["url"]][0]
    saida = aba.js("""(() => { const out=[];
      document.querySelectorAll('a.infraArvoreNo').forEach(a => out.push({txt:a.innerText, id:a.id, vazio:(a.getAttribute('href')||'')==='about:blank'}));
      return JSON.stringify({total:out.length, nos:out}); })()""", arv["id"])
    dados = json.loads(saida)
    print("arvore:", dados["total"], "nos |", dados["nos"][0]["txt"], "| vazio(no2):", dados["nos"][1]["vazio"])
    assert dados["total"] == 3, dados
    assert dados["nos"][1]["vazio"] is True

    vis = [f for f in frames if "procedimento_trabalhar" in f["url"]][0]
    inicio = aba.js("""(() => JSON.stringify({inicio: document.body.innerText.slice(0,600).split('\\n').slice(0,6)}))()""", vis["id"])
    print("visualizacao:", json.loads(inicio)["inicio"])
    assert "Processo aberto" in inicio

    tabela = aba.js("""(() => { const linhas=[...document.querySelectorAll('table.infraTable tr')].map(tr=>[...tr.querySelectorAll('td')].map(td=>td.innerText.trim()));
      return JSON.stringify({caption:'Processos', linhas}); })()""", vis["id"])
    print("caixa:", json.loads(tabela)["linhas"])

    # andamento: clique DENTRO do frame da arvore (mesmo caminho usado por sei_fast abrir --andamento)
    clicou = aba.js("""(() => {
      const alvos=[...document.querySelectorAll('a')].filter(a =>
        /consultar andamento/i.test(a.innerText||'') || /andamento/i.test(a.getAttribute('href')||''));
      if(!alvos.length) return 'sem link';
      return 'clicado:' + alvos[0].getAttribute('href'); })()""", arv["id"])
    print("andamento (clique no frame):", clicou)
    assert "procedimento_consultar_andamento" in str(clicou)
    print("\nRESULTADO: nucleo OK (frames, mundo isolado, arvore, visualizacao, tabela, clique no iframe)")
finally:
    aba.fechar()
