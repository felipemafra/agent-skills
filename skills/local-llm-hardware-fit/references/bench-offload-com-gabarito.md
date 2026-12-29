# Decidir offload local x nuvem com gabarito (não por impressão)

Usar quando o usuário já tem um modelo local instalado e pergunta "vale a pena mandar as tarefas
simples para ele?". A resposta só é defensável com três coisas: **lote real**, **gabarito
verificado** e **validador determinístico**. Sem isso o veredito é opinião, e opinião de tok/s
não convence ninguém a mudar o fluxo de trabalho.

## Desenho do experimento (nesta ordem)

1. **Escolha 10–15 documentos reais do próprio usuário**, de preferência os que o pipeline dele já
   processou: os nomes `TIPO_AAAA-MM-DD_descricao.ext` gravados pelo pipeline são gabarito de
   graça (tipo, data) e o texto do PDF confirma valor e beneficiário.
2. **Inclua os casos-armadilha**, não só os fáceis: extrato bancário (que parece comprovante e não
   é), norma/lei (sem valor nenhum), foto de comprovante de celular (OCR), scan sem camada de texto.
   Um lote só de faturas limpas dá aprovação falsa.
3. **Extraia o texto uma vez e congele**: `text/<nome>.txt` + `text/_all.json`. Os dois modelos leem
   o mesmo arquivo, então a extração nunca é a variável do teste. Truncar no mesmo limite para os
   dois (6 000 caracteres resolve documento curto e evita o extrinsic do prefill).
4. **Mesmo prompt, mesmo schema, temperatura 0.** Local: `format=<json_schema>` no `/api/generate`
   do Ollama. Nuvem: `response_format={"type":"json_object"}` + o schema descrito no prompt.
5. **Validador determinístico, sem modelo**: tipo no enum, valor numérico dentro de faixa, data ISO
   existente e dentro do intervalo, `pago=true` só para comprovante, emitente não vazio. Ele reprova
   saída que "parece boa" — é o que pega o erro de ordem de grandeza (R$ 0,54 em vez de R$ 541,79).
6. **Gabarito por campo, com ambíguo marcado.** Campo sem resposta única (data de boleto que só tem
   "validade", documento que só tem período) entra como `None` no comparativo e sai do placar —
   não se pune o modelo por ambiguidade que o próprio pipeline resolve por convenção.
7. **Some o custo real do lado nuvem pelo `usage` da resposta** (tokens de entrada + saída, com
   preço off-peak/peak do provedor) e compare com o tempo que o usuário espera. Em lote de 13
   documentos o custo fica na casa de centavos de dólar: é isso que encerra a discussão de economia.

## Pitfalls que custaram tempo

- **`max_tokens` baixo em modelo com raciocínio devolve `content` vazio.** deepseek-flash gasta
  orçamento em `reasoning_tokens` antes de escrever a resposta: com `max_tokens=300` a chamada
  "passa" e volta string vazia. Para extração estruturada usar ≥1 500–2 000 e conferir
  `completion_tokens_details.reasoning_tokens` na resposta do teste inicial.
- **Testar a chamada de nuvem ANTES de rodar o lote local.** O local leva 15–30 min; descobrir a
  chave errada ou o nome de modelo errado no fim joga o trabalho fora. Uma chamada de 10 tokens
  valida chave, modelo e endpoint em segundos.
- **Não comparar modelos por uma pergunta de brinquedo.** "Resuma este e-mail" aprova qualquer 1.5B;
  ele quebra em aritmética, em campo obrigatório ausente e em documento longo — e é aí que o
  pipeline real dói.
- **Latência que importa é a do prefill, não a da geração.** Um turno do agente carrega milhares de
  tokens de sistema: meça o prefill com o prompt realista (7k+ tokens), não com o prompt curto do
  teste de fumaça.
- **Placar único esconde o padrão**: relate acerto por campo (tipo/valor/data/pago/emitente) e
  quantos passaram no validador. "8/10" não diz se o erro foi na data ou no valor, e é a diferença
  entre "serve com conferência" e "não serve".
- **Guarde o resultado em JSON** (`resultado_completo.json`) e gere a tabela por script: o lote é
  grande demais para conferir de olho e o usuário vai querer o número por documento.
