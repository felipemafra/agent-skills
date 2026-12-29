# Piloto: comprovantes de pagamento com o modelo local + gate cruzado (Zeus, 10/12/2026)

Lote: **58 comprovantes `COMP_*` de 2026** do Drive (`02_FINANCAS_PESSOAIS/Pagamentos`), extraídos
com `pymupdf` -> OCR quando não havia camada de texto. Duas pernas sobre o MESMO lote e o MESMO gate:
(A) parser determinístico (regex) e (B) `qwen2.5:1.5b` local com JSON Schema, temperatura 0.

Gate: pago==true, valor numérico em faixa, valor presente no texto, data ancorada no texto
(inclusive por extenso, ex. "18 de maio de 2026"), valor do nome do arquivo quando existir, e
indício de quitação no texto.

## Resultado

| | regex + gate | modelo local + gate |
|---|---|---|
| auto-aprovados | 43/58 (74 %) | **50/58 (86 %)** |
| tempo | **0,06 s** (texto já em cache) | 1 362 s (23,5 s/doc) |
| valor igual ao regex | — | **57/57** |
| erro silencioso conhecido | 0 | 1 (data 15/04 x 05/05 num recibo) |

- O modelo **nunca acertou valor onde o regex errou**, e nunca errou valor onde o regex acertou.
  Não há ganho de valor: ganho só de **data** (e do "isto prova pagamento?").
- Os 7 documentos que só o modelo aprovou são todos casos sem âncora textual para o regex:
foto/OCR de PIX e de recibo de clube, recibo sem "valor pago" literal, data por extenso.
- O gate pegou os erros que importam: 3 leituras de "valor do documento" (592,61) em vez de
  "valor pago" (580,05) nas contas de luz com juros/multa; 4 anos inventados (2022/2023 em
  documentos de 2026) em OCR que só trazia "8 de abr"; e R$ 1.200,00 inventados num e-mail de
  acuso de recebimento que não é comprovante.
- Oráculo independente útil: **campo 5 da linha digitável** (últimos 10 dígitos = valor em centavos).
  Cuidado: quando houve juros/multa, `valor pago` != valor do boleto, e aí o "gabarito" do código de
  barras está errado, não o modelo.

## Recomendação: cascata, não troca

1. regex primeiro (0,1 s) -> 43/58 aprovados sem IA, risco zero.
2. modelo local só no resto (15 docs) -> ~350 s, aprova +7.
3. revisão humana nos 8 que sobrarem.

Mesmo resultado do modelo no lote inteiro com 1/4 do tempo, e o modelo deixa de opinar sobre valor
em documento que o regex já resolveu. **Não** usar o 1.5B para classificar documento desconhecido
(foi ali que ele errou 5/13 em `references/offload-lote-real-2026-12.md`).

Scripts: `scripts/piloto_comprovantes.py` (roda o lote), `scripts/piloto_gate_comprovantes.py`
(gate v2 + comparação dos braços), `scripts/piloto_comparar_bracos.py`, `scripts/piloto_oraculo_barras.py`.
Saída bruta: `references/piloto-comprovantes-2026.json`.
