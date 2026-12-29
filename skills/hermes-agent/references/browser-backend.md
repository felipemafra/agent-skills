# Browser backend: which engine, how to point it, and why logins don't copy

`browser_exec` is a **Chromium driven over CDP**. Every option below follows from
that one fact, and every claim here was read off the installed tree or measured,
not assumed.

## 1. Check what can be plugged in before promising an install

- `browser.engine` accepts only `auto` (packaged Chromium) or `lightpanda`
  (headless, fast navigation, no screenshots). `chrome` is read as `auto`.
- `pm/lock.json` ships `chromium` and no other browser engine; there is no
  `hermes pm install firefox`.
- `browser.executable_path` swaps the *binary*, not the protocol — it must be a
  Chromium-family build that answers CDP.
- `browser.use_real_profile` and `browser.cdp_url` are documented as
  Chromium-only in `hermes_cli/config_defaults.py`.

So a Firefox/WebKit driver cannot be wired into `browser_exec`. State that
before offering to install one: "install the driver" reads as a supported
configuration to the user, and a downloaded engine nothing can drive is pure
waste. If the user wants their own Firefox session used, the route is
`computer_use` on their window (see the `computer-use` skill), not a driver.

## 2. Attach `browser_exec` to a real Chromium over CDP

```bash
"C:/Program Files/Google/Chrome/Application/chrome.exe" \
  --user-data-dir="<scratch dir>" --remote-debugging-port=9333 \
  --no-first-run --no-default-browser-check about:blank      # terminal(background=true)
curl -s http://127.0.0.1:9333/json/version                    # "Browser": "Chrome/156…" proves CDP
hermes config set browser.cdp_url "http://127.0.0.1:9333"
```

`js()`, `goto_url()`, `cdp()` then run inside that browser — the visible proof is
`cdp('Network.getAllCookies')` returning that profile's cookies. Restore the
old state when finished: `hermes config set browser.cdp_url ""`.

Chrome ≥136 refuses `--remote-debugging-port` when `--user-data-dir` is the
real default profile. Copying the profile elsewhere satisfies the flag but
breaks the logins (§4) — so this route gives a real Chrome with a throwaway
profile, nothing more.

## 3. `browser.use_real_profile` follows the OS default browser

The source is whatever the shell resolves for `https` (Edge on a machine where
Edge is default), copied to `<HERMES_HOME>/browser-profile` and driven by the
packaged Chromium. There is no key to point it at a different Chromium vendor —
changing the OS default browser IS the switch. `browser.real_profile_pin` only
picks a profile *directory* inside that browser.

If the source browser is running, the copy fails and the session silently
becomes a fresh signed-out browser with a `real_profile_unavailable` note
("… is running and has its profile locked"). Remedies, in order: ask the user
to quit it; `browser.real_profile_autoclose: true` (asks first, kills the tree,
unsaved tabs lost); or `hermes browser close-profile` after explicit approval.

## 4. A cloned Google Chrome profile arrives signed out (App-Bound Encryption)

Chrome ≥127 stores cookies as `v20` App-Bound Encrypted. Copy
`Local State` + `Default/Network/Cookies` into another user-data-dir, launch
`chrome.exe` there, and the cookies do **not** decrypt: measured 73
`google.com` cookies in the copied DB, 5 present after launch, no
`SID`/`SAPISID` → login wall. Edge/Chromium `v10` (DPAPI) cookies do survive a
copy, which is why real-profile mode works there and not for Google Chrome.

Do not burn time on re-copying `Local State`, junction tricks, or extracting
key files — the binding is deliberate. The login-preserving route is §5.

## 5. Login-preserving recipe: a persistent Hermes profile, user logs in once

```bash
hermes config set browser.user_data_dir "<dir>"   # persist cookies between sessions
hermes config set browser.headed true             # visible window for the sign-in
```

Open the provider's login page, hand the keyboard to the USER for password and
2FA (never type credentials, never accept a code in chat), then
`hermes config set browser.headed false`: the cookies live in that dir and later
headless sessions reuse them. Google's automation heuristics may still reject a
first sign-in from a packaged Chromium ("Esse navegador ou app pode não ser
seguro") — when that happens, stop fighting it and drive the user's own browser
window via `computer_use`.

## 6. Windows cleanup ordering

- Kill the browser **before** deleting its copied profile: open SQLite/leveldb
  handles make `rm -rf` fail with "Device or resource busy".
- In git-bash `taskkill //PID …` is rejected (switch mangling). Use
  `powershell -NoProfile -Command "Stop-Process -Name chrome -Force"`.
- A copied profile under scratch holds the user's cookies: delete it when done
  and tell the user it's gone.
