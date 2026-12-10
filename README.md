# agent-skills

Coleção de skills agnósticas de agente focadas em segurança, privacidade (LGPD), infraestrutura, Windows e produtividade.

## Skills disponíveis

| Skill | Descrição | Caminho |
|---|---|---|
| `bitwarden-vault` | Uso seguro do Bitwarden CLI (`bw`) e daemon (`bw serve`) sem expor a senha mestra ou segredos no contexto do agente. | [`skills/bitwarden-vault`](skills/bitwarden-vault) |
| `anonimizacao-lgpd` | Detecção e anonimização determinística de dados pessoais (PII) em PDF, DOCX, HTML e TXT antes do envio para LLMs. | [`skills/anonimizacao-lgpd`](skills/anonimizacao-lgpd) |
| `sei-brasil` | Operação agnóstica do SEI 4.x: login com adaptador de tela (Playwright), caixa, busca, atribuídos a mim, edição e envio de processos. | [`skills/sei-brasil`](skills/sei-brasil) |
| `diretrizes-operacionais` | Protocolo agnóstico de trilhas (A/B/C/D), calibração de falhas e economia de contexto para agentes. | [`skills/diretrizes-operacionais`](skills/diretrizes-operacionais) |
| `digitalizar-epson-l3250` | Digitalização no Windows via TWAIN/NAPS2 sem privilégios de administrador, junção de PDFs e upload opcional ao Paperless-ngx. | [`skills/digitalizar-epson-l3250`](skills/digitalizar-epson-l3250) |
| `gdrive-fs-loop-cpu` | Diagnóstico de alto uso de CPU/loop no Google Drive para Desktop no Windows (espelhamento vs streaming). | [`skills/gdrive-fs-loop-cpu`](skills/gdrive-fs-loop-cpu) |
| `llm-api-usage-audit` | Auditoria de gastos, billing e consumo de tokens em APIs de LLMs (cache hit/miss, custo por modalidade e runway). | [`skills/llm-api-usage-audit`](skills/llm-api-usage-audit) |
| `orquestracao-multiagente-em-codigo` | Máquina de estados em Python/Pydantic para fluxos multi-etapa com checkpoint, dedupe e validação determinística. | [`skills/orquestracao-multiagente-em-codigo`](skills/orquestracao-multiagente-em-codigo) |
| `podman-pod-local` | Ciclo completo de pods Podman locais no Windows/WSL2 (Quadlet, volumes nomeados, backup e troubleshooting). | [`skills/podman-pod-local`](skills/podman-pod-local) |
| `windows-desempenho-e-logs` | Diagnóstico de desempenho, travamentos e leitura de logs de eventos (WER/Kernel-PnP) no Windows. | [`skills/windows-desempenho-e-logs`](skills/windows-desempenho-e-logs) |
| `windows-dispositivos-drivers` | Diagnóstico de dispositivos, drivers OEM e periféricos HID/touchpad no Windows. | [`skills/windows-dispositivos-drivers`](skills/windows-dispositivos-drivers) |
| `windows-memoria-e-autostart` | Análise de consumo de memória e remoção segura de processos em autostart no Windows. | [`skills/windows-memoria-e-autostart`](skills/windows-memoria-e-autostart) |
| `windows-navegador-padrao` | Verificação e ajuste de navegador padrão e associações HTTP/HTTPS no Windows. | [`skills/windows-navegador-padrao`](skills/windows-navegador-padrao) |

## Instruções para Agentes (Como importar)

Se o usuário pediu para importar uma ou todas as skills deste repositório:

1. **Identifique a skill desejada** na tabela acima (`skills/<nome-da-skill>/`).
2. **Copie a pasta completa** `skills/<nome-da-skill>/` (incluindo `SKILL.md` e `scripts/`, se houver) para o diretório de skills do seu ambiente (ex.: `~/.gemini/config/skills/<nome-da-skill>/`, `~/.claude/skills/<nome-da-skill>/`, ou o diretório equivalente do agente).
3. **Leia o `SKILL.md`** da skill importada para verificar dependências opcionais (ex.: `bw` CLI para `bitwarden-vault`, `pdftotext` para `anonimizacao-lgpd`) e informe o usuário se algo precisar ser instalado.
4. **Não copie** arquivos de exemplo ou dados pessoais para dentro do repositório; configurações locais devem ficar em variáveis de ambiente ou fora da pasta da 