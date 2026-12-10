---
name: digitalizar-epson-l3250
description: "Digitalizar documentos no Windows via TWAIN/NAPS2 (ex.: Epson L3250) sem privilégios de administrador, juntar páginas em PDF e opcionalmente arquivar no Paperless-ngx."
version: 1.0.0
license: MIT
platforms: [windows]
tags: [scanner, epson, twain, naps2, pdf, paperless, documentos, windows]
---

# Digitalizar no Windows via TWAIN/NAPS2 (sem admin)

Guia prático para digitalizar documentos no Windows sem elevação de administrador usando **NAPS2 Console + driver TWAIN** (validado na Epson L3250 em rede, aplicável a qualquer scanner TWAIN compatível), juntar múltiplas folhas em PDF e, opcionalmente, enviar para o Paperless-ngx.

## When to Use

- O usuário coloca um documento no vidro do scanner e pede para digitalizar, ler, nomear e/ou arquivar.
- Triagem de pilha de papéis em lotes (comprovantes, contratos, atestados, recibos) para gerar PDFs pesquisáveis.

## Boas práticas de digitalização em lote

- **Lotes de 10–15 folhas** em scanners de mesa (sem ADF): feche cada lote com uma tabela resumo (`# | arquivo | páginas | status`).
- **`--bitdepth color` apenas quando cor importa** (carimbos, assinaturas coloridas); texto em `--bitdepth gray` é ~40% mais rápido e gera arquivos menores.
- **Documento de várias páginas**: combine com o usuário antes de iniciar ("continuação" vs "novo documento"), junte as folhas em um único PDF e só então arquive/ingira.

### Juntar folhas em um único PDF (PyMuPDF)

```python
import pymupdf  # pip install pymupdf

out = pymupdf.open()
for f in ["scan_001.pdf", "scan_002.pdf"]:
    out.insert_pdf(pymupdf.open(f))
out.save("documento_final.pdf")
```

## Regra de ouro: quando o WIA falhar, use TWAIN

Em sessões Windows sem privilégios de administrador, o serviço **WIA (`StiSvc`)** pode estar parado e `Start-Service` falhar com acesso negado. Isso faz `WIA.DeviceManager` e `Get-PnpDevice -Class Image` retornarem vazio, mesmo com o driver instalado.

Nesses casos, o driver **TWAIN** (ex.: `C:\Windows\twain_32\...`) funciona normalmente sem depender do serviço WIA.

**O que evitar na Epson L3250 em rede (já testado):**
- `scanimage` no WSL via `epson2` (falha com `Error during device I/O`);
- eSCL/AirPrint (não exposto pela L3250);
- `epsonds` (porta 3289 fechada; a porta de scanner é a 1865);
- WIA quando o serviço está parado e não há elevação.

> **Atenção:** enviar comandos de scan fora do driver nativo pode fazer a impressora puxar papel e travar como se fosse cópia. Use o driver TWAIN oficial.

## Procedimento

### 1. Confirmar que o scanner está online na rede

```bash
curl -sk -m 8 "https://<IP_OU_HOSTNAME_MDNS>/PRESENTATION/HTML/TOP/PRTINFO.HTML" | grep -o "Printer Status.*Available"
```

### 2. Digitalizar com NAPS2 Console

Instalação sem admin (escopo de usuário):

```powershell
winget install --id Cyanfish.NAPS2 -e --scope user
```

O binário fica em `%LOCALAPPDATA%\Microsoft\WindowsApps\NAPS2.Console.exe`:

```powershell
cd "$env:LOCALAPPDATA\Microsoft\WindowsApps"
.\NAPS2.Console.exe --driver twain --listdevices
.\NAPS2.Console.exe --driver twain --device "<NOME_DO_DISPOSITIVO>" `
  --source glass --pagesize A4 --dpi 300 --bitdepth color --deskew `
  -o "C:/caminho/nativo/saida.pdf" -v
```

- Use caminho de saída em **formato nativo Windows** (`C:/...`), nunca `/c/...`.
- `--deskew` alinha páginas tortas automaticamente.
- `--enableocr --ocrlang por` pode ser usado se você quiser OCR embutido direto no PDF (dispensável se o destino for Paperless-ngx).
- Em 300 dpi colorido, cada página leva ~20 s; use timeout generoso.

### 3. Pré-visualizar a 1ª página antes de nomear

Como o PDF gerado pelo scanner não possui camada de texto nativa, renderize a primeira página em PNG para inspeção visual:

```python
import pymupdf
doc = pymupdf.open("saida.pdf")
doc[0].get_pixmap(dpi=110).save("preview.png")
```

### 4. Convenção sugerida de nomes

Padronize em minúsculas, sem acentos e usando `_` no lugar de espaços:

```text
<tipo>_<identificador>_AAAA-MM-DD.pdf
```

Se houver mais de um documento do mesmo tipo na mesma data, desambigue pelo contexto/setor (ex.: `_01`, `_emergencia`, `_contrato`) em vez de sobrescrever.

### 5. (Opcional) Enviar para o Paperless-ngx via API

```bash
set -a; . ~/.config/paperless/.env; set +a
TOKEN=$(curl -s -X POST http://localhost:8000/api/token/ \
  -H 'Content-Type: application/json' \
  -d "{\"username\":\"$ADMIN_USER\",\"password\":\"$ADMIN_PASSWORD\"}" \
  | python -c 'import sys,json;print(json.load(sys.stdin)["token"])')

curl -s -X POST http://localhost:8000/api/documents/post_document/ \
  -H "Authorization: Token $TOKEN" \
  -F "document=@C:/caminho/arquivo.pdf" \
  -F "title=<titulo_do_documento>" \
  -F "created=AAAA-MM-DD"
```

- Guarde o token na sessão (`/api/token/` possui rate limit).
- Passar `created=AAAA-MM-DD` evita que o Paperless use a data da digitalização como data do documento.
- Confira a ingestão consultando `GET /api/documents/?query=<titulo>` (não confie apenas em `/api/tasks/`).

## Pitfalls

- **Não teste portas com `/dev/tcp` ou envie dados para a porta 9100** para descobrir a impressora: use a página de status HTTP/HTTPS ou `Get-PrintJob`.
- **Variáveis de shell em comandos aninhados** (`bash -lc '... $VAR ...'`): evite aspas aninhadas que expandem a variável antes da hora; passe caminhos literais.
- **Faixa escura vertical na borda**: antes de culpar o vidro do scanner, compare duas digitalizações de papéis diferentes — muitas vezes o defeito já estava impresso no papel original.
- *