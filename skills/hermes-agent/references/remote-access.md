# Acessar o host Hermes de outro dispositivo (celular, tablet, outra máquina)

"Quero te acessar pelo celular" / "quero escolher você ou o computador do trabalho" / "dá para
usar o TUI por SSH?" — sempre há três rotas, e elas NÃO são equivalentes. Decida pela tabela antes
de escrever qualquer passo a passo.

| Rota | O que é | Serve para | Custo |
|---|---|---|---|
| Bot de chat (Discord/Telegram/Slack) | gateway dialoga com servidor de terceiro | conversar de qualquer lugar, celular fraco | 15 min; conteúdo fica em terceiro, sem E2E |
| `hermes webapp` + Tailscale | workspace do desktop servido pelo gateway, via WireGuard mesh | **conversar do celular** — UI de toque | 30–40 min, sem conta de chat |
| SSH + `hermes --tui` | terminal real na máquina | administrar o host (git, podman, logs, arquivos) | 5 passos com admin local |

Regra de corte: **conteúdo institucional (paciente, SEI, licitação) nunca passa por bot de chat** —
não há E2E e o histórico fica em servidor estrangeiro. Para conversar no celular a resposta é
webapp; SSH é plano B para tablet com teclado físico.

## Fase 0 — diagnosticar antes de prometer

```bash
hermes gateway status                # rodando? PID? serviço?
hermes config get webapp             # enabled/host/port (padrão 127.0.0.1:9120)
hermes config get dashboard          # observabilidade
hermes --help | grep -E 'webapp|serve|dashboard'
tailscale version 2>&1               # instalado?
```

- **"Gateway rodando" ≠ mensagem funciona.** O `.env` sai com todos os `*_BOT_TOKEN` comentados;
  `grep -in 'discord\|telegram\|slack' "$HERMES_HOME/.env" | sed 's/=.*/=<oculto>/'` mostra se é
  comentário (`#`) ou configuração real.
- No Windows, `Get-Service sshd` vazio = OpenSSH **Server** não instalado (o cliente costuma estar,
  porque `C:\WINDOWS\System32\OpenSSH` já vem no PATH). `Get-WindowsCapability -Online` exige
elevação e falha com "requer elevação" numa sessão não-admin — não conclua nada dela.

## Webapp pelo tailnet (rota recomendada)

```bash
hermes config set webapp.enabled true
hermes webapp            # build + gateway + link de sign-in de uso único
hermes webapp --no-open  # imprime o link em vez de abrir navegador
hermes webapp --status   # o gateway está servindo?
```

- Um host por MagicDNS: `https://casa.tailXXXX.ts.net`, `https://trabalho.tailXXXX.ts.net` — é assim
  que se responde "escolher você ou o computador do trabalho" sem inventar app.
- **Bind público sempre exige provedor de autenticação** (senha ou OAuth); `--insecure` virou no-op
  no endurecimento de junho/2026. Prefira `host: 127.0.0.1` + `tailscale serve` na frente: o TLS e a
  identidade do tailnet passam a ser o portão, e o link de uso único cobre o resto.
- Se o tailnet tiver mais de um usuário/dispositivo, defina `dashboard.basic_auth.password` antes de
  expor qualquer coisa — loopback atrás de proxy fica "local" para o Hermes.
- Plano Tailscale Personal é grátis: 6 usuários, dispositivos ilimitados (confira em
  tailscale.com/pricing antes de citar número — mudou de 3/100 em 2025).

## SSH + TUI num host Windows

1. **Instalar o servidor** (PowerShell admin):
   `Add-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0`;
   `Start-Service sshd; Set-Service sshd -StartupType Automatic`
2. **Prender ao loopback + tailnet** em `C:\ProgramData\ssh\sshd_config`:
   `ListenAddress 127.0.0.1` e `ListenAddress 100.x.x.x`, `PasswordAuthentication no`,
   `PubkeyAuthentication yes`. **Nunca `0.0.0.0`** — porta 22 aberta em rede corporativa é incidente,
   e o usuário é o gestor de TIC.
3. **Shell padrão**: `HKLM:\SOFTWARE\OpenSSH` → `DefaultShell` = `powershell.exe`, e de lá
   `hermes --tui`. O TUI é Node/Ink e depende de ConPTY; git-bash/MSYS por baixo piora o PTY.
4. **Chave**: ed25519 gerada no cliente do celular (Termius exporta a pública). Em conta de
   **administrador** o sshd ignora `~/.ssh/authorized_keys` e usa
   `C:\ProgramData\ssh\administrators_authorized_keys` com ACL restrita.
5. **Cliente**: Termius (iOS/Android) ou Blink Shell (iOS). Testar `hermes --tui` e mapear Alt/Tab.

### Armadilhas que custam tempo

- **Tailscale SSH (servidor) não existe no Windows** — só Linux e macOS com `tailscaled` open-source.
  No Windows é OpenSSH comum por cima do tailnet.
- Teclado virtual não tem Alt/Tab/setas; o TUI usa `Alt+K` e overlays de tecla. Sem teclado físico é sofrido.
- ~40–50 colunas no celular em retrato quebram tabela markdown e diff — sinalize isso antes, não depois.
- Sem `tmux` no Windows, queda de rede mata a sessão; **nada se perde**: reconectar e `hermes --continue`
  (a conversa está no `state.db`). É reabertura, não perda.
- SSH no Windows tende a mandar cp850 e transformar acento em lixo: `chcp 65001` +
  `$OutputEncoding = [Text.UTF8Encoding]::new()` no perfil.
- Chave Tailscale expira em ~180 dias por padrão — "parou de funcionar do nada" costuma ser isso.

## Limite institucional (não é detalhe técnico)

Instalar cliente VPN ou abrir porta SSH num notebook corporativo de instituição pública é decisão de
política de segurança, não de configuração: **o agente levanta a objeção e não executa** sem
autorização formal de chefia/TI. Entregue a alternativa que não toca a máquina corporativa (tailnet
só na máquina pessoal + webapp) em vez de seguir o pedido em silêncio.
