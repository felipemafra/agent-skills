---
name: sei-brasil
description: "Operação do SEI 4.x (Sistema Eletrônico de Informações): login, leitura de caixa, busca, edição de documentos e envio de processos."
version: 1.0.0
license: GPL-3.0
platforms: [windows, linux, macos]
tags: [sei, processos, govbr, edicao, automacao, playwright, cdp]
related_skills: [anonimizacao-lgpd, bitwarden-vault]
---

# SEI 4.x (Sistema Eletrônico de Informações)

Skill agnóstica de agente para operar o SEI 4.x via navegador (Playwright ou Chrome DevTools Protocol / CDP).

## Configuração (variáveis de ambiente)

Configure antes de rodar os scripts:

- `SEI_URL`: URL base da instância do SEI (ex.: `https://sei.orgao.gov.br`).
- `SEI_ORGAO`: sigla do órgão no seletor de login (quando aplicável).
- `SEI_CDP_PORT`: porta do Chromium/Chrome em modo debug (padrão `9333`).
- `SEI_CDP_MATCH`: trecho da URL para localizar a aba aberta do SEI (padrão `sei`).

## Skills recomendadas

- **`bitwarden-vault`**: para obter usuário/senha sem expor credenciais no histórico do agente.
- **`anonimizacao-lgpd`**: rode `--check` e anonimize documentos com dados pessoais **antes** de enviar qualquer conteúdo para o LLM.

## Regras de segurança e operação

1. **Nunca envie dados pessoais (PII) brutos ou documentos sigilosos para o LLM** — use `anonimizacao-lgpd` antes de ler processos restritos.
2. **Nunca peça senha no chat** — use variáveis de ambiente ou `bitwarden-vault` (`bw serve`).
3. **Confirmação antes de ações irreversíveis:** sempre confirme com o usuário antes de assinar, enviar processo para outra unidade, concluir processo ou alterar nível de acesso.

## Scripts disponíveis (`scripts/`)

| Script | Função |
|---|---|
| `sei_cdp.py` | Executa JavaScript na aba aberta do SEI via CDP (`127.0.0.1:$SEI_CDP_PORT`). |
| `cdp_tabs.py` | Lista, abre ou fecha abas no navegador conectado via CDP. |
| `sei_login_listar.py` | Faz login via Playwright e lista processos da caixa de entrada. |
| `caixa_para_csv.py` | Exporta a tabela da caixa de processos para CSV. |
| `emails_para_pdf.py` | Converte e-mails/threads em PDF formatado para juntada no SEI. |
| `pdf_streams.py` | Inspeciona/extrai streams de PDFs gerados pelo SEI. |
