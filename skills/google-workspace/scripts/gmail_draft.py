#!/usr/bin/env python3
"""Create a Gmail draft (optionally a threaded reply) with attachments.

The google_api.py CLI has no draft command; this fills that gap. Attachments
can be local files, Drive file IDs, or both. Body comes from a UTF-8 file so
accents are never mangled by shell quoting.

Examples:
  gmail_draft.py --to a@b.com --subject "Re: X" --body-file corpo.txt \  # pii-allow
      --reply-to-message-id 1a18... --attach-drive 1GL7c9ep6eDAmmCA \
      --attach /path/extra.pdf

  # Gmail web shows a threaded draft as an empty composer: file it standalone
  gmail_draft.py --to a@b.com --subject "Re: X" --body-file corpo.txt \  # pii-allow
      --standalone --attach /path/a.pdf

Prints JSON: {status, draft_id, message_id, thread_id, attachments, raw_mb}.
Nothing is sent - the draft waits in the mailbox for human review.
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import mimetypes
import os
import sys

TOKEN_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/drive.readonly",
]
# Gmail caps the RFC822 message at 25 MB; base64 inflates ~37%, so warn well
# before the hard limit instead of letting the API reject the draft.
WARN_RAW_MB = 18.0


def hermes_home() -> str:
    return os.environ.get("HERMES_HOME") or os.path.join(os.path.expanduser("~"), ".hermes")


def build_services():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    token = os.path.join(hermes_home(), "google_token.json")
    if not os.path.exists(token):
        sys.exit(f"NOT_AUTHENTICATED: {token} missing - run setup.py first")
    creds = Credentials.from_authorized_user_file(token, TOKEN_SCOPES)
    return build("gmail", "v1", credentials=creds), build("drive", "v3", credentials=creds)


# Drive-native files have no binary content: get_media rejects them with
# fileNotDownloadable. Export them instead, or the attachment silently fails.
EXPORT_MIME = {
    "application/vnd.google-apps.document": ("application/pdf", "pdf"),
    "application/vnd.google-apps.spreadsheet": ("text/csv", "csv"),
    "application/vnd.google-apps.presentation": ("application/pdf", "pdf"),
    "application/vnd.google-apps.drawing": ("image/png", "png"),
}


def html_from_text(text: str) -> str:
    """Minimal HTML twin of the plain body, one <p> per blank-line block."""
    import html as _html

    blocks = [b.strip() for b in text.replace("\r\n", "\n").split("\n\n")]
    paras = [
        '<p style="margin:0 0 12px">%s</p>'
        % _html.escape(b).replace("\n", "<br>")
        for b in blocks
        if b
    ]
    return (
        '<div style="font-family:Arial,sans-serif;font-size:14px;line-height:1.5">'
        + "".join(paras)
        + "</div>"
    )


def drive_bytes(drive, file_id: str):
    """Return (filename, bytes) for a Drive file ID, exporting native files."""
    from googleapiclient.http import MediaIoBaseDownload

    meta = drive.files().get(fileId=file_id, fields="name,mimeType,size").execute()
    export = EXPORT_MIME.get(meta["mimeType"])
    if export:
        mime, ext = export
        data = drive.files().export(fileId=file_id, mimeType=mime).execute()
        return f"{meta['name']}.{ext}", data
    buf = io.BytesIO()
    downloader = MediaIoBaseDownload(buf, drive.files().get_media(fileId=file_id))
    done = False
    while not done:
        _, done = downloader.next_chunk()
    return meta["name"], buf.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--to", required=True)
    ap.add_argument("--cc", default="")
    ap.add_argument("--bcc", default="")
    ap.add_argument("--from", dest="from_", default="")
    ap.add_argument("--subject", required=True)
    ap.add_argument("--body-file", required=True, help="UTF-8 text file with the body")
    ap.add_argument("--reply-to-message-id", default="", help="message being replied to")
    ap.add_argument("--thread-id", default="", help="thread to file the draft into")
    ap.add_argument(
        "--standalone",
        action="store_true",
        help="file as an independent draft (no threadId); use when Gmail web "
        "shows a threaded draft as an empty composer",
    )
    ap.add_argument("--attach", action="append", default=[], help="local file path")
    ap.add_argument("--attach-drive", action="append", default=[], help="Drive file ID")
    ap.add_argument("--dry-run", action="store_true", help="build and report, create nothing")
    args = ap.parse_args()

    from email.message import EmailMessage

    gmail, drive = build_services()

    with open(args.body_file, encoding="utf-8") as fh:
        body = fh.read()

    headers: dict[str, str] = {}
    thread_id = args.thread_id
    if args.reply_to_message_id:
        original = gmail.users().messages().get(
            userId="me",
            id=args.reply_to_message_id,
            format="metadata",
            metadataHeaders=["Message-Id", "References", "Subject"],
        ).execute()
        hdrs = {h["name"].lower(): h["value"] for h in original["payload"].get("headers", [])}
        msgid = hdrs.get("message-id", f"<{args.reply_to_message_id}@mail.gmail.com>")
        refs = hdrs.get("references", "")
        headers["In-Reply-To"] = msgid
        headers["References"] = (refs + " " + msgid).strip() if refs else msgid
        thread_id = thread_id or original.get("threadId", "")

    if args.standalone:
        thread_id = ""

    m = EmailMessage()
    m["To"] = args.to
    if args.cc:
        m["Cc"] = args.cc
    if args.bcc:
        m["Bcc"] = args.bcc
    if args.from_:
        m["From"] = args.from_
    m["Subject"] = args.subject
    for k, v in headers.items():
        m[k] = v
    # A text/plain-only draft can render as an empty compose pane in Gmail web
    # even though the API returns the body. Always ship both parts, base64.
    m.set_content(body, subtype="plain", charset="utf-8", cte="base64")
    m.add_alternative(
        html_from_text(body), subtype="html", charset="utf-8", cte="base64"
    )

    attached: list[dict] = []
    raw_total = 0

    def add(name: str, data: bytes) -> None:
        nonlocal raw_total
        ctype, _ = mimetypes.guess_type(name)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        m.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
        raw_total += len(data)
        attached.append({"name": name, "mb": round(len(data) / 1048576, 2)})

    for path in args.attach:
        add(os.path.basename(path), open(path, "rb").read())
    for fid in args.attach_drive:
        name, data = drive_bytes(drive, fid)
        add(name, data)

    message_bytes = m.as_bytes()
    raw_mb = len(message_bytes) / 1048576
    if raw_mb > WARN_RAW_MB:
        print(
            f"WARNING: message is {raw_mb:.1f} MB; split into numbered messages "
            f"(keep raw under ~{WARN_RAW_MB:.0f} MB) before sending.",
            file=sys.stderr,
        )

    result = {
        "status": "dry-run" if args.dry_run else "drafted",
        "to": args.to,
        "subject": args.subject,
        "thread_id": thread_id,
        "attachments": attached,
        "attachments_mb": round(raw_total / 1048576, 2),
        "message_mb": round(raw_mb, 2),
    }
    if args.dry_run:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    raw = base64.urlsafe_b64encode(message_bytes).decode()
    payload: dict = {"raw": raw}
    if thread_id:
        payload["threadId"] = thread_id
    draft = gmail.users().drafts().create(userId="me", body={"message": payload}).execute()
    result["draft_id"] = draft["id"]
    result["message_id"] = draft["message"]["id"]
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
