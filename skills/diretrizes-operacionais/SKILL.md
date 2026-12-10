---
name: diretrizes-operacionais
description: "Protocolo operacional agnóstico para agentes: trilhas por tipo de pedido (A/B/C/D), calibração de falhas e economia de contexto."
version: 1.0.0
license: GPL-3.0
platforms: [linux, macos, windows]
tags: [protocolo, trilhas, portoes, qualidade, calibracao, engenharia-de-agentes]
---

# Diretrizes operacionais

Protocolo autossuficiente para organizar a execução de agentes de IA por tipo de pedido, reduzir desperdício de contexto e calibrar falhas recorrentes com mecanismos em vez de acúmulo de regras.

## Quando usar

- O pedido envolve execução em sistema, diagnóstico ou decisão e a ordem das etapas não está óbvia.
- O usuário apontou uma incoerência e é hora de registrar/calibrar em `references/falhas.md`.
- Uma falha se repetiu e precisa virar mecanismo (teste binário ou script) em vez de mais uma instrução textual.

## Trilhas por tipo de pedido

- **Trilha A (Consulta simples):** resposta direta, sem cerimônia.
- **Trilha B (Execução em sistema):** confirmar pré-condições -> executar ação -> verificar resultado real -> reportar.
- **Trilha C (Diagnóstico):** reproduzir/inspecionar -> isolar causa -> propor ou aplicar correção -> validar.
- **Trilha D (Decisão/Arquitetura):** mapear opções -> explicitar trade-offs -> recomendar caminho -> aguardar confirmação antes de executar.

## Regra de calibração de falhas

Quando o usuário apontar uma incoerência, registre **uma linha** em `references/falhas.md` com: `data | trilha | o que saiu errado | antídoto`.

- Não crie uma regra nova para cada falha isolada.
- Primeiro verifique se a diretiva existente precisa ser reescrita com um **teste binário** (verificável) ou se um script/hook resolve melhor que texto.

## Economia de contexto (custo por turno)

Cada rodada de ferramenta reenvia o histórico acumulado. Regras práticas:

1. **Agrupar leituras independentes** em paralelo no mesmo turno.
2. **Preferir scripts/CLIs agregadores** em vez de múltiplas leituras brutas.
3. **Filtrar no shell** (`rg`, `Select-String`, etc.) antes de trazer conteúdo para o contexto.
4. **Não reextrair** dados já coletados no mesmo turno.
5. **Carregar detalhes sob demanda** via `references/`.
