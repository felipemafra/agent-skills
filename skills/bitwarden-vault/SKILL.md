---
name: bitwarden-vault
description: "Bitwarden CLI (`bw`) e daemon (`bw serve`): instalar, logar por API key, desbloquear com segurança e buscar itens sem vazar segredos no contexto do agente."
version: 1.0.0
license: GPL-3.0
platforms: [windows, linux, macos]
tags: [bitwarden, senhas, vault, credenciais, bw, 2fa]
---

# Cofre Bitwarden pelo CLI (`bw`)

## Quando usar

Quando faltar uma credencial que não está no `.env` do projeto, quando o usuário pedir para instalar/configurar o `bw`, ou quando uma automação/página exigir login e a senha estiver no cofre.

## Regra dura: a senha mestra nunca passa pelo agente

**Nunca pedir, aceitar ou digitar a senha mestra** — nem no chat, nem em comandos executados pelo agente.
Motivo: tudo o que entra na conversa ou no `stdout` pode ser gravado em histórico/logs do agente. O desbloqueio é sempre executado pelo **usuário, no terminal dele**; o agente consome apenas o `BW_SESSION` resultante ou consulta o daemon local `bw serve`.

Se o usuário oferecer a senha no chat, recuse educadamente e oriente-o a rodar `bw unlock --raw` diretamente no terminal dele.

## 1. Instalar o Bitwarden CLI (`bw`)

- **Windows (winget):**
  ```powershell
  winget install --id Bitwarden.CLI --exact --accept-package-agreements --accept-source-agreements --silent
  ```
- **macOS (Homebrew):**
  ```bash
  brew install bitwarden-cli
  ```
- **Linux (npm ou binário oficial):**
  ```bash
  npm install -g @bitwarden/cli
  ```

Valide com `bw --version`.

## 2. Login sem senha (API Key)

Configure `BW_CLIENTID` e `BW_CLIENTSECRET` no ambiente (ou `.env` local) e execute:

```bash
bw login --apikey
```

Valide com `bw status` (deve retornar `"status": "locked"` e o `userEmail` da conta).

## 3. Desbloquear (passo do usuário)

O usuário executa no próprio terminal:

```bash
# Linux / macOS
export BW_SESSION="$(bw unlock --raw)"

# Windows (PowerShell)
$env:BW_SESSION = bw unlock --raw
```

Ou sobe o daemon local `bw serve` (recomendado para automações sem expor segredos no `stdout`):

```bash
bw serve --port 8087
```

## 4. Buscar itens sem vazar segredos no contexto

Use o script auxiliar `scripts/bwfind.py` para localizar itens pelo nome ou URI **sem imprimir `password` nem `totp`**:

```bash
python scripts/bwfind.py <termo>
python scripts/bwfind.py --uri <dominio>
```

Variável opcional: `BW_SERVE_URL` (padrão `http://localhost:8087`).

## Boas práticas de segurança

1. **Nunca imprima senhas ou tokens TOTP no `stdout`** durante execuções do agente.
2. Prefira ler credenciais diretamente no código/script que vai usá-las (via API do `bw serve` ou `bw get password <id>` atribuído direto a uma variável em memória), sem passar pelo texto da conversa.
3. Mantenha `BW_SESSION` fora de arquivos versionados (`.gitignore`).
