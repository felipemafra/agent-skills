# Subir fotos em massa para o Google Photos (Library API)

Escopo mínimo: `https://www.googleapis.com/auth/photoslibrary.appendonly` (só escrita: cria álbum e
sobe mídia; **não lê nem apaga** a biblioteca do usuário). Acrescentar em `SCOPES` de `setup.py`
**e** de `google_api.py`, reautorizar com `--auth-url`/`--auth-code`.

## Pré-requisito que engana

O erro útil vem só depois de o escopo estar no token. Sem escopo: `ACCESS_TOKEN_SCOPE_INSUFFICIENT`
(parece que a API está ativa). Com escopo: `403 … Photos Library API has not been used in project N`
→ é preciso **ativar a API** no projeto do usuário:
`https://console.developers.google.com/apis/api/photoslibrary.googleapis.com/overview?project=<N>`
(abrir a aba no Firefox do usuário; ele clica em Ativar). Só então os uploads funcionam.

## Fluxo

1. `POST /v1/uploads` (raw): headers `Content-Type: application/octet-stream`,
   `X-Goog-Upload-Protocol: raw`, `X-Goog-Upload-Content-Type`. Corpo = bytes do arquivo.
   Devolve `uploadToken` em texto puro. Limites: foto 200 MB, vídeo 20 GB.
2. `POST /v1/mediaItems:batchCreate` com `albumId` + até 50 `newMediaItems`
   (`description` = nome do arquivo, ajuda a achar depois). Criar álbum antes:
   `POST /v1/albums` com `{"album":{"title":…}}`.
3. Uploads via API são guardados em **qualidade original** e contam na cota.
4. Logar cada item (md5, id, w, h) em JSONL: reexecutar não reenvia nada e permite verificar depois.

## Armadilha real: Google reduz para 2048 px em arquivos com estrutura JPEG estranha

Sintoma: `mediaMetadata.width/height` do `batchCreate` volta menor que o original, sempre com razão
`1.266` (`2592x1456` → `2048x1150`), em fotos antigas de celular Samsung (2003–2014). O arquivo tem
um único `SOF0` no tamanho correto — a causa é a estrutura (segmentos `APP6` gigantes da Samsung).
**O Google guarda a versão reduzida**, então `width/height` é a única evidência disponível: com
`appendonly` não há como baixar o item para comparar bytes.

- Corrigir: reencodar com Pillow preservando EXIF
  (`im.convert("RGB").save(tmp, "JPEG", quality=95, exif=ex.tobytes(), subsampling=0)`) e reenviar.
  Testado: a cópia normalizada volta com `2592x1456` → o problema é do arquivo, não da conta.
- Isso deixa **duas entradas** no álbum (a reduzida e a full-res); remover a primeira exige a
  interface web, porque o escopo `appendonly` não apaga.

Divergências de `width/height` com **w e h trocados** são só orientação EXIF (Google reporta as
dimensões já rotacionadas) — não é perda de qualidade. Separar os dois casos antes de alarmar o
usuário: 242 de 273 "divergências" eram rotação.

## Classificar foto × documento antes de subir

O usuário não quer captura de tela nem documento escaneado no Photos. Heurística que funcionou em
1.391 arquivos (12 GB de celular):

- nome (`Screenshot_`, `Screen_Recording`, `scan`, `comprovante`, `boleto`…) decide sozinho;
- imagem: fundo branco (`min(RGB) > 200` em > 42% dos pixels) + saturação < 0,22 → documento;
  proporção 0,62–0,78 (A4) com fundo claro → documento; praticamente sem cor → digitalização;
- decodificar com `Image.draft("RGB", (400,400))` antes de `resize(160px)`: **sem `draft` o decode de
  JPEG 108 MP leva ~20 min por 1.300 arquivos e o processo parece travado** (CPU parada em I/O).
- Dedupe por md5; para arquivos > 40 MB usar hash do 1º MB + tamanho + último MB (ler 1,2 GB de
  vídeo só para identificar duplicata não vale).
- Sempre **abrir uma folha de contato** dos casos limítrofes e olhar: no teste real, um cachorro
  deitado foi classificado como documento pela proporção A4. Nenhum score substitui o olho.

## Arquivos soltos na raiz

Agrupar por pasta de primeiro nível gera álbum com nome de arquivo ("quadrinho Nina.png") quando o
item está na raiz. Mapear arquivos soltos para um álbum único (ex.: `Diversos`) **antes** do upload.

## Captura do `code` do OAuth: servidor precisa sobreviver

`HTTPServer.handle_request()` em loop com `deadline = time.time() + N` morre calado; se o usuário
não estiver na frente do micro, a janela expira sem ninguém clicar. Para consentimento que pode
levar horas:

- deadline de 24 h e iniciar com `persist_on_release=true` (sobrevive ao fim da sessão);
- gravar heartbeat em arquivo a cada N iterações (é o que distingue "vivo esperando" de "morreu");
- envolver `handle_request()` em try/except (um pedido inválido do navegador derruba o loop);
- reabrir a aba no Firefox sempre que a URL for reemitida — aba antiga mostra erro de conexão e o
  usuário desiste.
