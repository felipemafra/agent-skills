# Offload local x nuvem num lote real de documentos (Zeus, 10/12/2026)

Pergunta testada: dá para mandar a triagem/extração de comprovantes para o `qwen2.5:1.5b`
local e deixar só o complexo na nuvem?

Desenho: 13 documentos reais de `G:\Meu Drive\02_FINANCAS_PESSOAIS\Pagamentos\_Entrada`
(comprovantes Itaú, PIX por print, 2 faturas de gás, conta de luz, NFS-e, boleto GRERJ, extrato
de 17 p., Termo de Apuração, 2 folhetos da Naturgy, lei em PDF). Texto por `pymupdf` -> `pypdf` ->
OCR `tesseract -l por` (render 200 dpi). Mesmo prompt, mesmo JSON Schema, temperatura 0,
6 000 caracteres de contexto; nuvem = `deepseek-flash` com `max_tokens=2000` (é modelo de
raciocínio: com 300 o JSON vinha vazio). Gabarito = leitura humana do texto.

## Resultado

| | local 1.5B | nuvem flash |
|---|---|---|
| JSON válido + passa no validador | 8/13 | 11/13 |
| documentos 100 % corretos | 1/13 | 7/13 |
| **erro silencioso** (passa no validador e está errado) | **3** | **0** |
| tipo certo | 6/13 | 11/13 |
| valor certo | 9/13 | 12/13 |
| pago certo | 11/13 | 12/13 |
| tempo do lote | 318 s (24 s/doc) | 35 s (3 s/doc) |
| custo | zero | US$ 0,006 |

## Erros que importam (local)

- **Boleto GRERJ virou `COMPROVANTE_PAGAMENTO` com `pago=true`** — a armadilha nº 1 do pipeline
  (boleto não é quitação). E passou no validador, porque classificar como comprovante "legaliza" o
  `pago=true`. Regra de validação que só olha o campo `pago` não pega erro correlacionado.
- Fatura de gás: `valor` = **25,06** (pedaço do 501,06) e tipo `FATURA_CARTAO`; outra fatura deu
  `valor` = **49 122 026 040** (leu a linha digitável).
- Conta de luz virou `FATURA_CARTAO`, `pago=true`, emitente = o próprio titular.
- Extrato: `valor` = **1 170,65**, que é o saldo, não um lançamento.
- Folhetos da Naturgy e Termo de Apuração: inventou tipo/valor/data.

## Onde ele foi perfeito (nicho real)

Comprovante de pagamento Itaú (2 arquivos) e print de PIX: tipo, valor, data e `pago` **3/3 corretos**.
Só o campo `emitente` divergiu, e por ambiguidade do meu gabarito (beneficiário x banco emissor),
não por erro do modelo.

## Conclusão operacional

1. Não usar o 1.5B para *classificar* documento desconhecido: é ali que ele erra e erra calado.
2. Uso defensável: **extrair valor/data de comprovantes já identificados** como comprovante, com
   gate `tipo==COMPROVANTE_PAGAMENTO && pago==true && 0.5<=valor<=50000 && data<=hoje`, e revisão
   humana do que o gate reprovar. Nesse subconjunto ele acertou 3/3.
3. O gate tem de ser cruzado (texto vs campos), não campo a campo: ex. se o texto tem "guia de
   recolhimento" ou "código de barras" sem "valor pago", não pode sair `pago=true`.
4. Ganho financeiro continua irrelevante (US$ 0,006 por 13 documentos na nuvem); a justificativa
   para o local é sigilo/offline, não custo.

Scripts: `scripts/extrair_texto_lote.py`, `scripts/bench_offload_lote.py`, `scripts/relatorio_offload.py`.
Resultado bruto: `references/offload-lote-2026-12.json`.
