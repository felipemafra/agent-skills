---
name: local-llm-hardware-fit
description: "Escolher e rodar LLM local conforme GPU/RAM da maquina."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [llm, local, ollama, vram, hardware, quantizacao]
---

# Escolher LLM local para uma máquina

## When to Use

"Qual o melhor modelo para rodar localmente neste computador?", "cabe um 14B aqui?", montar o
Ollama/LM Studio de uma máquina, ou decidir se vale usar modelo local como provider do Hermes.

## Regra de ouro

O que decide não é o parâmetro do modelo, é a **memória onde os pesos cabem** e a **banda** dela:
VRAM da GPU (se houver) ou RAM do sistema quando só há iGPU/CPU. Antes de recomendar, **medir** a
máquina — nunca responder de memória do que o usuário tem em casa:

```powershell
# CPU/RAM/GPU — escrever em .ps1 e rodar com -File (o bash come os $ do -Command)
Get-CimInstance Win32_Processor | Select Name,NumberOfCores,NumberOfLogicalProcessors
[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)
Get-CimInstance Win32_VideoController | Select Name,AdapterRAM,DriverVersion
```

`AdapterRAM` de iGPU vem ~0,5 GB e **não** é a VRAM real (Radeon/Intel usam RAM do sistema).

## Máquinas do usuário (medidas)

- **Trabalho (HUSE-WK-7710940)** — medido em 09/11/2026: Ryzen 5 PRO 8500GE (6C/12T),
  15,1 GB de RAM, Radeon 740M integrada (sem GPU dedicada, sem VRAM própria), SSD 477 GB.
  Teto prático: **8B Q4** (Qwen3 8B como principal, 4B para resposta rápida) via **Vulkan**.
  Nada de 14B+: cai para swap com Windows + Firefox + SEI abertos. O que está instalado de fato é
  `qwen2.5:3b` Q4_K_M (janela 32k) — serve a script em lote, não a provider do Hermes.
- **Casa (Zeus)** — medido em 13/11/2026: i7-1255U (10C/12T, laptop U-series), 15,7 GB de RAM
  (≈8 GB livres com o desktop carregado), **GeForce MX550 com 2 GB de VRAM**, 178 GB de disco livre.
  Teto prático: **3–4B Q4** como chat local (~8–16 tok/s). 7B Q4 roda a 4–5 tok/s — dá para
  pergunta pontual, não para uso diário. 14B+ não tente. A MX550 **não** salva: com 2 GB ela só
  recebe 4–38 % das camadas e o ganho é nulo ou negativo (medido: CPU puro = mesmo tok/s).

### Medido: Ollama para classificação documental (paperless-ngx, Zeus, 29/11/2026)

Teste pedido pelo usuário para decidir entre DeepSeek na nuvem e LLM local classificando documentos no
paperless. Modelo `qwen3:4b-instruct-2507-q4_K_M` (2,5 GB), Ollama 0.40.19 em modo portátil.

| Requisito do paperless | Resultado em 4B Q4 nesta máquina |
|---|---|
| Tool calling (`tool_choice=required`) | funciona, 134 s no primeiro turno (inclui load) |
| `response_format: json_schema` | funciona (Ollama honra o schema) |
| **Qualidade da classificação** | **4/4 rodadas erradas** |

- Documento trivial (conta de luz com "CONTA DE ENERGIA ELETRICA / Light" na 1ª linha): devolveu
  `correspondent=Claro` e `document_type=Fatura de Cartao` nas quatro rodadas, com tags duplicadas
  (`['energia','energia','financeiro',...]`). Erra sempre, não às vezes — não é ruído de amostragem.
- ~71–82 s por documento de 128 tokens, contexto 4096. Documento de ~3 mil tokens foi **rejeitado**:
  `request (4656 tokens) exceeds the available context size (4096)`. O `num_ctx` padrão é derivado da
  VRAM (`vram-based default context`), e com 2 GB ele fica em 4096 — o paperless manda documento +
  taxonomia e estoura isso.
- `ollama ps`: 86 % CPU / 14 % GPU. Confirma que a MX550 no offload parcial não ajuda.

