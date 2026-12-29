# Connecting Messaging Platforms (gateway setup)

Hermes reaches chat platforms through the **gateway** — one background process holding every configured adapter. Platforms: Discord, Telegram, Slack, WhatsApp (Baileys bridge and Cloud API), Google Chat, Microsoft Teams, Signal, SMS (Twilio), Email, Matrix, Mattermost, IRC, LINE, DingTalk, Feishu/Lark, WeCom, Weixin, QQ, Yuanbao, SimpleX, Buzz, iMessage (BlueBubbles), ntfy, Home Assistant, Raft, A2A, plus API Server / Webhooks / Hermes Relay. Each messaging platform gets the full toolset (incl. terminal) unless toolset filtering is configured.

Docs: `https://hermes-agent.nousresearch.com/docs/user-guide/messaging` and per-platform children (`/discord`, `/telegram`, `/teams`, …).

## Procedure

1. **Find out what is actually configured before promising anything.**
   ```bash
   hermes gateway status            # running? PID? service vs manual?
   grep -n '^  platforms:' "$LOCALAPPDATA/hermes/config.yaml"   # or $HERMES_HOME
   grep -in 'discord\|telegram\|slack' "$HERMES_HOME/.env" | sed 's/=.*/=<oculto>/'
   ```
   A gateway can be running with **zero** platform adapters — "gateway running" is not "messaging works". `.env` ships commented-out `*_BOT_TOKEN` lines per platform; commented-out means not configured.
2. **Collect the platform-side credentials first** (bot token / app registration), then wire the Hermes side.
3. **Preferred wiring path: `hermes gateway setup`** — interactive arrow-key wizard that checks the token with the provider, writes `.env` + config, and offers to restart the gateway. It is also the only path where the user's own terminal handles the secret.
4. **Verify after restart**: `hermes gateway status`, then `grep -i '<platform>' $HERMES_HOME/logs/gateway.log` for the connect line or a circuit-breaker pause, and have the user send one message from the platform.

**The restart is blocked while the session you are talking in has a turn running.** `hermes gateway restart` exits with `Refusing to restart the gateway: 1 live session(s) would be interrupted` and the pid of the current chat turn. `--yes` force-kills it — that is the turn you are answering, so do not use it. Wire everything first, then hand the restart to the user ("run `hermes gateway restart` now") or do it as the last action before your final message; the CLI client reconnects on its own.

## Credential handling (non-negotiable)

- **Never accept a bot token, password, or 2FA code in chat, and never type one with `browser_exec`.** The user enters secrets in their own terminal.
- Give the user exactly one of these instead:
  - `hermes gateway setup` (recommended — validates and writes everything), or
  - a silent append to `.env`:
    ```bash
    read -rsp 'Token: ' T; printf 'DISCORD_BOT_TOKEN=%s\n' "$T" >> "$LOCALAPPDATA/hermes/.env"; unset T
    ```
- Non-secret identifiers (Application ID / client ID, user ID, server/guild ID) are fine to pass in chat.
- If the user pastes a token into chat anyway, do not echo it back: write it straight into `.env` (replace the existing line, never append a second one), verify it against the provider API, and tell them to reset the token on the provider side once the connection is confirmed — the transcript is persisted in `state.db`.
- After the token lands, do the rest yourself: enable the platform (see below), set the allowlist, restart, verify.

## Enabling in config.yaml

Settings go in `config.yaml`, secrets in `.env` — never the reverse. Do not hand-edit `config.yaml`:
```bash
hermes config set gateway.platforms.discord.enabled true
hermes config set gateway.platforms.discord.extra.allow_from '["<user id>"]'
hermes config set gateway.platforms.discord.extra.allow_admin_from '["<user id>"]'
hermes gateway restart
```
`allow_from` restricts who may talk to the bot at all; `allow_admin_from` + `user_allowed_commands` gate slash commands for non-admins. With no admin list, every allowed user is unrestricted. Default posture for a personal install: allow only the user's own account.

## The user's browser is not your browser

`browser_exec` runs its own browser session with its own profile. A user logged into a portal in *their* Firefox/Edge is **not** logged in to your session, and a screenshot they paste of a logged-in portal page is their window, not yours. So:

- Do **not** announce "the page is ready for you to log in" in your session as a handoff — first verify with `js('document.body.innerText')` whether the session shows `Log In` or the user's account.
- For a portal that needs the user's login (Discord Developer Portal, Azure AD app registration, Slack API site): have the user click through the few creation steps **in their own logged-in window** while you give exact click paths, then take over the config side. That split is faster and safer than chasing login state.
- Never type a password or 2FA into a login form; QR / passkey is a fine suggestion to hand back to the user.

