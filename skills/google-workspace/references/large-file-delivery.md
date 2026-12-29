# Delivering files when Drive sharing fails or the recipient has no Google account

Use this when someone reports they cannot open or save files from a shared
Drive folder, or when the user decides to stop sharing and send documents by
email instead.

## 1. Diagnose before re-sending anything

Re-sharing the same package costs a round-trip and usually fails again. Check
the two usual causes in this order:

- **The file itself is broken or incomplete.** Messaging-app exports are the
  classic case: a WhatsApp "conversa .zip" may contain only the `.txt` and none
  of the media (a few KB for a conversation that should be megabytes). Download
  the archive and inspect it (`unzip -t`, `unzip -l`) instead of trusting the
  name. If the content is thin, send the printed PDF or the `.txt` — not the
  `.zip`.
- **The share type blocks download.** A folder shared as "anyone with the link
  / viewer" opens in preview but many browsers refuse to download from it, and
  folders nested inside a shared folder often inherit a weaker permission.
  Prefer granting the recipient's e-mail directly (`drive share --email ...
  --role reader`) when they do have an account.

- **The item is a Google-native document, not a file.** A Doc/Sheet/Slide
  shared with someone is viewable in preview and **cannot be saved** — there is
  nothing to download. "Consigo abrir mas não consigo salvar" is the exact
  symptom. Export it (`files().export(mimeType='application/pdf')`) and send the
  PDF. Same trap when attaching: `get_media` refuses native files with
  `fileNotDownloadable`.

If the recipient has **no Google account**, no sharing fix will ever work for
them: switch channel (email attachment, WhatsApp, or a download link that
requires no login) and say so plainly in the message.

## 2. Measure before promising a channel

List the whole tree with sizes — recursive walk, not just the folder's direct
children, because subfolders report no `size` and hide the real weight:

```python
svc.files().list(q=f"'{folder_id}' in parents and trashed=false",
                 fields="nextPageToken,files(id,name,mimeType,size)",
                 pageSize=1000, pageToken=token).execute()
# recurse on mimeType == 'application/vnd.google-apps.folder'
```

Then bucket by the Gmail limit:

- Hard cap 25 MB per message, measured on the RFC822 message; base64 adds
  ~37 %, so **~18 MB of raw attachments per message** is the working ceiling.
- Audio/video is judged **per file**, not as a category. A 13-minute `.m4a`
  phone recording is ~13 MB → ~17.5 MB encoded and fits alone in one message;
  two of them together do not. Sum the whole set first, then spread one
  recording per message rather than declaring e-mail impossible. Re-encode
  (mono, 32–48 kbps) only for audio that will not become evidence — evidence
  travels as the original file. Say the total size in the message so the
  recipient understands why it arrives in two e-mails.
- Aim for 3–4 numbered messages grouped by meaning (contractual /
  administrative / evidence), each one coherent on its own, labelled "1/3",
  "2/3" in the subject. Fewer, denser messages beat a dozen small ones.
- Convert to PDF for the recipient: images and `.zip` archives are what make
  people report "I can't open this".

## 3. Write the covering message (pt-BR)

Default to the user's own register — short, informal, `você`, one sentence per
cause. He writes like this to lawyers too, and rejects a formal draft on sight:

```
Olá, Dra. <Nome>, tudo bem?

Sobre os arquivos: <causa concreta, em uma frase>. Segue tudo em PDF, que abre
em qualquer leitor e dá para salvar.

O "<nome do item>" é um documento do Google, não um arquivo — por isso você via
mas não conseguia salvar. Vai em anexo também, em PDF.

Qualquer coisa, é só me avisar.

Abraço,
<assinatura>
```

Formal skeleton, only for official/court correspondence:

```
Prezada Dra. <Nome>,

Boa tarde. Verifiquei os arquivos e identifiquei a origem da dificuldade: <causa
concreta - pacote .zip sem as mídias / link de visualização que bloqueia o
download>.

Como a senhora não utiliza conta Google, passo a enviar os documentos
diretamente por e-mail, em PDF, divididos em três mensagens:

1) esta — <grupo>;
2) <grupo>;
3) <grupo>.

<Arquivos que não cabem em anexo, com o tamanho total, e a alternativa proposta.>

Peço a gentileza de confirmar o recebimento desta mensagem e dos anexos. Caso
qualquer arquivo apresente problema, avise que reenvio por outra via.

Atenciosamente,

<assinatura>
```

Rules for this letter: name the real cause (a vague "reconfigurei o
compartilhamento" when you actually changed channel reads as evasive), list the
files by name so the recipient can check the receipt, and never send it on your
own initiative — file it as a draft, paste the text to the user for approval,
and only send after he says go (then verify the sent message with
`messages().get`: `SENT` label, recipients, each attachment size).

Send **only what the recipient asked for**. When he says "não precisamos enviar
tudo, só o que ela pediu", the draft shrinks to those items even if the case
folder is already measured and batched — a lawyer does not want 25 MB of files
she did not request.

## 4. Build and file the draft

Use `scripts/gmail_draft.py` (see SKILL.md) with `--body-file` and one
`--attach-drive` per file. It warns when the message exceeds the safe size.
Then verify with `drafts().get(format='full')`: recipients, subject, thread and
each attachment name/size.
