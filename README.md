# agent-skills

Coleção de skills agnósticas de agente focadas em segurança, privacidade (LGPD) e produtividade.

## Skills disponíveis

| Skill | Descrição | Caminho |
|---|---|---|
| `bitwarden-vault` | Uso seguro do Bitwarden CLI (`bw`) e daemon (`bw serve`) sem expor a senha mestra ou segredos no contexto do agente. | [`skills/bitwarden-vault`](skills/bitwarden-vault) |
| `anonimizacao-lgpd` | Detecção e anonimização determinística de dados pessoais (PII) em PDF, DOCX, HTML e TXT antes do envio para LLMs. | [`skills/anonimizacao-lgpd`](skills/anonimizacao-lgpd) |
| `sei-brasil` | Operação agnóstica do SEI 4.x (login, caixa, busca, edição e envio de processos via Playwright/CDP). | [`skills/sei-brasil`](skills/sei-brasil) |
| `diretrizes-operacionais` | Protocolo agnóstico de trilhas (A/B/C/D), calibração de falhas e economia de contexto para agentes. | [`skills/diretrizes-operacionais`](skills/diretrizes-operacionais) |

## Instruções para Agentes (Como importar)

Se o usuário pediu para importar uma ou todas as skills deste repositório:

1. **Identifique a skill desejada** na tabela acima (`skills/<nome-da-skill>/`).
2. **Copie a pasta completa** `skills/<nome-da-skill>/` (incluindo `SKILL.md` e `scripts/`, se houver) para o diretório de skills do seu ambiente (ex.: `~/.gemini/config/skills/<nome-da-skill>/`, `~/.claude/skills/<nome-da-skill>/`, ou o diretório equivalente do agente).
3. **Leia o `SKILL.md`** da skill importada para verificar dependências opcionais (ex.: `bw` CLI para `bitwarden-vault`, `pdftotext` para `anonimizacao-lgpd`) e informe o usuário se algo precisar ser instalado.
4. **Não copie** arquivos de exemplo ou dados pessoais para dentro do repositório; configurações locais devem ficar em variáveis de ambiente ou fora da pasta da skill.

## Licença

GPL-3.0