Veredito medido: **não usar LLM local para classificar documentos** — erra o campo mais importante e
não cabe o contexto. Para embeddings, a rota certa nem é Ollama: o paperless tem backend
`huggingface` em processo (`PAPERLESS_AI_LLM_EMBEDDING_BACKEND=huggingface`), com
`multilingual-e5-base`/`bge-m3` em português, sem serviço extra.

### Medido: qwen2.5:1.5b como offload de tarefas simples (Zeus, 10/12/2026)

Instalado pelo usuário (`qwen2.5:1.5b`, Q4_K_M, 986 MB, janela nativa **32 768**). Teste de
viabilidade de offload, Ollama 0.40.21, num_ctx 4096:

| Tarefa curta | Resultado |
|---|---|
| Extrair JSON (prazo/processo/remetente) | **correto**, 6,6 s, 16 tok/s |
| Classificar documento (1 categoria) | **correto**, 3,1 s |
| Corrigir português | **correto**, 5,4 s |
| Tool calling (1 ferramenta, 1 argumento) | **correto**, 4,5 s |
| `response_format: json_schema` | **honrado**, 5,8 s |
| Regra de três com % (1.847 − 12 % em 3 parcelas) | **errado por 1000×** (R\$ 0,539 em vez de 541,79) |
| Falso pressuposto legal | recusou corretamente |

- Geração 16–30 tok/s no começo da sessão, 22–25 tok/s depois; `ollama ps` 66 %/34 % CPU/GPU
  (a MX550 continua marginal, confirma a nota acima).
- **O que mata não é a janela, é o prefill**: prompt de 7 401 tokens a **24,3 tok/s** = 316 s de
  espera. Um turno do Hermes (sistema + ferramentas ≈ 9k) levaria ~6 min antes de gerar a 1ª palavra.
  Os 157–224 tok/s de prefill vistos em prompts de 50 tokens não escalam.
- **Não serve como provider do Hermes**: janela nativa 32k < piso de 64k (forçar `num_ctx=65536`
  carrega em 13 s e responde, mas só reetiqueta o contexto; o modelo continua de 32k).
- **A economia não existe**: turno simples na nuvem (deepseek-flash off-peak, 9k entrada em cache +
  250 saída) custa US$ 0,00025 — 1 000 turnos/mês ≈ US$ 0,25 (US$ 1,50 se tudo for cache miss).
  Teto de economia: ~US$ 2/mês. Offload de chat local não se paga por custo, só por sigilo/offline.
- Conclusão: local vale como **passo de script em lote** sobre esquema fixo (extração/classificação),
  com conferência humana nas respostas; nunca como o modelo do agente, nem para cálculo ou norma.

### Piloto em comprovantes: onde o local realmente serve

`references/piloto-comprovantes-2026.md` — 58 comprovantes reais de 2026, regex x `qwen2.5:1.5b`
sob o mesmo gate: modelo 50/58 auto-aprovados contra 43/58 do regex, mas **57/57 valores idênticos ao
regex** e 1 362 s contra 0,06 s. Ganho real = só data em documento sem âncora textual (foto/OCR,
data por extenso, recibo sem "valor pago"). Conclusão: usar em **cascata** (regex primeiro, modelo só
no resíduo), nunca como substituto; nunca pedir valor ao modelo quando o texto tem um campo explícito.

### Testar Ollama sem instalar (Windows, descartável)

```bash
curl -sL -o ollama.zip https://github.com/ollama/ollama/releases/latest/download/ollama-windows-amd64.zip
unzip -q ollama.zip -d app && ./app/ollama.exe serve     # 1,7 GB; nada no PATH, sem serviço
```

Desinstalar = matar o processo e apagar a pasta. `winget install Ollama.Ollama` falha com
`stdin is not a tty` neste ambiente — o zip evita isso.

- **`OLLAMA_MODELS` com caminho MSYS quebra o manifesto**: `/tmp/x/models` vira `\\tmp\\x\\models` e o
  pull baixa 2,4 GB de blobs para `C:\tmp\x\models` mas falha com
  `manifest path ... resolves outside manifest directory` (`total blobs: 0` em seguida). Passar
  **caminho nativo** (`OLLAMA_MODELS=C:/tmp/x/models`) resolve. Os blobs já baixados são
  reaproveitados no segundo pull porque o caminho efetivo coincide.
