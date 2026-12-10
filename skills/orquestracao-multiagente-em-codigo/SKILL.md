---
name: orquestracao-multiagente-em-codigo
description: "Rito multi-etapa em código: script, CrewAI ou LangGraph."
version: 1.0.0
license: MIT
platforms: [linux, macos, windows]
tags: [multiagente, langgraph, crewai, pydantic, maquina-de-estados, checkpoint]
---

# Rito multi-etapa em código (personas × rodadas × chancela)

## When to Use

Para quando o pedido é "automatiza o rito do comitê", "roda essas personas em todas as rodadas",
"dá para usar CrewAI/LangGraph nisso?" ou qualquer pipeline com **etapas numeradas, laço e condição de
saída**. Vale para comitê de licitação, conferência de ponto, auditoria de documento — o rito muda, a
máquina não.

## Regra de decisão: script primeiro

Rito de **um operador, uma máquina, com o usuário aprovando cada aplicação** não precisa de framework de
orquestração. Escreva a máquina de estados em Python puro (pydantic + JSON); ~200 linhas, zero dependência
extra, auditável por leitura.

Instale framework só quando **duas** destas forem verdadeiras:

1. segundo consumidor do mesmo rito (outra pessoa ou outro pipeline reusa);
2. estado precisa ser lido/retomado de outra máquina;
3. precisa de retomada **dentro** de um passo (crash no meio de uma rodada de 13 personas);
4. quer o ciclo num endpoint, com tela de progresso.

Com uma só, o script ganha. Declare o gatilho de reversão ao recomendar, e diga o que me faria mudar de
ideia — decisão sem gatilho é opinião.

Se o framework for escolhido: o laço e a contagem ficam em **código** (aresta condicional / roteador), o
modelo só produz conteúdo. Framework que decide término por LLM entrega rito que "acha" que terminou.

## Forma do motor (é isto que se escreve)

1. **Estado** em pydantic: `rodada`, `volta`, `reentradas`, `achados[]`, `veredito`, `historico[]`.
   Persistência é `model_dump_json()`; retomada é `Estado.model_validate(json.load(...))` — o checkpoint
   relido é dado **validado**, não texto solto.
2. **Contratos de dado** por item produzido. Para achado: `persona`, `item`, `dispositivo`, `severidade`
   (`Literal`), `prova` (`min_length` > 0), `redacao_substitutiva`, `status` (`Literal`). Validator que
   recusa `prova` vazia codifica a regra "achado sem prova é opinião" — o modelo não pode furá-la.
3. **Nó = função `estado -> estado`.** `no_m0`, `no_rodada`, `no_r7`. Sem classe de framework, sem herança.
4. **Roteador = função `estado -> nome_do_próximo_nó`**, incluindo `"FIM"` quando `veredito` já está
   preenchido. Toda a lógica de término cabe em 10 linhas de `if`.
5. **Checkpoint depois de cada nó**, no mesmo arquivo, sobrescrito. Granularidade por rodada basta: se cair
   no meio de uma rodada, refaz aquela rodada; rodada é ponto de consistência natural.
6. **Dedupe por `(persona, item)`** ao incorporar achados — a segunda passada revisita o mesmo documento e
   reencontra o mesmo defeito; sem isso a volta 3 tem 40 "achados" e 8 reais.

Esqueleto executável: `templates/motor_estado.py` — copie, troque `PERSONAS`/`RODADAS`/funções pelo rito real.

## Ordem de trabalho (stub antes de token)

1. Escreva as personas como **stubs determinísticos** (regra/regex sobre o texto) e prove a máquina:
   contador de voltas, dedupe, checkpoint, retomada após queda simulada (`--parar-apos N`).
2. Rode testes: contrato de dado recusa severidade inválida / persona fora do rito / prova vazia; ciclo
   completo chega ao veredito esperado; **retomada não duplica achado**; estado em disco == estado em
   memória; determinismo (duas execuções, mesmo `model_dump`).
3. Só então troque os stubs por chamada ao modelo, uma persona por vez.

