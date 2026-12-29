# Arquitetura de agentes e custo de token

Para a pergunta recorrente "vale dividir o trabalho em vários agentes especializados /
instalar um orquestrador externo (Paperclip, OpenClaw, swarm, crew) / cortar custo?".

## Regra que decide a maioria dos casos

**Especialização barata é contexto sob demanda; especialização cara é processo dedicado.**
Uma skill por domínio carrega só quando o assunto aparece e custa zero quando não aparece. Um
"agente" por domínio com heartbeat re-lê o próprio bootstrap (system prompt, skills, tickets)
a cada invocação, e é isso que domina a conta — não o preço do modelo.

Consequência: quando o usuário já tem skills do domínio (SEI, licitações, sindical, normativos),
"criar um agente para cada" é **regressão de custo com ganho de nada**, salvo o caso abaixo.

## Quando um control plane externo se justifica

| Sinal | Justifica | Não justifica |
|---|---|---|
| Quem dispara | 3+ rotinas autônomas por agenda | uso interativo, sob demanda, uma pessoa |
| Aprovação humana | gate obrigatório em cada entrega | o próprio chat já é o gate |
| Rastreabilidade | várias pessoas precisam do board/auditoria | um operador só |
| Dado | público/sintético | PII, processo restrito, material sindical |

Plataformas desse tipo são control plane: embrulham CLIs que já existem, não rodam modelo.
Cobram em três moedas — re-leitura de contexto por invocação, um salto a mais de
latência (ticket → DB → adapter → subprocesso) e um servidor novo para manter (Node +
Postgres embarcado, churn de release diário). Ordens de grandeza publicadas por review de
terceiro (vendedor de concorrente, então trate como escala, não preço): US$ 50–200 por agente
ocupado/mês, US$ 600–1.000 para time de 3–5, mais hospedagem.

Governança dessas plataformas controla **estrutura, não qualidade**: orçamento e log não
impedem entrega inventada passando pelo gate. A checagem humana continua no mesmo lugar.

## Camadas que resolvem o mesmo problema sem o servidor

```
L0  Orquestrador (modelo barato)   decide, decompõe, valida; não faz trabalho bruto
L1  Especialistas = SKILLS         corpo enxuto + references/ sob demanda, custo ~0
L2  Workers = subagente/CLI        modelo pinado por tipo de tarefa, effort low
L3  Rotinas idempotentes           JSONL/CSV em arquivo; agregação em Python, não no contexto
```

Três eixos separados — **contexto** (skill), **execução** (delegação/profile/cron), **modelo**
(roteamento). Control plane externo mistura os três num servidor só; separá-los é o que barateia.

## Alavancas de custo, em ordem de impacto

1. **Não reextrair** o que já está na sessão ou em arquivo do workspace.
2. **Rotear barato→caro**: classificador/extrator no modelo mais barato; modelo forte só na
   decisão final e na redação que o usuário vai ler.
3. **Off-peak**: provedores com preço por horário (DeepSeek cobra metade fora das janelas de
   pico) — agendar varredura de lote para o horário morto é desconto direto. Conferir a página
   de preços antes de agendar: janela e fator mudam.
4. **Skill enxuta + references/**: SKILL.md grande é custo em toda chamada.
5. **Nenhum heartbeat/loop sem demanda**: agente que acorda sozinho gasta para manter o 
   próprio contexto quente.

## Critério para adotar CLI de terceiro como worker

Entra quando o input é grande (≳50 mil tokens de uma vez) ou o trabalho é lote, aí cota fixa
desloca cobrança por token. Não entra para roteamento, tarefa curta ou decisão: o hop extra
custa mais do que economiza. Medir com o envelope de `usage` do próprio CLI e comparar com o
custo em token do provedor atual; **se não cair ~20%, reverter** — ganho de custo em uso
avulso é centavo, e prometer economia que não existe é pior que não otimizar.

Detalhes de invocação, limites de cota e termos de dados do Google: `providers-and-models.md`.

## Como responder a "por que não nesta máquina?"

Quando o usuário pressiona por conveniência ("você decide o que processar", "sou a mesma
pessoa em casa e aqui"), **não repita "é política da empresa"** — é o argumento mais fraco e
convida a discussão.

1. Admita a parte em que ele está certo. Aqui: o host não muda o risco; o dado muda.
2. Troque o critério para o dado. Público (legislação, DOU, edital, normativo publicado) pode
   rodar em qualquer host/conta; restrito só depois do gate de anonimização; classificado não
   vai, nem anonimizado.
3. Diga o que você **não** consegue garantir. "Eu decido o que processa" é disciplina, não
   controle: CLI agêntica em headless lê o que o prompt aponta e também o que ela decidir abrir.
4. Ofereça a variante segura em vez do veto: container/podman com só a cópia já anonimizada
   montada read-only — o escopo passa a ser do mount, não do prompt.

Vale também para credencial: conta pessoal logada em estação de domínio grava token em disco
backupeado/monitorado e cria trilha ligando conta de consumo ao host corporativo. Isso é custo
do usuário, não do agente — apresente como fato e deixe a decisão com ele.