- `ollama.exe` chamado de um shell em que o PATH não inclui a pasta precisa do caminho completo; e o
  servidor herda o `OLLAMA_MODELS` do seu próprio processo, não do cliente que faz o pull.

## Faixas (revisar a cada ~6 meses; os nomes de modelo envelhecem rápido)

| Onde roda | Escolha | Observação |
|---|---|---|
| só CPU/iGPU | 8B Q4_K_M (~5 GB) | 4B Q4 para resposta rápida com o resto do sistema ocupado |
| 8 GB VRAM | 8B Q4 inteiro na GPU | ~30–50 tok/s |
| 12 GB | 14B Q4 (~9,3 GB) | salto real de qualidade; ~21 tok/s numa 3060 |
| 16 GB | **MoE ~20B** (gpt-oss 20B, ~14 GB, ~3,6B ativos) | melhor custo/benefício; 14B fica como 2º para contexto longo/código |
| 24 GB | 30B-A3B Q5 ou denso 24B | qualidade de 30B com velocidade de 3B |
| 32 GB+ | 32B Q5 com contexto longo | 70B só a partir de ~45 GB |

- **MoE é o truque para hardware modesto**: muito parâmetro total, poucos ativos por token — pesa na
  memória, mas roda na velocidade do subconjunto ativo.
- Quantização padrão: **Q4_K_M**; subir para Q5/Q6 só quando sobra VRAM.
- Deixar 4–6 GB livres para o SO e para o próprio agente (browser + SEI + Ollama no mesmo PC).
- Nada de swap: modelo maior que a memória disponível cai para disco e fica inutilizável.

## Runtimes

- **Ollama** (`ollama run <modelo>`) é o caminho curto; **LM Studio** quando o usuário quer GUI.
- iGPU **Radeon (RDNA3, ex. 740M)**: usar backend **Vulkan** — ROCm não cobre essas APUs; sem Vulkan
  a inferência cai para CPU puro.
- NVIDIA: CUDA padrão; conferir `nvidia-smi` para a VRAM real antes de escolher a faixa.

## Usar como provider do Hermes

Ollama expõe endpoint compatível com OpenAI (`http://localhost:11434/v1`) e o Hermes aceita
`provider`/`base_url` apontando para ele. **Dizer a verdade ao usuário**: para trabalho agêntico
(navegar SEI, encadear ferramentas, aplicar marcador em lote) um 8–14B local erra o encadeamento e
não substitui um modelo de nuvem; local vale para rascunho, uso offline e material sigiloso.

### Piso de contexto: 64k, sem exceção

O Hermes recusa qualquer modelo com janela < 64 000 tokens (`_enforce_minimum_context` em
`agent/agent_init.py`, `MINIMUM_CONTEXT_LENGTH`). A mensagem de erro é
`has a context window of N tokens, which is below the minimum 64,000`. Consequências que custam tempo:

- **Antes de configurar o alias, conferir a janela nativa do modelo.** Família Qwen2.5 é 32k —
  nunca serve como provider do Hermes, por mais rápido que rode. Qwen3 (262k), Llama 3.2 (128k) e
  Gemma 3 (128k) passam. Não existe chave para baixar o piso.
- **`model.context_length`/`ollama_num_ctx` não resolvem janela pequena de verdade** — só reetiquetam;
  o modelo quebra no runtime. Só use quando o servidor serve menos que a janela real do modelo.
- **64k de KV cache decide a escolha.** Num 4B (36 camadas, 8 KV heads, head_dim 128) 64k em f16 ≈
  9,6 GB e em `q8_0` ≈ 4,8 GB — mais os pesos. Em 16 GB de RAM isso não cabe: medido 8,2 GB
  residentes → swap → **0,22 tok/s de prefill**. Modelo pequeno NÃO é sinônimo de janela barata.
- Por isso, em máquina de 16 GB sem GPU real, a resposta honesta costuma ser "modelo local não serve
  como provider do Hermes" — e sim como chat avulso no Ollama, sem alias.

### "Dá para delegar tarefas ao modelo local?" — `delegate_task` não é a porta

