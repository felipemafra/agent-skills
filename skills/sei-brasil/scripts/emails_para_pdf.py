# -*- coding: utf-8 -*-
"""Consolida trocas de e-mail de um projeto num HTML pronto para virar PDF e ser juntado ao SEI.

Uso (Windows, com Outlook desktop aberto na caixa do usuario):

  python emails_para_pdf.py --desde 21/09/2026 --assunto termos.txt \
      --termos "os 24,os24,telecom,projeto basico,backbone" \
      --excluir "nota fiscal,nfcom,faturamento,reajuste" \
      --titulo "OS 24/2026 - Projeto Basico de Telecomunicacoes" \
      --processo "NNNNN.NNNNNN/AAAA-NN" --objeto "..." --contratada "..." \
      --interessado "..." --assunto-processo "..." \
      --saida "C:/.../trocas.html"

Revisao (`_revN`) por chegada de mensagem nova: rode DE NOVO este script com o recorte ampliado,
incluindo os mesmos `--processo/--objeto/...` â€” nao edite o HTML a mao nem troque o layout da capa,
que e o que o usuario ja validou.

- layout validado: tabela de identificacao com as seis linhas + sumario NÂº/Data/Assunto/Anexos
  (nomes de arquivo; repetidos agrupados como `image.png (15)`), filete horizontal, sem grade.

Depois, o PDF (uma sessao de browser so para isto, nunca a aba do SEI):

  browser_exec(session='pdf', code='''
  import base64, time
  goto_url("file:///<caminho do html>"); wait_for_load(); time.sleep(2)
  r = cdp("Page.printToPDF", printBackground=True, paperWidth=8.27, paperHeight=11.69,
          marginTop=0.6, marginBottom=0.6, marginLeft=0.55, marginRight=0.55)
  open("<saida>.pdf","wb").write(base64.b64decode(r["data"]))
  ''')

Conferir com `pdfinfo <saida>.pdf` (Pages) e `pdftoppm -png -r 100 -f 1 -l 1` + visao antes
de entregar. Renomear/realocar: cwd do processo e o lugar do arquivo.

Criterios que o usuario cobra (decidir, nao perguntar):
- recorte por MARCO (ex.: data de recebimento da revisao que originou a instrucao), nao por assunto solto;
- nota fiscal, autorizacao de faturamento, medicao e reajuste pertencem ao processo de CONTRATO,
  nao ao de licitacao: ficam fora, e o criterio vai escrito na entrega;
- a mesma mensagem existe em varias caixas (usuario + caixa compartilhada): deduplicar por
  assunto normalizado + minuto;
- um e-mail por secao, com Data/De/Para/Cc/Assunto/Anexos/Caixa e o corpo integral. O corpo deve sair
  do HTMLBody sanitizado (tabelas do e-mail como tabelas, imagens cid: em arquivo), nao do Body em
  <pre>: ver references/emails-em-pdf-fidelidade.md. O <pre> daqui e fallback de conferencia, nao
  comprovante fiel.
"""
import argparse
import html
import os
import sys
import unicodedata
from datetime import datetime

import win32com.client


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def coletar(stores_alvo, desde, termos, excluir):
    out = win32com.client.Dispatch("Outlook.Application")
    ns = out.GetNamespace("MAPI")
    msgs = []
    for s in ns.Stores:
        if stores_alvo and not any(a.lower() in s.DisplayName.lower() for a in stores_alvo):
            continue
        pilha = [s.GetRootFolder()]
        while pilha:
            f = pilha.pop()
            try:
                pilha.extend(list(f.Folders))
                if f.Name not in ("Caixa de Entrada", "Itens Enviados", "Sent Items", "Arquivo Morto"):
                    continue
                itens = f.Items
                itens.Sort("[ReceivedTime]", True)
                for it in itens:
                    if it.Class != 43:  # olMail
                        continue
                    quando = it.ReceivedTime or it.SentOn
                    if quando.replace(tzinfo=None) < desde:
                        continue
                    anexos = [a.FileName for a in it.Attachments]
                    blob = norm((it.Subject or "") + " " + " ".join(anexos))
                    if excluir and any(norm(x) in blob for x in excluir):
                        continue
                    if termos and not any(norm(t) in blob for t in termos):
                        continue
                    enviado_box = f.Name in ("Itens Enviados", "Sent Items")
                    nome_de = (it.SenderName or "").lower()
                    try:
                        de_email = it.SenderEmailAddress or ""
                    except Exception:
                        de_email = ""
                    # DN do Exchange nao e endereco; conta "enviar como" nao e a caixa do usuario
                    if "unidade de projetos e obras" in nome_de and enviado_box:
                        de_email = "remetente@orgao.gov.br"
                    elif not de_email or "@" not in de_email:
                        de_email = ""
                    # it.To vem vazio em mensagem de caixa compartilhada (Exchange sÃ³ preenche
                    # Recipients); sem isso o quadro "Para" sai em branco e o comprovante nÃ£o prova
                    # a quem foi enviado.
                    dests, copias = [], []
                    try:
                        for r in it.Recipients:
                            end = ""
                            try:
                                end = r.PropertyAccessor.GetProperty(
                                    "http://schemas.microsoft.com/mapi/proptag/0x39FE001E") or ""
                            except Exception:
                                pass
                            if not end or "@" not in end:
                                try:
                                    end = r.AddressEntry.GetExchangeUser().PrimarySmtpAddress or ""
                                except Exception:
                                    end = getattr(r, "Address", "") or ""
                            nome = (r.Name or "").strip("'")
                            txt = f"{nome} <{end}>" if end and "@" in end and end != nome else (nome or end)
                            # Type: 1=To, 2=Cc, 3=Bcc. Nesta instalaÃ§Ã£o o envio pela caixa
                            # compartilhada grava os destinatÃ¡rios como 3 (Bcc) e deixa `To` vazio;
                            # tratÃ¡-los como cÃ³pia oculta esconderia a quem a cotaÃ§Ã£o foi pedida.
                            (copias if r.Type == 2 else dests).append(txt)
                    except Exception:
                        pass
                    para = it.To or "; ".join(dests)
                    cc = it.CC or "; ".join(copias)
                    msgs.append({
                        "quando": quando, "de": it.SenderName or "", "de_email": de_email,
                        "para": para, "cc": cc, "assunto": it.Subject or "",
                        "anexos": anexos, "corpo": it.Body or "",
                        "pasta": f.Name, "store": s.DisplayName, "enviado": enviado_box,
                    })
            except Exception:
                continue
    vistos, unicos = set(), []
    for m in sorted(msgs, key=lambda x: x["quando"]):
        chave = (norm(m["assunto"])[:80], m["quando"].strftime("%d%m%Y%H%M"))
        if chave in vistos:
            continue
        vistos.add(chave)
        unicos.append(m)
    return unicos


