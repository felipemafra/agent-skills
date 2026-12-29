# Enxugar uma SKILL.md grande sem perder conteúdo

Procedimento quando uma skill passa do tamanho saudável (referência do usuário: ~150–200 linhas de
sempre-necessário; o linter acusa `oversized-body` acima disso). O objetivo é mover profundidade para
`references/<topico>.md` **preservando o texto**, não reescrevê-lo.

## Procedimento

1. **Medir por seção, não no total.** Separar por `^## ` e imprimir o tamanho de cada seção: o que
   ocupa 15–20 mil caracteres é candidato a sair; o que ocupa <2 mil é regra sempre-verdadeira.

```python
import re
fm = re.match(r"(?s)^(---\n.*?\n---\n)", texto).group(1)
partes = re.split(r"(?m)^(## .+)$", texto[len(fm):])
secs = {partes[i].strip(): partes[i+1] for i in range(1, len(partes), 2)}
```

2. **Manter no SKILL.md:** gatilho (When to Use), regras duras/invariantes, visão do procedimento,
   forma de resposta e o índice de referências. Sai: dossiê de projeto, receitas longas, catálogo de
   vícios, histórico de preferências.

3. **Mover verbatim** para `references/<topico>.md`, cada um com cabeçalho de 2–3 linhas dizendo o que
   contém e **quando abrir**. Nunca resumir no caminho — o texto original é a garantia de qualidade.

4. **Remontar o SKILL.md com os títulos.** `re.split(r"(?m)^(## .+)$", ...)` põe o título num slot e o
   corpo no seguinte: `secs[titulo]` contém **só o corpo**. Concatenar `secs[...]` descarta todas as
   linhas `##` e o arquivo passa a ter seções coladas, sem nenhum erro visível na escrita. Monte
   `titulo + secs[titulo]` explicitamente.

5. **Seções longas de preferência viram lista de uma linha por regra:** extrair o `**negrito**` de
   abertura de cada bullet (é a regra em si), deixar a evidência no `references/`, e dizer na seção
   onde ela está. É o único ponto em que o corpo deixa de ter o texto integral — deixar isso claro no
   cabeçalho do arquivo movido.

6. **Verificar antes de dizer que ficou igual:**
   - para cada seção movida, `re.sub(r"\s+","",secao) in re.sub(r"\s+","",conteudo_do_reference)`;
   - `difflib.unified_diff` dos blocos mantidos contra o original — o diff tem de ser **só** as linhas
     de ponteiro acrescentadas;
   - `grep` de "seção X" / "ver acima" no corpo restante: remissão interna a seção que migrou aponta
     agora para um arquivo, e precisa ser reescrita para nomear o arquivo.

7. **Reportar antes/depois em caracteres e o mapa seção → arquivo**, mais o que passou a exigir abrir
   referência (é a perda real do exercício: regra que vinha em contexto passa a depender de leitura).

## Armadilhas

- **Contagem anunciada é asserção.** Se o relatório diz "7 seções movidas", a verificação tem de somar
  7 — conferir antes de escrever o número.
- **Bump da versão no frontmatter** ao concluir, senão o estado do arquivo não é distinguível do anterior.
- **Não aproveitar o passe para reescrever prosa.** O ganho vem do deslocamento, não de edição; misturar
  os dois impede provar que nada se perdeu.
