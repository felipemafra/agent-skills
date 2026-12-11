# Documento em PDF com o visual de um export do SEI

Quando usar: o usuário pede um documento para **anexar ao processo** ("gera em PDF para eu anexar",
"com a cara de um documento exportado pelo SEI"). O alvo é um anexo que o interlocutor aceite sem
notar que não saiu do SEI: A4, Times 12, faixa de logotipos no topo da página 1, bloco de endereço da
unidade, rodapé `SEI <processo> / pg. N` e fecho `Referência: Processo nº <processo>`.

## Regra mestra: o cabeçalho se copia, não se escreve

O bloco institucional e a faixa de logotipos são **da unidade**, não do órgão. Usar o bloco da sede
num documento da unidade é o primeiro erro que volta — junto com o domínio grafado de memória (o
domínio institucional é `hu` + `brasil`, **um** `b`; a versão com dois `b` já foi entregue por engano).

Antes de montar, ache um PDF **já exportado do SEI** e dele copie, literalmente:

1. `find`/`glob` por `*.pdf` nas pastas de download/exportação do usuário;
2. abrir cada candidato com `pypdf` e escolher o que casa com o **número do processo** no texto;
3. ler a **página 1** desse export: a faixa de logotipos é `/XObject` de imagem (páginas seguintes
   normalmente não têm imagem) e o bloco de endereço vem centralizado, ~10 pt, logo abaixo.

Bloco de endereço (forma observada, 4 linhas centralizadas; o conteúdo muda por unidade):

```
<NOME COMPLETO DO ÓRGÃO E DA UNIVERSIDADE>
<logradouro, nº - Bairro>
<Cidade-UF, CEP NNNNN-NNN>
- <url da unidade>
```

Abaixo do bloco, **alinhado à esquerda**: `<Tipo> - SEI <nº>` (ex.: `Termo de Referência - SEI <nº do documento>`)
e `Processo nº <proc>`. Em pré-assinatura — sem número de documento SEI — escreva só o tipo e o
processo; **nunca** invente número, bloco de assinatura, "Documento assinado eletronicamente", código
verificador ou CRC: isso só existe depois que o SEI gera e assina.

## Extrair a faixa (e o fundo preto)

`scripts/pdf_logo_extrair.py <export>.pdf` grava o PNG da faixa da página 1 e avisa se o canto não
ficou branco. A armadilha: a faixa costuma ter `/SMask`, isto é, é **transparente no original** e os
pixels vazios são **preto** no canal RGB — extrair com `convert("RGB")` ignora o alfa e devolve a
faixa com fundo preto. Componha sobre branco:

```python
base = Image.open(io.BytesIO(obj.get_data())).convert("RGB")
sm = obj.get("/SMask")
if sm is not None:                      # dados do SMask sao cinza 8 bits do tamanho da imagem
    alpha = Image.frombytes("L", (w, h), sm.get_object().get_data())
    fundo = Image.new("RGB", (w, h), (255, 255, 255))
    fundo.paste(base, mask=alpha); base = fundo
```

Emita com **data URI** num `<img>` no topo do **corpo** do HTML, com largura da coluna de texto
(~14,5 cm; a faixa tem ~480 px de largura, então essa medida fica ~1:1 sem borrar). Não use o
`headerTemplate` da impressão: ele repete em todas as páginas e a faixa só existe na primeira.

## Tipografia leve — o que o usuário reprova como "visual pesado"

- Corpo **Times 12 pt justificado, entrelinha 1,25**, **sem recuo de primeira linha**; margens
  ~2,5 cm (esquerda) / 2,2 cm (superior e direita) / 2 cm (inferior). Entrelinha 1,5 com recuo de
  1,25 cm é o que ele descreve como "visual pesado" e "má utilização de tab com muito espaço
  descartado".
- Títulos de seção em negrito, alinhados à esquerda, 10–11 pt de espaço antes. Documento anexo
  **não** numera seção por item do documento principal (numeração muda) — use referência descritiva
  ("do objeto").
- Tabelas: 8,5–9 pt, fio 0,5 pt, `padding: 2,5pt 3,5pt`, cabeçalho centralizado em negrito.
- Comparar o **peso final**: o mesmo conteúdo em 1,25 tem de gastar menos páginas do que em 1,5; se
  não gastou, sobrou espaço desperdiçado em algum lugar.

## Rodapé e fecho

Rodapé em **todas** as páginas, no formato do export: à esquerda o tipo do documento, à direita
`SEI <processo> / pg. <n>`. Sem número de documento SEI (não inventar): deixe só o tipo e o processo.
Fim do corpo: `Referência: Processo nº <processo>`. "<Cidade>, data da assinatura eletrônica."
é lícito em pré-assinatura; o resto do bloco de assinatura não.

## Imprimir e conferir

1. Markdown → HTML com CSS `@page { size: A4; margin: 2.2cm 2.2cm 2cm 2.5cm; }` e `text-align: justify`.
2. Imprimir por **CDP** (`Page.printToPDF`, `printBackground=True`, `displayHeaderFooter=True`,
   `footerTemplate`) — a impressão por linha de comando não aceita rodapé. A posição das margens:
   `@page { margin: 0 }` zera as margens mesmo com `marginTop`/`marginLeft` no CDP, então as margens
   ficam no CSS. Referência do transporte CDP: `scripts/sei_cdp.py`.
3. Conferir o PDF com `pypdf` (contagem, não impressão): número de páginas e `/MediaBox` A4; imagem
   só na página 1 (`/XObject` da página 2 vazio); `txt.count('<dominio errado>') == 0`; `SEI <proc> /
   pg.` em **todas** as páginas; `Referência: Processo` no fim; números-chave presentes. Total
   declarado é total recontado.
4. Conferência visual **sobre o HTML em modo print** (viewport 794 × 1123, `deviceScaleFactor=2`,
   media `print`): o navegador headless não renderiza o visualizador de PDF e o screenshot do PDF sai
   em branco. Envolva o HTML num wrapper `width:21cm; padding:<as margens>; box-sizing:border-box;
   background:#fff` para simular a página.

## Erros que já custaram retrabalho

- Faixa de logotipos com **fundo preto** (esqueceu o `/SMask`).
- Bloco de endereço escrito de memória: endereço da **sede** de outro órgão e domínio com dois `b`.
- Entrelinha 1,5 e recuo de primeira linha: espaço descartado, leitura travada.
- Regex de URL do Markdown engolindo o ponto final da frase no `href` (`([^\s<]*[^\s.<])`).
- Negrito/itálico aplicados no documento inteiro em vez de por parágrafo: dois `_` distantes fecham
  itálico no trecho errado.
