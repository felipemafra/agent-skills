# Costura do modelo: o que só aparece quando o stub vira LLM

Medido em um fluxo de revisão documental (`deepseek-flash`, JSON mode), documento de teste de 23 linhas,
2 personas no modelo e 3 em stub, 5 rodadas por volta, limite de 7 voltas.

## 1. Modelo de raciocínio trunca o JSON com folga aparente de tokens

`max_tokens=1500` devolveu conteúdo vazio com `usage.total_tokens` ≈ 1.900: o raciocínio
(`reasoning_content`) consumiu a cota antes da resposta. Sintoma no validador: `JSONDecodeError`
"Unterminated string" ou `content` vazio. O reparo (segunda chamada com o erro na mão) não conserta
truncamento — ele repete a mesma cota.

- Regra: em modelo com raciocínio, `max_tokens` ≥ 3× o tamanho esperado da resposta (aqui, 4000).
- Diagnóstico rápido: imprimir `len(content)`, `len(reasoning_content)`, `finish_reason` e `usage`.
  Content vazio + usage alto = cota comido pelo raciocínio, não prompt ruim.

## 2. Dedupe por identidade não segura persona de LLM

Com `(persona, item)` exato, a mesma persona reencontrou o mesmo defeito 7 vezes com rótulos
diferentes: 45 "achados", 76k tokens, `encerrado_por_exaustao`. A passada seguinte sempre "traz
novidade" e o laço nunca fecha — a condição "devolve se houve achado novo" fica sempre verdadeira.

O que funcionou (duas coisas juntas):

1. **Dedupe por continência de palavras** do `item` dentro da mesma persona: tokens de 4+ letras,
   `len(interseção) / len(menor conjunto) ≥ 0,6` → repetido. Continência e não Jaccard: o item
   novo costuma ser o antigo com cauda acrescentada (Jaccard 0,43 no mesmo caso, continência 0,60).
2. **A persona recebe a lista dos itens que ela já registrou** na mensagem seguinte, com instrução de
   não repetir nem com outra redação.

Resultado: 45 achados/7 voltas → 10 achados/3 voltas, 25k tokens, parada em chancela.

## 3. Laço que não altera o documento converge por saturação, não por correção

Aplicar a `redacao_substitutiva` **no texto** a cada volta é o que faz o rito corrigir em vez de
apenas insistir. Duas peças:

- cópia de trabalho (`documento_trabalho.txt`) criada do original; o rito reescreve a cópia e o
  original nunca é tocado (prova: `diff` original × trabalho mostra só as linhas substituídas);
- achado passa a `status="aplicado"` quando a redação entra, e deixa de contar como aberto.

Sem isso o documento é estático e o resultado é exaustão (ou saturação, se o dedupe for bom o
bastante) — nunca correção.

## 4. Substituir a prova é substituição grosseira: o achado precisa dizer ONDE entra

A âncora natural da substituição é a `prova` (trecho literal), mas prova e redação raramente têm o
mesmo escopo. No teste real, a redação da persona econômica (estimativa/memória de cálculo) entrou no
meio da seção "1. OBJETO" porque era ali que estava a linha provada. Texto ficou coerente e errado.

- Antes de escrever no documento, o contrato de dado do achado precisa de `secao`/`onde` e a redação
  deve substituir o parágrafo/seção inteira, não a linha provada.
- Achado cuja `prova` não existe literalmente no texto **não pode sumir**: fica aberto e é contado
  como "sem âncora" no histórico. Descartar em silêncio esconde achado real.

## 5. Detalhes de execução que custam uma rodada

- Ler/escrever documento com `newline=""`: no Windows, `Path.read_text()` + `write_text()` converte
  LF em CRLF e o `diff` acusa o arquivo inteiro alterado, escondendo a mudança real.
- `--ver-doc` para imprimir a cópia de trabalho; `--recomecar` recria a cópia do original e apaga o
  checkpoint — sem isso o teste seguinte parte de um documento já corrigido e "converge" por engano.
- Teste de retomada precisa apagar **checkpoint e cópia de trabalho**, senão compara estados de
  documentos diferentes.
- Teste real de API fica em classe separada com `skipUnless(os.environ.get("MARCADOR")=="1")`:
  40 s por persona com raciocínio, não roda em toda suíte.

## Números de referência (documento de teste, 2 personas LLM)

| versão | nós | achados | voltas | tokens | desfecho |
|---|---|---|---|---|---|
| dedupe por identidade, sem aplicar redação | 57 | 45 | 7 | 76.350 | exaustão |
| dedupe por continência, sem aplicar redação | 29 | 12 | 3 | 24.672 | chancela |
| dedupe + redação aplicada no texto | 29 | 10 | 3 | 24.946 | chancela, 9 redações no texto |