## Discord specifics

- Bot creation: Developer Portal → `+ Create` → name → accept terms → **Bot** tab.
- **MESSAGE CONTENT INTENT must be ON** (Bot → Privileged Gateway Intents → save). Without it Discord refuses the connection. Docs list **SERVER MEMBERS INTENT as required too** (it resolves usernames in `*_ALLOWED_USERS`); PRESENCE is the only optional one.
- Leaving **Public Bot** OFF will not save unless Installation → default authorization link is set to `None` (`Aplicativos privados não podem ter um link de autorização padrão`). Simplest: keep Public Bot ON — the install link is only as public as the person holding it.
- `Reset Token` shows the token once; the user copies it. **Application ID** (General Information) is public — needed to build the invite URL: `https://discord.com/oauth2/authorize?client_id=<app id>&scope=bot%20applications.commands&permissions=<perms>`. Compute a least-privilege `permissions` integer in your head only via a tool, not from memory; view/send/history/attach/threads lands around `309238037568`.
- Sanity-check a token before touching config: `curl -H "Authorization: Bot $DISCORD_BOT_TOKEN" https://discord.com/api/v10/users/@me` → 200 with the bot user (its `id` equals the Application ID).
- A bot can only DM a user who **shares a guild** with it — a private server containing both is the minimum viable setup.
- Allowlist needs the numeric Discord user ID: developer mode ON → right-click own avatar → Copy User ID.
- Discord voice channels work too (see the voice-mode docs), file uploads default to 10 MiB per platform audio upload limits.

## Choose the platform by reachability first, then by setup cost

Ask what the host can expose **before** walking into a portal. Teams, webhooks and A2A are inbound: the provider calls an HTTPS URL on this machine. Discord, Telegram, Slack (Socket Mode), Signal, IRC and Matrix are outbound — the adapter dials out, so a laptop behind NAT works with no public endpoint.

**Before comparing platforms at all, check whether the ask is a chat bot or just "my agent from my phone".** When the user wants their own assistant on their phone (and maybe on a second machine too), a bot is the worst-fitting answer: the content sits on a third-party server with no E2E, and each machine needs its own app/token. Offer `hermes webapp` over Tailscale (or SSH + TUI for administration) alongside it — the full comparison, procedures and Windows pitfalls are in `references/remote-access.md`. State the rule plainly to the user: patient data, SEI documents and procurement material never travel through a chat platform adapter, only through a tailnet-reached local surface.

- **Microsoft Teams** needs an Azure AD app registration in the tenant (admin consent in a corporate tenant is usually out of reach for a normal user) **plus a public HTTPS `/api/messages` endpoint** on port `3978` behind a tunnel or reverse proxy that must stay up. A bot with terminal access, on a corporate machine, with an inbound port is the *most* exposed configuration available — if the user is worried about a Discord bot, Teams is strictly worse. Say this up front instead of starting the setup.
- **Slack** — Socket Mode avoids the public endpoint; still needs app-approval in the workspace.
- **Telegram** — fastest overall: BotFather → token, no intents, no endpoint.

## When the phone number is the blocker (paid SMS, no account)

Separate two things before redesigning anything: creating a **bot** with BotFather costs nothing
and needs no SMS — the paid verification only appears when Telegram has to verify a **number**
(new account, or re-verification). If the user already has Telegram on a phone or desktop, the
login code can arrive in-app or by "call me", so the bot route is still open.

If there is no account and they will not pay, pick in this order:

1. **Discord** — email-only signup, works from phone and desktop, outbound adapter.
2. **Slack** — free workspace, Socket Mode, more clicks than Discord.
3. **Matrix** — no phone number, self-hostable.
4. **WhatsApp** — QR pairing with the number they already have; costs no SMS but couples the
   agent to their personal account (ban/instability risk) — say that out loud.
5. **No messenger at all** — enable the webapp (port 9120) plus dashboard (9119) and reach it
   over Tailscale. Zero third-party account, zero phone; the right answer when the ask is
   "my agent anywhere" and not "a chat bot".

Never present Teams as the fallback for an account problem: it adds Azure AD registration and a
public HTTPS endpoint on top of the same corporate constraints.

When the objection is "a bot with my terminal is risky", the answer is not a different platform but `platform_toolsets` — narrow that channel to read-only capability and keep the bot:
```yaml
platform_toolsets:
  telegram: [web, vision, skills, todo]
```

## Reading config.yaml without PyYAML

`python` on a stock host often has no `yaml` module. Do not pipe a heredoc through python to inspect config; use `grep`/`awk` on the section, or `hermes config get <key>`. Reserve python for cases where a real parser is installed.