def montar(msgs, titulo, subtitulo, ident=None):
    ident = ident or {}

    def bloco(m, i, total):
        tipo = "E-mail enviado" if m["enviado"] else "E-mail recebido"
        anexos = "<br>".join(html.escape(a) for a in m["anexos"]) or "&mdash;"
        corpo = html.escape(m["corpo"]).replace("\r\n", "\n")
        return f"""<section class="mail"><div class="tag">{i:02d}/{total:02d} &middot; {tipo}</div>
<table class="hdr">
<tr><th>Data</th><td>{m['quando']:%d/%m/%Y %H:%M}</td></tr>
<tr><th>De</th><td>{html.escape(m['de'])}{' &lt;' + html.escape(m['de_email']) + '&gt;' if m['de_email'] else ''}</td></tr>
<tr><th>Para</th><td>{html.escape(m['para'])}</td></tr>
<tr><th>Cc</th><td>{html.escape(m['cc']) or '&mdash;'}</td></tr>
<tr><th>Assunto</th><td><b>{html.escape(m['assunto'])}</b></td></tr>
<tr><th>Anexos</th><td>{anexos}</td></tr>
<tr><th>Caixa</th><td>{html.escape(m['store'])} / {html.escape(m['pasta'])}</td></tr>
</table><pre class="corpo">{corpo.strip()}</pre></section>"""

    def ax(nomes):
        # imagem inline do Outlook vem toda como "image.png": agrupar em "image.png (15)" evita
        # linha gigante no sumario empurrando o resto da capa para a pagina 2.
        if not nomes:
            return "&mdash;"
        from collections import Counter
        return "<br>".join(html.escape(n) + (f" ({q})" if q > 1 else "")
                           for n, q in Counter(nomes).items())

    sumario = "\n".join(
        f"<tr><td>{i}</td><td>{m['quando']:%d/%m/%Y %H:%M}</td>"
        f"<td>{html.escape(m['assunto'])}</td><td class=\"ax\">{ax(m['anexos'])}</td></tr>"
        for i, m in enumerate(msgs, 1))
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>{html.escape(titulo)}</title>
<style>
 @page {{ size: A4; margin: 16mm 14mm; }}
 body {{ font-family: "Segoe UI", Arial, sans-serif; font-size: 10.5pt; color:#111; }}
 h1 {{ font-size: 16pt; margin: 0 0 2mm; }} .sub {{ color:#444; font-size:10pt; margin-bottom:6mm; }}
 table {{ border-collapse: collapse; width: 100%; }}
 /* Filete horizontal, sem grade: capa validada pelo usuario. Grade + colunas Fluxo/De +
    contagem de anexos foi reprovada como "a tabela diferente". */
 .sum th, .sum td {{ border:0; border-bottom:1px solid #e2e2e2; padding:1.8mm 1.5mm; font-size:9pt;
   text-align:left; vertical-align:top; }}
 .sum th {{ border-bottom:1.2px solid #555; font-size:8.2pt; font-weight:700; text-transform:uppercase;
   letter-spacing:.3px; }}
 .sum th:nth-child(1), .sum td:nth-child(1) {{ width:9mm; }}
 .sum th:nth-child(2), .sum td:nth-child(2) {{ width:28mm; white-space:nowrap; }}
 .sum td.ax {{ font-size:8.2pt; color:#333; width:44mm; word-break:break-all; }}
 .id th, .id td {{ border:0; border-bottom:1px solid #d5d5d5; padding:2.2mm 2mm; font-size:9.5pt;
   text-align:left; vertical-align:top; }}
 .id th {{ width:32mm; font-size:8.2pt; font-weight:700; text-transform:uppercase; letter-spacing:.4px; }}
 .nota {{ margin-top:6mm; font-size:8pt; color:#555; line-height:1.5; border-top:1px solid #ddd;
   padding-top:3mm; }}
 section.mail {{ page-break-before: always; }}
 .tag {{ font-size:8.5pt; color:#666; text-transform:uppercase; letter-spacing:.5px; margin-bottom:3mm; }}
 table.hdr th {{ text-align:left; width:22mm; font-size:9pt; padding:1mm 2mm 1mm 0; vertical-align:top; border-bottom:1px solid #ddd; }}
 table.hdr td {{ font-size:9pt; padding:1mm 0; border-bottom:1px solid #ddd; }}
 pre.corpo {{ white-space:pre-wrap; word-wrap:break-word; font-family:"Consolas",monospace; font-size:9pt;
   line-height:1.45; background:#fafafa; border:1px solid #e2e2e2; padding:4mm; margin-top:4mm; }}
</style></head><body>
<h1>{html.escape(titulo)}</h1>
<div class="sub">{html.escape(subtitulo)} &middot; {len(msgs)} mensagens</div>
<table class="id">
<tr><th>Processo</th><td>{html.escape(ident.get('processo') or '') or '&nbsp;'}</td></tr>
<tr><th>Assunto do<br>processo</th><td>{html.escape(ident.get('assunto_processo') or '') or '&nbsp;'}</td></tr>
<tr><th>Objeto</th><td>{html.escape(ident.get('objeto') or '') or '&nbsp;'}</td></tr>
<tr><th>Contratada</th><td>{html.escape(ident.get('contratada') or '') or '&nbsp;'}</td></tr>
<tr><th>Interessado</th><td>{html.escape(ident.get('interessado') or '') or '&nbsp;'}</td></tr>
<tr><th>Conte&uacute;do</th><td><b>{len(msgs)} mensagens</b> em ordem cronol&oacute;gica, com cabe&ccedil;alho
  completo (de/para/cc/data/assunto/anexos)</td></tr>
</table>
<h2 style="font-size:11pt;margin:8mm 0 0;text-transform:uppercase;letter-spacing:.5px">Rela&ccedil;&atilde;o das mensagens</h2>
<table class="sum"><thead><tr><th>N&ordm;</th><th>Data</th><th>Assunto</th><th>Anexos</th></tr></thead>
<tbody>{sumario}</tbody></table>
<div class="nota">Documento gerado a partir das caixas corporativas do interessado, sem edi&ccedil;&atilde;o do
conte&uacute;do: o texto de cada se&ccedil;&atilde;o &eacute; o corpo original do e-mail. O arquivo possui
camada de texto pesquis&aacute;vel.</div>
{''.join(bloco(m, i, len(msgs)) for i, m in enumerate(msgs, 1))}
</body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", required=True, help="dd/mm/aaaa (marco do recorte)")
    ap.add_argument("--termos", default="", help="termos que identificam o projeto, separados por virgula")
    ap.add_argument("--excluir", default="nota fiscal,nfse,nfcom,faturamento,reajuste,medicao")
    ap.add_argument("--stores", default="", help="trecho do nome das caixas; vazio = todas")
    ap.add_argument("--titulo", required=True)
    ap.add_argument("--subtitulo", default="")
    ap.add_argument("--saida", required=True)
    ap.add_argument("--processo", default="", help="numero completo do processo SEI")
    ap.add_argument("--assunto-processo", default="")
    ap.add_argument("--objeto", default="")
    ap.add_argument("--contratada", default="")
    ap.add_argument("--interessado", default="")
    a = ap.parse_args()
    desde = datetime.strptime(a.desde, "%d/%m/%Y")
    sep = lambda x: [t.strip() for t in x.split(",") if t.strip()]
    msgs = coletar(sep(a.stores), desde, sep(a.termos), sep(a.excluir))
    if not msgs:
        print("nenhuma mensagem no recorte â€” revisar --desde/--termos antes de entregar")
        return 1
    for m in msgs:
        print(f'{m["quando"]:%d/%m/%Y %H:%M} {"ENV" if m["enviado"] else "REC"} | {m["de"][:30]:<30} | {m["assunto"][:60]}')
    os.makedirs(os.path.dirname(os.path.abspath(a.saida)) or ".", exist_ok=True)
    open(a.saida, "w", encoding="utf-8").write(montar(msgs, a.titulo, a.subtitulo, {
        "processo": a.processo, "assunto_processo": a.assunto_processo,
        "objeto": a.objeto, "contratada": a.contratada, "interessado": a.interessado}))
    print(f"\nHTML: {a.saida} | {len(msgs)} mensagens â€” agora imprima em PDF (Page.printToPDF)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
