# Entregar estudo longo por e-mail (HTML → PDF → anexo)

Quando o pedido é "estude isso e me mande por e-mail um documento para eu ler depois":
entregue um PDF legível por impressão + um corpo de e-mail que se sustenta sozinho.
O que não funciona: mandar só markdown no corpo (tabelas viram texto corrido) nem mandar
só o anexo (ele abre no celular e não vê o resumo).

## 1. Escreva HTML, não markdown

Um `.html` único, com CSS de impressão, dá tabela, destaque e quebra de página de graça:

```css
@page { size: A4; margin: 18mm 16mm; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10.5pt; line-height: 1.45;
       max-width: 175mm; margin: 0 auto; }
h2 { page-break-after: avoid; }
table { page-break-inside: avoid; font-size: 9.2pt; }
.pb { page-break-before: always; }
```

Caixas de destaque (`.box` para recomendação, `.warn` para ressalva, `.risk` para risco) com
`border-left` grosso leem melhor que negrito no meio do parágrafo. Diagrama de arquitetura em
`<div class="diag">` com `white-space: pre` e fonte monoespaçada sobrevive ao PDF; SVG não é
necessário e quebra mais fácil.

## 2. Converta com Chrome headless

```bash
"/c/Program Files/Google/Chrome/Application/chrome.exe" --headless=new --disable-gpu \
  --no-pdf-header-footer --print-to-pdf="C:/caminho/saida.pdf" \
  "file:///C:/caminho/entrada.html"
```

No Windows o Chrome está em `Program Files/Google/Chrome/Application/chrome.exe`; o Edge em
`Program Files (x86)/Microsoft/Edge/Application/msedge.exe` aceita as mesmas flags.
Use caminho `file:///C:/...` — caminho MSYS (`/c/...`) não abre.

## 3. Confira antes de enviar (não confie no "bytes written")

```python
import pymupdf
d = pymupdf.open(pdf)
print(d.page_count, sum(len(p.get_text()) for p in d))
```

- Poucas páginas com muito texto = CSS não aplicado ou overflow cortando conteúdo.
- Renderize a página do diagrama/tabela mais larga em PNG (`page.get_pixmap(dpi=110).save(...)`)
e **olhe a imagem**: diagrama em `pre` estoura a margem direita sem erro nenhum de build.
- Mínimo aceitável para um estudo de 10–15 páginas: contagem de páginas plausível e caractere
presente na primeira página.

## 4. Envie com anexo (o wrapper não tem `--attach`)

`google_api.py gmail send` aceita só `--body`/`--html`. Monte o MIME:

```python
msg = EmailMessage()
msg["To"] = dest; msg["From"] = dest; msg["Subject"] = assunto
msg.set_content("versao em texto, para clientes sem HTML")
msg.add_alternative(HTML, subtype="html")
msg.add_attachment(open(pdf, "rb").read(), maintype="application", subtype="pdf",
                   filename="Nome_Do_Documento.pdf")
raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
g.users().messages().send(userId="me", body={"raw": raw}).execute()
```

Depois leia de volta com `messages().get(format='full')` e confirme `To`, `Subject`, e a parte
`application/pdf` com o tamanho certo. "Enviado" só vale com essa leitura.

## 5. O corpo do e-mail é um digest, não o documento

- 5 a 7 parágrafos curtos, um por resposta que o usuário pediu, com o número que decide a questão
  (custo, prazo, limite) em negrito.
- Diga explicitamente o que está no anexo e o que ficou marcado `[confirmar]` — o anexo é denso e
  ele vai ler no celular primeiro.
- No chat, repita as respostas curtas em lista e o caminho `MEDIA:` do PDF. Repetir é barato; ele
  não vai abrir o anexo para descobrir se você respondeu.

## Pitfalls

- **Não prometa número que você não pode sustentar.** Preço, latência, throughput e citação
  normativa vão com "estimativa de ordem de grandeza" ou `[confirmar]`; um estudo institucional
  com um número inventado invalida o documento inteiro na primeira pergunta da diretoria.
- Blocos `page-break-inside: avoid` em tabela grande podem empurrar tudo para a página seguinte e
deixar metade da folha vazia — aceite, é melhor que tabela cortada.
- Fonte base-14 do PDF não cobre `–` (travessão) nem `·`: use hífen e `&middot;` no HTML para não
sair caractere trocado.
