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
| `architecture-diagram` | Dark-themed SVG architecture/cloud/infra diagrams as HTML. | [`skills/architecture-diagram`](skills/architecture-diagram) |
| `biblioteca-skills-publica` | Publicar skills anonimizadas e agnósticas de agente. | [`skills/biblioteca-skills-publica`](skills/biblioteca-skills-publica) |
| `github` | GitHub via gh CLI: PRs, issues, reviews, repos, auth. | [`skills/github`](skills/github) |
| `google-workspace` | Gmail, Calendar, Drive, Docs, Sheets via gws CLI or Python. | [`skills/google-workspace`](skills/google-workspace) |
| `hermes-agent` | Use, configure, theme, extend, and orchestrate Hermes Agent. | [`skills/hermes-agent`](skills/hermes-agent) |
| `himalaya` | Himalaya CLI: IMAP/SMTP email from terminal. | [`skills/himalaya`](skills/himalaya) |
| `maps` | Geocode, POIs, routes, timezones via OpenStreetMap/OSRM. | [`skills/maps`](skills/maps) |
| `microsoft-office` | Create, read, and edit Word, PowerPoint, and Excel files. | [`skills/microsoft-office`](skills/microsoft-office) |
| `p5js` | p5.js sketches: gen art, shaders, interactive, 3D. | [`skills/p5js`](skills/p5js) |
| `pdf` | PDF files: create, read, merge, fill, OCR, edit text. | [`skills/pdf`](skills/pdf) |
| `repo-publico-sem-pii` | Tornar skill/repo público genérico, sem PII e testado. | [`skills/repo-publico-sem-pii`](skills/repo-publico-sem-pii) |
| `upscaling-fotos-fidelidade` | Ampliar foto sem alterar rostos: fiel ou híbrido. | [`skills/upscaling-fotos-fidelidade`](skills/upscaling-fotos-fidelidade) |
| `arxiv` | Search arXiv papers by keyword, author, category, or ID. | [`skills/arxiv`](skills/arxiv) |
| `ascii-video` | ASCII video: convert video/audio to colored ASCII MP4/GIF. | [`skills/ascii-video`](skills/ascii-video) |
| `baoyu-infographic` | Infographics: 21 layouts x 21 styles (信息图, 可视化). | [`skills/baoyu-infographic`](skills/baoyu-infographic) |
| `blocked-page-recovery` | Recupera página bloqueada (403/429, paywall, WAF, bot wall) e extrai o conteúdo. | [`skills/blocked-page-recovery`](skills/blocked-page-recovery) |
| `browser-automacao-cdp` | Automatizar navegador real via CDP pelo terminal. | [`skills/browser-automacao-cdp`](skills/browser-automacao-cdp) |
| `claude-code` | Delegate coding to Claude Code CLI (features, PRs). | [`skills/claude-code`](skills/claude-code) |
| `claude-design` | Design one-off HTML artifacts (landing, deck, prototype). | [`skills/claude-design`](skills/claude-design) |
| `codebase-inspection` | Inspect codebases w/ pygount: LOC, languages, ratios. | [`skills/codebase-inspection`](skills/codebase-inspection) |
| `codex` | Delegate coding to OpenAI Codex CLI (features, PRs). | [`skills/codex`](skills/codex) |
| `competitor-news-monitor` | Watch named companies for material news; cited digests. | [`skills/competitor-news-monitor`](skills/competitor-news-monitor) |
| `computer-use` | Drive the desktop background-first; escalate on signal. | [`skills/computer-use`](skills/computer-use) |
| `consulta-processual-judicial` | Consultar processo judicial por número ou CPF. | [`skills/consulta-processual-judicial`](skills/consulta-processual-judicial) |
| `document-to-action-items` | Extract cited obligations, deadlines, tasks from documents. | [`skills/document-to-action-items`](skills/document-to-action-items) |
| `dogfood` | Exploratory QA of web apps: find bugs, evidence, reports. | [`skills/dogfood`](skills/dogfood) |
| `gestao-assinaturas-streaming` | Cancelar, reassinar e comparar planos de streaming. | [`skills/gestao-assinaturas-streaming`](skills/gestao-assinaturas-streaming) |
| `google-drive-reorganizacao` | Reorganizar pastas do Google Drive em lotes. | [`skills/google-drive-reorganizacao`](skills/google-drive-reorganizacao) |
| `grounded-citations` | Ground answers and documents in cited, verifiable sources. | [`skills/grounded-citations`](skills/grounded-citations) |
| `hermes-custo-latencia` | Diagnóstico de lentidão/custo: medir e cortar tokens por chamada. | [`skills/hermes-custo-latencia`](skills/hermes-custo-latencia) |
| `humanizer` | Humanize text: strip AI-isms and add real voice. | [`skills/humanizer`](skills/humanizer) |
| `live-status-board` | Quadro de status local ao vivo para trabalho em andamento. | [`skills/live-status-board`](skills/live-status-board) |
| `local-llm-hardware-fit` | Escolher e rodar LLM local conforme GPU/RAM da maquina. | [`skills/local-llm-hardware-fit`](skills/local-llm-hardware-fit) |
| `manim-video` | Manim CE animations: 3Blue1Brown math/algo videos. | [`skills/manim-video`](skills/manim-video) |
| `meeting-action-items` | Turn meeting notes into cited decisions, owners, tickets. | [`skills/meeting-action-items`](skills/meeting-action-items) |
| `obsidian` | Read, search, create, and edit notes in the Obsidian vault. | [`skills/obsidian`](skills/obsidian) |
| `onenote-to-drive-export` | Extract OneNote pages' attachments/images to Drive. | [`skills/onenote-to-drive-export`](skills/onenote-to-drive-export) |
| `popular-web-designs` | 54 real design systems (Stripe, Linear, Vercel) as HTML/CSS. | [`skills/popular-web-designs`](skills/popular-web-designs) |
| `product-price-monitor` | Watch product, flight, or listing prices; alert on target. | [`skills/product-price-monitor`](skills/product-price-monitor) |
| `requesting-code-review` | Pre-commit review: security scan, quality gates, auto-fix. | [`skills/requesting-code-review`](skills/requesting-code-review) |
| `sdlc-review` | Review Kanban handoffs and route verified outcomes. | [`skills/sdlc-review`](skills/sdlc-review) |
| `simplify-code` | Parallel 4-agent cleanup of recent code changes. | [`skills/simplify-code`](skills/simplify-code) |
| `songwriting-and-ai-music` | Songwriting craft and Suno AI music prompts. | [`skills/songwriting-and-ai-music`](skills/songwriting-and-ai-music) |
| `spike` | Throwaway experiments to validate an idea before build. | [`skills/spike`](skills/spike) |
| `systematic-debugging` | 4-phase root cause debugging: understand bugs before fixing. | [`skills/systematic-debugging`](skills/systematic-debugging) |
| `test-driven-development` | TDD: enforce RED-GREEN-REFACTOR, tests before code. | [`skills/test-driven-development`](skills/test-driven-development) |
| `text-to-image-free` | Geração de imagem a partir de texto, grátis e sem API key (Pollinations.ai). | [`skills/text-to-image-free`](skills/text-to-image-free) |
| `weekly-review-planning` | Weekly reset: commitments, stalled work, next-week plan. | [`skills/weekly-review-planning`](skills/weekly-review-planning) |

## Instruções para Agentes (Como importar)

Se o usuário pediu para importar uma ou todas as skills deste repositório:

1. **Identifique a skill desejada** na tabela acima (`skills/<nome-da-skill>/`).
2. **Copie a pasta completa** `skills/<nome-da-skill>/` (incluindo `SKILL.md` e `scripts/`, se houver) para o diretório de skills do seu ambiente (ex.: `~/.gemini/config/skills/<nome-da-skill>/`, `~/.claude/skills/<nome-da-skill>/`, ou o diretório equivalente do agente).
3. **Leia o `SKILL.md`** da skill importada para verificar dependências opcionais (ex.: `bw` CLI para `bitwarden-vault`, `pdftotext` para `anonimizacao-lgpd`) e informe o usuário se algo precisar ser instalado.
4. **Não copie** arquivos de exemplo ou dados pessoais para dentro do repositório; configurações locais devem ficar em variáveis de ambiente ou fora da pasta da 