`delegate_task` abre uma sessão Hermes inteira (herda o modelo do pai ou
`delegation.provider`/`model` do config), então cai no mesmo piso de 64k. Modelo de 32k — Qwen2.5
inteira, Llama 3.1 8B — **nunca** vira subagente, por mais rápido que rode. O que sobra é script
chamando `/v1/chat/completions` direto: sem piso de contexto e sem o prompt de sistema do agente
(~9k tokens) em cada chamada.

Medido (Ryzen 5 PRO 8500GE, iGPU 740M, `qwen2.5:3b` Q4): prefill 106 tok/s em 1,2k tokens, geração
15 tok/s, e classificar 4 objetos de processo em 4 categorias fixas em **2,3 s com 3/4 acertos**
(errou "ausência de pontos de rede/switch" como "outros" em vez de infra). Perfil: bom para rotular
lote sobre esquema fixo, inútil para ler documento inteiro (20k tokens de prefill ≈ 3 min) e para
encadear ferramentas.

Antes de prometer qualquer coisa, sondar o que está no ar em vez de perguntar ao usuário:

```bash
curl -s http://127.0.0.1:11434/v1/models                                # o que existe de fato
curl -s http://127.0.0.1:11434/api/show -d '{"model":"<m>"}'          # model_info.context_length
```

E medir **prefill** (prompt longo, saída curta) e **geração** (saída longa) em testes separados: um
número único, colhido de prompt de 50 tokens, mente sobre o custo real de um turno agêntico.

### Alias no Hermes (quando o modelo passa no piso)

```bash
hermes config set model_aliases.local.model "qwen3:4b-instruct-2507-q4_K_M"   # avisa "not a recognized config key" mas grava certo
hermes config unset model_aliases.local                                     # remover
hermes chat -Q -m local -q "Responda apenas: funcionando"                   # teste ponta a ponta
```
O alias com `base_url` próprio autentica pela própria URL; em `localhost` não precisa de chave.

## Como medir antes de prometer velocidade

```bash
ollama run <modelo> --verbose "<prompt>"   # imprime eval rate, prompt eval rate, load duration
ollama ps                                  # CONTEXT servido e divisão CPU/GPU (ex.: 92%/8% CPU/GPU)
```

- **eval rate** = geração (o que o usuário sente); **prompt eval rate** = prefill (custo do prompt do
  sistema do Hermes, que é grande — some minutos por turno se estiver abaixo de ~50 tok/s).
- `load duration` de 2+ minutos e `PROCESSOR` mostrando quase tudo em CPU com CONTEXT alto são sinal
  de swap, não de modelo pesado.
- **Medir memória com `AvailableMBytes`, e checar overcommit antes de tudo.** `FreePhysicalMemory`
  (KB) engana: numa máquina saudável ele fica perto de zero porque o Windows usa a RAM como cache.
  Ler `(Get-CimInstance Win32_PerfRawData_PerfOS_Memory).AvailableMBytes` depois de
  `ollama stop <modelo>`, e comparar o **commit** (`TotalVirtualMemorySize - FreeVirtualMemory`) com
  a RAM física: commit maior que a RAM significa que a máquina já pagina, e aí nenhum modelo cabe —
  o diagnóstico e a limpeza vêm antes (`windows-memoria-e-autostart`).
- **Não confundir "liberar RAM" com "cabe modelo local".** Limpar inicialização devolve 1–3 GB e não
  resolve o KV cache de 64k: o veredito continua sendo não, e prometer o contrário depois da limpeza
  quebra a confiança na medição.
- Divisão CPU/GPU em `ollama ps` é o teste barato de offload: se a GPU fica com <40 % das camadas, ela
  não está ajudando. `OLLAMA_NUM_GPU=0` como controle mostra se o offload parcial atrapalha.

## Limpar o que foi instalado

Depois de um teste que não vai ficar, liberar de verdade (senão sobram serviço residente, alias que
aponta para modelo inexistente e variáveis de ambiente):

```bash
export PATH="$PATH:$LOCALAPPDATA/Programs/Ollama"   # winget instala fora do PATH do bash
for m in $(ollama list | awk 'NR>1{print $1}'); do ollama rm "$m"; done
powershell -NoProfile -Command 'Get-Process ollama,"ollama app" -ErrorAction SilentlyContinue | Stop-Process -Force'
hermes config unset model_aliases.<nome>
```
- `taskkill //IM` falha no git-bash (MSYS mangia a barra) — usar `Stop-Process` via PowerShell.
- Variáveis criadas com `setx` ficam no perfil do usuário mesmo após apagar os modelos; remover com
  `[Environment]::SetEnvironmentVariable("OLLAMA_...",$null,"User")`.
