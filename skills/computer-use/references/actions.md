# Action detail — drag, scroll, focus, screenshots, escalation edge cases

## Escalation, in full

Returned fields (present when the driver supports them):
- `effect`: `"confirmed"` (driver read the result back — done), `"unverifiable"` (delivered, but
  confirm it yourself by re-capturing), or `"suspected_noop"` (ran but almost certainly did
  nothing).
- `escalation`: `{recommended: "px" | "foreground", reason}` — present only when there's a next
  rung to try.
- `code`: a structured refusal like `"background_unavailable"`, `"foreground_unsupported"`, or
  `"stale"` (re-capture, then retry by index).
- `verified`: `true` only on AX read-back.

Walk it in order:

1. **Element, background (default).** `click(element=N)`. If `effect:"confirmed"`, you're done.
2. **Fresh verification.** `effect:"unverifiable"` means inspect a fresh capture/state before any
   retry. Do this even when `escalation.recommended` is present; it is advisory, not proof that
   successful input should repeat.
3. **Pixel, background.** After `effect:"suspected_noop"` or a structured refusal recommends
   `"px"` (or a `degraded` capture has no elements), click by `coordinate=[x,y]` instead of
   `element`.
4. **Foreground.** After `effect:"suspected_noop"`, `code:"background_unavailable"`, or a verified
   pixel no-op, re-issue the SAME action with `delivery_mode="foreground"`. This briefly raises
   the window and restores focus after; pair with `bring_to_front=True` for a short sequence to
   avoid per-call flashes. It needs its own approval (it's a visible focus change) and is only
   appropriate when the user isn't actively working. Classic cases: Electron/Chromium consent
   dialogs (e.g. tldraw offline's "Run Script"), DirectInput games, raw-input canvases.
5. **Keystrokes verified-lost on a KDE/Qt editor → use the app's own I/O.** Some Qt text
   components (KTextEditor: Kate, KWrite, KDevelop) discard SYNTHETIC X keystrokes entirely —
   foreground `type` reports ok ("Typed N characters into the focused widget",
   `effect:"unverifiable"`) but a fresh AX capture shows the text never arrived, and raw XTest
   fails identically (proven live, Aug 2026 — it is the toolkit, not the driver; the same
   foreground route works on kcalc/Chrome). After ONE such verified-lost round trip, stop retrying
   input rungs: write the file with terminal/file tools and let the editor reload it, or drive the
   app's DBus/CLI interface. Never loop the ladder against a surface that verifiably swallows
   synthetic input.

```
computer_use(action="click", element=7)
# → {effect: "suspected_noop", escalation: {recommended: "foreground", ...}}
computer_use(action="click", element=7, delivery_mode="foreground")
# → {effect: "unverifiable", path: "x11_pixel_fg"}   then re-capture to confirm
```

## Drag & drop

Prefer element indices:

```
computer_use(action="drag", from_element=3, to_element=17)
```

For a rubber-band selection on empty canvas, use coordinates:

```
computer_use(action="drag", from_coordinate=[100, 200], to_coordinate=[400, 500])
```

## Scroll

Scroll the viewport under an element (most common):

```
computer_use(action="scroll", direction="down", amount=5, element=12)
```

Or at a specific point:

```
computer_use(action="scroll", direction="down", amount=3, coordinate=[500, 400])
```

## Managing what's focused

`list_apps` returns running apps with bundle IDs / process names, PIDs, and window counts.
`focus_app` routes input to an app without raising it. You rarely need to focus explicitly —
passing `app=...` to `capture` will target that app's frontmost window and every following input
action goes to that same window (input actions ignore `app=`).

## Delivering screenshots to the user

When the user is on a messaging platform (Telegram, Discord, etc.) and you took a screenshot they
should see, save it somewhere durable and use `MEDIA:/absolute/path.png` in your reply. On the CLI
(a TUI or terminal session) `MEDIA:` is NOT intercepted — it prints as literal text; state the
absolute path instead. cua-driver's screenshots are PNG or JPEG bytes (mimeType is on the
response); write them out with `write_file` or the terminal (`base64 -d`).

## No vision model?

If your main model can't read images (or the provider rejects image tool results), Hermes routes
the screenshot through the auxiliary vision model and you get a text description instead of pixels.
Configure `auxiliary.vision` in `config.yaml` to pick that model, or use `mode="ax"` and drive by
index without a screenshot at all.

## Going deeper — the cua-driver skill pack

Hermes intentionally keeps SKILL.md focused on the Hermes-side `computer_use` action vocabulary.
The platform deep dives (macOS no-foreground contract, Windows UIA + Session 0, Linux AT-SPI +
X11/Wayland, trajectory + video recording, browser-page interaction) live in cua-driver's skill pack:

```
cua-driver skills install
```

links the pack into `~/.hermes/skills/cua-driver` (`cua-driver skills status` shows the link state):
`SKILL.md` (cross-platform core), `MACOS.md`, `WINDOWS.md`, `LINUX.md`, `RECORDING.md`,
`WEB_APPS.md`, `TESTS.md`. Those files describe the driver's OWN MCP tools (`get_window_state`,
`element_token`, `snapshot_id`, …) — read them for platform context; keep calling the Hermes
actions, the wrapper does the translation.
