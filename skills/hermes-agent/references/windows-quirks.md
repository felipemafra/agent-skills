# Windows-Specific Quirks

Hermes runs natively on Windows (PowerShell, cmd, Windows Terminal, git-bash
mintty, VS Code integrated terminal). Most of it just works, but a handful
of differences between Win32 and POSIX have bitten us — document new ones
here as you hit them so the next person (or the next session) doesn't
rediscover them from scratch.

### Input / Keybindings

**Alt+Enter doesn't insert a newline** — Windows Terminal (and mintty) grab it
for fullscreen before prompt_toolkit sees it. Use **Ctrl+Enter** instead (the
CLI binds it to newline on Windows; raw Ctrl+J does the same, harmlessly).
To inspect how your terminal reports a keystroke, run
`python scripts/keystroke_diagnostic.py` from the repo root.

### Config / Files

**HTTP 400 "No models provided" on first run** — `config.yaml` was saved with
a UTF-8 BOM (Notepad does this). Re-save as UTF-8 without BOM;
`hermes config edit` writes correctly.

### PM / Tools Directory

**`hermes pm install` fails renaming `tools/<pkg>-<ver>-win32-x64` to `.previous-...` with
WinError 5 (access denied), and `hermes pm doctor` dies with the same `PermissionError` while
listing that directory.** The package is downloaded (hundreds of MB) and then thrown away, so
the warning `install out of sync (node: not installed or outdated)` never clears. Mechanism: a
previous install run under another account (SYSTEM/service or an elevated child) left the
directory with a DACL that denies even `FILE_LIST_DIRECTORY` to the current user — `ls`,
`Get-Acl` and `takeown` all refuse, and no non-elevated delete/rename can touch it.

Diagnose before re-installing: `ls -la tools/` shows every sibling normally while the one
package directory is unreadable; `hermes pm doctor` traceback ends in `_entry_listing(...)` with
`'\\\\?\\C:\\...\\tools\\node-...'`.

Fix requires one elevated pass. Write a `.bat` (heredoc/quoting through bash loses the
backslashes) and launch it through UAC — the user only has to click Yes:

```bat
takeown /f "%DIR%" /r /d y >> "%LOG%" 2>&1
icacls "%DIR%" /reset /t /c >> "%LOG%" 2>&1
rmdir /s /q "%DIR%" >> "%LOG%" 2>&1
if exist "%DIR%" (echo RESULTADO: AINDA_EXISTE >> "%LOG%") else (echo RESULTADO: REMOVIDO >> "%LOG%")
```

```bash
powershell.exe -NoProfile -Command "Start-Process -Verb RunAs -FilePath 'C:\path\fix-node.bat' -Wait"
```

Then re-run `hermes pm install` unelevated, and prove it with `tools/<pkg>/node.exe -v`,
`hermes pm doctor` (every required package `✓`) and a real `hermes --tui` smoke test — the
warning disappears from `hermes config get` / `hermes sessions list` output once the sync receipt
is current.

### `execute_code` / Sandbox

**WinError 10106** from the sandbox child process — it can't create an
`AF_INET` socket. Root cause is usually Hermes's env scrubber dropping
`SYSTEMROOT`/`WINDIR`/`COMSPEC` (Python's `socket` needs `SYSTEMROOT` to find
`mswsock.dll`), not a broken Winsock LSP. The `_WINDOWS_ESSENTIAL_ENV_VARS`
allowlist in `tools/code_execution_env.py` covers it; if you still hit it,
echo `os.environ` inside an `execute_code` block to confirm `SYSTEMROOT` is set.

### Testing on Windows

Prepare the checkout through PM first. With its Python 3.14, build an independent
test environment at a fresh path:

```powershell
python -m pm.build_env --source . --out .venv --group dev --group test
```

The output must not exist. Before regeneration, stop its processes and explicitly
remove only that disposable environment. Do not install into the application
payload or modify a selected dependency generation.

Run the canonical runner through Git Bash:

```bash
scripts/run_tests.sh tests/foo/test_bar.py -v --tb=short
```

The runner discovers `.venv/Scripts/python.exe`, clears credentials and
`PYTHONPATH`, and isolates each test file. For an external test environment,
set `HERMES_PYTHON` to its Python executable. PM shell activation alone does
not supply pytest after the runner clears `PYTHONPATH`.

### Path / Filesystem

**A newly installed CLI is invisible to the running session.** `winget install` writes the new
directory into the user/machine PATH in the registry, but the already-running Hermes process keeps
the environment it started with — `command -v <tool>` says not found while the tool is installed.
Prove it landed without restarting: run a child that re-reads the registry, e.g.
`powershell -NoProfile -Command '$env:Path=[Environment]::GetEnvironmentVariable("Path","User")+";"+[Environment]::GetEnvironmentVariable("Path","Machine"); <tool> --version'`.
Then say "needs a restart" instead of reinstalling. Same rule for `setx`/`[Environment]::SetEnvironmentVariable('Path',…,'User')`.

**`winget --scope user` is not universal.** Portable packages honour it; installer-based ones
(tesseract, many MSIs) report `Nenhum instalador aplicável encontrado` and then succeed without
`--scope`, landing under `%LOCALAPPDATA%\Programs\<Name>` — which winget does NOT add to PATH. Add
that directory yourself and check the file exists before believing the "Instalado com êxito" line.

**`.cmd`/`.bat` shims placed on a PATH directory are not executed by git-bash** — a full path
(`"$dir/pdfinfo.cmd" -v`) works, a bare `pdfinfo` still gives `command not found`. Ship a real
`.exe` on PATH (or add the directory holding it), not a wrapper script, when the command must be
callable from `terminal` and from Python `subprocess` too.

**Line endings.** Git may warn `LF will be replaced by CRLF`. Cosmetic — the
repo's `.gitattributes` normalizes. Don't let editors auto-convert committed
POSIX-newline files to CRLF.

**Forward slashes work almost everywhere.** `C:/Users/...` is accepted by
every Hermes tool and most Windows APIs. Prefer forward slashes in code
and logs — avoids shell-escaping backslashes in bash.