- Conferir `du -sh ~/.ollama` (~26 KB = vazio) e perguntar antes de desinstalar o app (~3 GB, inicia
  com o Windows).

## Dimensionar para muitos usuários (servidor, não estação)

Quando a pergunta deixa de ser "cabe nesta máquina?" e passa a ser "quantas pessoas atendem
simultaneamente?", as contas mudam: **peso do modelo é o item fácil; KV cache é o que limita**.

- Sessões simultâneas ≈ usuários ativos no pico × **0,10–0,15**. Gerações simultâneas ≈ sessões × 0,5.
- VRAM ≈ parâmetros × bytes/parâmetro (FP8 = 1, 4 bits ≈ 0,5) **+ KV cache × contexto × sessões**.
  70B em FP8 ≈ 70 GB: não cabe em 48 GB, cabe em 80 GB, respira em 4×H100.
- Sempre entregar o número como estimativa de ordem de grandeza e o hardware com folga declarada
  (1,5×), nunca como promessa de latência.

**A pergunta decisiva é sempre a mesma: nuvem ou capex?** Calcule o custo mensal da API no volume
real (consultas com RAG ≈ 6k tokens de entrada + 700 de saída) e divida o capex do nó por ele — o
resultado em meses é o argumento que encerra a discussão. Tabelas prontas (cenários, GPUs, faixas de
preço, break-even e energia) em `references/dimensionamento-institucional.md`.

Hardware local só se justifica por três motivos, e por nenhum outro: **soberania do dado**,
**independência de internet/latência**, **air-gap regulatório**. Se o usuário não tem nenhum dos
três, dizer com essas palavras que comprar GPU é decisão emocional — e que o modelo de fronteira por
API é melhor que qualquer 70B que caiba num servidor.

## Pitfalls

- **Não dimensionar pelo pior caso absoluto.** "Todos os 250 médicos ao mesmo tempo" não acontece: a
  adesão real de um projeto novo fica em 10–25 % dos elegíveis. Dimensionar para o teto teórico é o
  caminho mais curto para comprar hardware ocioso; dimensione para o pico provável e deixe expansão
  contratada.
- **Responder sem medir**: o mesmo usuário tem máquinas muito diferentes (uma iGPU sem VRAM, outra
  com GPU dedicada) — a recomendação muda de 8B para 20B+ só pela placa.
- **Confundir RAM com VRAM**: em APU a memória é compartilhada; um "16 GB" roda 8B, não 20B denso.
- **Modelo ternário/binário de catálogo** (packs de 2–3 bits com runtime próprio) cabe fácil, mas
  exige kernel customizado — não recomendar como primeira opção para uso diário.
- **Contexto longo come o orçamento**: KV cache de 32k num 8B pode custar mais que os pesos em Q4;
  para documentos longos, preferir modelo menor com contexto dimensionado.
- **"Tem GPU NVIDIA" não é promessa de velocidade**: MX550/entradas de 2 GB recebem poucas camadas e
  o offload parcial pode empatar com CPU puro. Sempre ler a divisão em `ollama ps` e comparar com
  `OLLAMA_NUM_GPU=0` antes de afirmar que a GPU está ajudando.
- **Configurar o alias antes de medir a janela** gasta dois ciclos (baixar, configurar, tomar erro de
  64k, trocar de modelo). Ordem certa: janela nativa ≥64k → RAM livre para pesos+KV → só então alias.
- **A mesma ordem vale para a pergunta "delegamos tarefas a ele?"**: janela abaixo de 64k já fecha a
  resposta de subagente; o que se oferece então é classificador em script, com o número de acerto
  medido — nunca "vou preparar um subagente local" para um modelo que o Hermes nem aceita.
- **Não prometer "roda bem" sem número**: relatar tok/s de geração e de prefill medidos, com o tempo
  por resposta que o usuário vai sentir, e a diferença entre uso de chat e uso agêntico.