Provar a máquina com stub é o que separa "o rito funciona" de "o LLM escreveu bonito". Se a máquina erra a
contagem, nenhum prompt conserta.

## Pitfalls

- **Contagem e término nunca no LLM.** "Sete voltas" é um `int` incrementado no código; se o modelo conta, o
  rito termina na volta que ele achar razoável.
- **O R7 real interrompe e pede chancela** — chancela automática no esqueleto é atalho de teste, não
  comportamento. Ao evoluir, `R7` devolve o lote para decisão humana em vez de aplicar.
- **Persona que não acha nada é sanidade, não bug.** Inclua no esqueleto pelo menos uma persona que
  legitimamente não produz achado; se todas acham, o critério é frouxo e o relatório vira ruído.
- **Devolução por novidade, não por gravidade.** A condição de nova volta é "há grave aberto **e** a passada
  trouxe achado novo"; só gravidade faz o laço girar 7 vezes sem ganho, e o veredito vira exaustão.
- **Dedupe é por chave `(persona, item)` quando a persona é stub; com persona de LLM, só por
  continência de palavras (≥0,6) dentro da persona.** O modelo reescreve o rótulo do item a cada volta:
  chave exata deu 45 achados em 7 voltas e `encerrado_por_exaustao`, 76k tokens. Devolver a lista do que
  ela já registrou, junto com o dedupe, derrubou para 10 achados em 3 voltas.
- **O laço só corrige se a redação entrar no texto.** Aplicar `redacao_substitutiva` numa cópia de
  trabalho (original intocado) e marcar o achado `aplicado` é o que separa correção de insistência —
  sem isso converge por saturação ou estoura em exaustão. Duas armadilhas: a âncora `prova` é escopo
  menor que a redação (redação de preço entrou dentro de "1. OBJETO"), então o achado precisa de
  `secao`/`onde`; e achado sem âncora literal fica **aberto**, contado como "sem âncora".
- **Modelo com raciocínio trunca JSON em `max_tokens` modesto** — content vazio com `usage` alto é cota
  comido pelo `reasoning_content`, não prompt ruim; use ≥3× o tamanho esperado (4000 aqui) e imprima
  `finish_reason` no diagnóstico. Detalhe e números: `references/costura-llm.md`.
- **`requires_python` do pacote decide onde roda.** Confira no PyPI (`info.requires_python`) antes de
  prometer instalação: biblioteca que exige `<3.14` não roda no interpretador mais novo da máquina e exige
  venv com versão anterior; a que exige `>=3.10` roda nativa. Instale sempre em `.venv` dentro do scratch,
  nunca no Python do sistema.
- **Não containerize o motor** por reflexo — biblioteca Python pura roda nativa; ver gatilhos em
  `podman-pod-local`, seção "Quando NÃO subir em pod".
- **Nada fora do scratch sem ordem.** Esqueleto, estado e testes nascem em `scratch/<projeto>/`; entrega
  padrão é o arquivo no chat, mais a saída real da execução.

## Explicar ao entregar

Ele pede, na mesma frase do "pode fazer", o que é **pydantic** e o que é o **fluxo**. Responda com o código
real, em três efeitos concretos cada: pydantic = contrato do dado (recusa severidade fora do enum, prova
vazia, persona inventada; e faz o checkpoint relido ser validado); fluxo = nó (`estado -> estado`), roteador,
laço com contador inteiro, checkpoint por nó. Sem analogia genérica e sem aula de 40 linhas.

## Referências

- `references/costura-llm.md` — o que só aparece quando o stub vira LLM: truncamento por raciocínio,
  dedupe por continência, aplicação da redação no texto, `diff` original × cópia de trabalho e números
  medidos (nós, achados, voltas, tokens) por versão do motor.
- `templates/motor_estado.py` — máquina de estados completa (pydantic, dedupe, checkpoint, retomada,
  `--parar-apos` para simular queda) com personas stub substituíveis.
- Rito canônico do domínio e o que **não** se inventa: manter em uma skill ou diretriz específica do domínio, fora do código do motor. O código lê o rito; não o reinterpreta.
