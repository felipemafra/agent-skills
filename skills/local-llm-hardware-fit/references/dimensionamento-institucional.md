# Dimensionamento e TCO de LLM para uso institucional

Ordem de grandeza para decidir **nuvem x hardware** em instituição com muitos usuários. Números de
preço e throughput envelhecem: revalidar com cotação vigente antes de virar orçamento, e no
documento escrever "estimativa de ordem de grandeza".

## 1. Quantas sessões, quantas gerações

```
sessões simultâneas   ≈ usuários ativos no pico × 0,10–0,15
gerações simultâneas  ≈ sessões × 0,5
gerações que a GPU aguenta ≈ admissão controlada (fila), não sobrecarga
```

| Cenário | Usuários | Pico de sessões | Gerações simultâneas |
|---|---|---|---|
| POC | 40 | 6 | 3–4 |
| Piloto | 200 | 24 | ~12 |
| Produção HU | 1.450 (1.200 adm + 250 médicos) | ~87 | ~44 |

Médicos em ambulatório: 250 × 20 % = 50 em atividade; 250 × 30 % = 75. Mas "em atividade" não é
"consultando o agente" — aplicar adesão de 10–25 % sobre esse número.

## 2. O que cabe em cada GPU

| Hardware | Modelo | Tok/s por sessão | Gerações simultâneas |
|---|---|---|---|
| 1× L40S/RTX 6000 Ada 48 GB | 32B quantizado | 25–35 | 8–12 |
| 2× L40S 48 GB | 70B quantizado | 15–25 | 12–20 |
| 4× H100 80 GB (nó único) | 70B FP8 | 40–60 | 40–60 |
| 8× H200 141 GB | MoE 400B+ quantizado | 30–50 | 30–50 |

Regra: pesos ≈ parâmetros × bytes/parâmetro; KV cache cresce com contexto × sessões e é o que
estoura primeiro. Embeddings e re-ranker rodam em CPU ou numa GPU pequena compartilhada.

## 3. Custo de API no volume real

Consulta com RAG ≈ 6.000 tokens de entrada + 700 de saída; 22 dias úteis/mês.

| Consultas/mês | API barata | API de fronteira | API multimodal premium |
|---|---|---|---|
| 14 mil | US$ 28 | US$ 310 | US$ 2.006 |
| 132 mil | US$ 261 | US$ 2.904 | US$ 18.810 |
| 528 mil | US$ 1.042 | US$ 11.616 | US$ 75.240 |

## 4. Break-even (o número que decide)

Mistura de uso ~US$ 1.100/mês para 132 mil consultas:

| Capex | Meses equivalentes de API |
|---|---|
| 1× L40S (~US$ 9 mil) | ~8 |
| 2× L40S (~US$ 18 mil) | ~16 |
| Nó 4× H100 (~US$ 115 mil) | ~105 |

Energia do nó 4×H100: ~4,5 kW × 8 h × 22 d ≈ 790 kWh/mês (centenas de reais) — irrelevante perto
do capex, então não use energia como argumento de economia.

## 5. O que exigir no contrato de API

- Vedação de treinamento com dado da instituição; retenção zero ou prazo declarado; região de
  processamento no Brasil quando houver dado pessoal.
- Direito de auditoria, notificação de incidente em prazo curto, registro de acessos.
- Saída sem lock-in: exportar acervo e índices.
- Classificação contratual explícita de que o fornecedor recebe **dado pessoal sensível de saúde**
  quando for o caso, com avaliação de impacto anexa ao processo.
