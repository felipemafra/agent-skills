# Browser page content, logins, cookies, shortcuts

Loaded from `SKILL.md` when the task touches a browser window.

## Page content is a separate toolset

`computer_use` is desktop-only: it does not expose a typed route for browser page content (no
`cua_browser_*` actions). For reading or acting on a page's DOM — navigation, clicking a link by
text, typed input into a form field — use the separate `browser_exec` tool (Python CDP helpers
driving a headless Chromium); its own schema documents the current contract. Reserve
`computer_use` for browser *chrome* (address bar, permission prompts, extension popups, native
dialogs) and anything else on screen that isn't page content.

## When the page needs the user's own logins

(dashboards, hosted notebooks, webmail) `browser_exec` arrives as a stranger and the login wall
rejects it. Never type credentials: launch the user's own browser window from the shell —
`firefox -new-window "<url>"`, `chrome --new-window "<url>"` — background the launch, confirm the
window via `list_windows`, capture it with `pid` **and** `window_id` (a lone `window_id` is
refused), then drive it. Tell the user in one line that a window opened on their screen. Page text
then comes from the screenshots: read in blocks instead of scrolling blind.

## Navegador desta máquina (preferências do usuário, valem sempre)

Firefox é o padrão dele e o browser a usar em automação visível — é onde as sessões reais vivem.
Clones de perfil de Chrome/Edge **nascem deslogados** (cookies v20 com App-Bound Encryption: copiar
o perfil não copia a chave de decifragem), então não perder tempo transplantando perfil Chromium.
E abrir **uma única janela/aba de automação por vez**: sessões token-per-URL derrubam a original
quando aparece uma segunda aba, e janela extra em cima da tela do usuário só atrapalha.

## Pick the browser that holds the session (not the vendor)

Query each profile's cookie DB **read-only** (Firefox `Profiles/<p>/cookies.sqlite` → `moz_cookies`;
Chromium `Default/Network/Cookies` → `cookies`) for `SID` / `__Secure-1PSID` / `SAPISID` — copy the
file first, since a running browser holds a lock, then count rows. That answers "which browser can
already serve this page" without opening anything. Drive a NEW window for the task and leave the
window the user is working in untouched.

Two caveats that decide the whole approach:

- **A same-instance window shares the live session; DB rows do not prove one.**
  `firefox -new-window <url>` (or `-new-tab`) against an ALREADY RUNNING browser hands off to that
  instance, so the new window is logged in even when the cookie DB holds no session row —
  session-only cookies can live in memory only and never reach `cookies.sqlite`. Counting
  `SID`-type rows proves identity, not that a session is currently alive. When the DB shows
  identity but no live session, launching a window in the running instance is the route;
  transplanting cookies into `browser_exec` will just land on the login page.
- **Session-token apps die on a second tab.** Systems that sign every internal URL with a
  per-session hash (many government/ERP systems) treat a new tab, or any hand-built URL without the
  current token, as a fresh session: the user is bounced to login and the original session is lost.
  After the user (or you) logs in, navigate INSIDE that same window and tab — click the app's own
  menu or links so the token travels with the URL — and never `-new-tab` into it. If a token-less
  load shows an "unsigned link"-style error, verify the original tab before asking the user to log
  in again; the error page is not proof the session ended anywhere else.

## Chrome no Windows: entrada de texto e scroll só em foreground

Testado nesta máquina (classe de janela `Chrome_WidgetWin_1`): `type` e `scroll` voltam
`background_unavailable` — o Chrome descarta input sintético sem foco. O `click` por elemento
funciona em background. Sequência que funciona:

1. `click` no elemento (background) → `type`/`key`/`scroll` **com `delivery_mode="foreground"`**;
2. o foreground ativa a janela por um instante e devolve o foco — `effect` volta `unverifiable`,
   então **capturar e conferir antes de repetir**.

Ressalva que custou tempo: no Chrome, `ctrl+l` + `type <url>` **não garantiu** que o texto entrasse
na barra de endereço (a URL continuou a antiga, duas tentativas). Antes de assumir que digitou,
confira a barra na captura — e considere que o texto pode ter caído na janela que estava em foco
(risco de escrever na janela errada do usuário). Para navegar, prefira clicar no menu/links da
própria página a digitar URL.

## Quando a passkey é o único caminho

Se o login corporativo só aceita **passkey/FIDO2**, `computer_use` e `browser_exec` não resolvem:
ver `m365-mail-headless` (a cerimônia WebAuthn não roda no Chromium de automação e exige clique
humano no cliente do cofre).

## Key shortcuts vary per platform

| Common action | macOS | Windows / Linux |
|---|---|---|
| Save | `cmd+s` | `ctrl+s` |
| New tab | `cmd+t` | `ctrl+t` |
| Close tab / window | `cmd+w` | `ctrl+w` |
| Copy / paste | `cmd+c` / `cmd+v` | `ctrl+c` / `ctrl+v` |
| Address bar | `cmd+l` | `ctrl+l` |
| App switcher | `cmd+tab` | `alt+tab` |

When in doubt, capture and look for menu hints, or ask the user which shortcut to use.
