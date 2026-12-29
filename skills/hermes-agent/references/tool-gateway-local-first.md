# Tool Gateway: local/grátis primeiro

Regra do usuário: capability local (ou gratuita) é o padrão. Os backends do Tool Gateway do Nous
Portal (Firecrawl, Browser Use, FAL, Krea, OpenAI TTS/Live, Perplexity, Modal) só entram quando não
existe equivalente local — cada chamada debita o **mesmo saldo** que paga inferência.

## Diagnóstico (uma chamada, sem adivinhar URL)

```bash
hermes portal info    # seção "Tool Gateway": uma linha por capacidade
hermes portal tools   # catálogo com o parceiro de cada backend
```

Saída de referência num host com tudo na nuvem: Web tools / Image generation / OpenAI TTS /
Browser automation = `via Nous Portal`; `Speech-to-text` = `Local faster-whisper`; `Modal execution`
= `local`; vídeo = `not configured`.

## Mapa categoria → chave → valor local

| Capacidade | Chave (conferir com `hermes config get`) | Valor local/grátis | Custo se ficar na nuvem |
|---|---|---|---|
| Browser automation | `browser.cloud_provider` | `""` (vazio) = Chromium local em `browser.executable_path`, perfil real | minuto de sessão + banda de proxy |
| Busca web | `web.search_backend` | `ddgs` (DuckDuckGo, sem chave) | crédito de página (Firecrawl) |
| Extração web | `web.extract_backend` | **não existe backend local** — `curl` só serve para HTML estático | crédito de página |
| Imagem / vídeo | `image_gen.provider` | nada sem GPU/modelo local (Krea/FAL) | por imagem / unidade de vídeo |
| TTS | `tts.provider` | `edge-tts` só se ele aceitar voz inferior | por minuto/token (OpenAI) |
| STT | `stt.provider` | já local (`faster-whisper`) | — |
| Terminal em nuvem | — | já `local` (Modal desligado) | CPU-hora + GiB-hora |

```bash
hermes config set browser.cloud_provider ""
hermes config set web.search_backend ddgs
hermes config get browser.cloud_provider web.search_backend   # reler sempre
```

Alternar categoria a categoria também dá por `hermes tools`. Reverter = gravar `nous` de volta.

## Verificar de fato (não basta a saída do portal info)

- Browser: `browser_exec` abrindo `https://example.com` e lendo `page_info()` — o `workspace` do
  resultado mostra o caminho local, não o da nuvem.
- Busca: `web_search` com `limit=3` e contar os resultados devolvidos; zero resultado atrás de proxy
  corporativo significa voltar ao gateway e dizer que voltou.
- As duas trocas acima passaram a valer **na mesma sessão** (o runtime releu a config na chamada);
  outras chaves de custo (`compression.*`, `agent.*`) só valem na sessão seguinte — testar antes de
  prometer efeito.

## Pitfalls

- Preços por backend **não** estão em URL pública (`portal.nousresearch.com/pricing` e
  `/tool-pricing` dão 404). Não inventar tarifa: usar `hermes portal info` ou o painel logado.
- O painel *Tool Pricing* lista os backends em ordem alfabética e a captura de tela quase sempre corta
  a lista — não afirmar que é exaustiva.
- `ddgs` é grátis mas mais frágil que o Firecrawl (rate limit, WAF, proxy do hospital): perder
  qualidade de busca é o preço da economia, e ele precisa saber disso na mesma frase.
- Não mexer no roteamento sem antes listar o que está na nuvem e qual a alternativa local de cada
  item; trocar às cegas remove capacidade (ex.: browser headless) que ele ainda quer.
