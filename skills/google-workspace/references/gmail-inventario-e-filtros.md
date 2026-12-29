# Gmail: inventário de volume e desenho de filtros

Para o pedido "recebo muito e-mail inútil, crie filtros". O erro caro é começar pelo filtro: filtro
criado por palpite esconde remetente que importa e o usuário só descobre quando perde prazo.
A ordem é **inventariar → classificar → propor → criar → conferir**.

## 0. Quando o pedido é "e diminua o custo de tokens"

O gasto não vem do volume da caixa: vem de trazer inventário bruto para o contexto. Cada varredura
que despeja remetente/assunto/corpo na conversa custa uma sessão inteira. O entregável, nesse caso,
não é "filtro bonito": é um **script determinístico** que roda o trabalho pesado e imprime só um
resumo curto — o dump completo vai para arquivo em `$HERMES_HOME/cache/scratch/` e o chat nunca o vê.

- Forma do artefato: um CLI com subcomandos (`inventario`, `filtros`, `propor`, `criar`, `arquivar`),
  `--yes` como trava para toda mutação, e `print` limitado a ~25 linhas por bloco (top-N de domínios e
  de remetentes, não a lista inteira). Tabela completa e ranking sempre em JSON/JSONL no scratch.
- Entregue o **procedimento** do §1–§6 dentro do script; no chat, só o resumo e a proposta de classes.
  Um pedido de limpeza feito em triagem conversacional é justamente o que o usuário está tentando
  evitar.
- Avisar de saída, na mesma frase, que **arquivar/rotular não libera cota** — se a meta declarada for
  espaço (plano do Google), o plano é purga de anexo e exclusão com lixeira de rede, não filtro. Não
  entregue "caixa arrumada" para quem pediu "menos GB".
- Ponto de partida já escrito nesta máquina: `$HERMES_HOME/bin/gmail_clean.py` (mesma estrutura acima,
  trava por `--yes`, backup de filtros antes de mutar). **Foi escrito e não exercitado até o fim** (a
  sessão parou no consentimento OAuth): ao reusar, rode `filtros` e `inventario --cap 200` primeiro e
  confira a saída antes de confiar nas contagens.

## 1. Contar de verdade (o estimate mente)

`messages().list().resultSizeEstimate` **satura em ~201** e não é contagem. Qualquer recorte devolve
201 (caixa cheia, categoria, `is:unread in:anywhere`). Nunca cite esse número ao usuário: pagine e
conte os ids.

```python
def list_ids(q, cap=6000):
    out, tok = [], None
    while len(out) < cap:
        r = retry(lambda: svc.users().messages().list(userId="me", q=q, maxResults=500,
                                                      pageToken=tok).execute())
        out += [m["id"] for m in r.get("messages", [])]
        tok = r.get("nextPageToken")
        if not tok: break
    return list(dict.fromkeys(out))
```

Antes de concluir "está tudo bem, são só 180 e-mails em 90 dias", meça `messagesTotal` do profile e
os recortes `category:promotions / updates / social / forums` paginando cada um — o volume de lixo
costuma estar arquivado fora da Inbox, e é isso que o usuário sente como enxurrada.

## 2. Coletar metadados: batch, nunca threads

`ThreadPoolExecutor` + `googleapiclient` **segfaulta** (exit 139, sem traceback) neste ambiente;
perde-se a coleta inteira sem mensagem de erro. Use o batch oficial do client:

```python
b = svc.new_batch_http_request(callback=cb)   # cb(rid, resp, exc)
for mid in chunk:
    b.add(svc.users().messages().get(userId="me", id=mid, format="metadata",
          metadataHeaders=["From","Subject","Date","List-Unsubscribe"]))
b.execute()
```

- Chunk de **40**; com 90 o batch silenciosamente deixa itens de fora.
- O callback só é chamado para os que voltaram: `len(rows)` menor que `len(ids)` **não levanta erro**.
  Sempre feche o laço comparando as duas listas e refaça os faltantes um a um (sequencial, com
  retry) antes de analisar. Uma amostra de 125/180 analisada como censo produz ranking de remetente
  errado.
- Grave o JSON a cada chunk e deduplique por `id` (ids repetidos aparecem entre execuções). **Nunca
  reporte como volume o total acumulado de um arquivo reaproveitado entre execuções**: rode
  `list_ids(query)` de novo e cite essa contagem. Somar coletas antigas infla o número e o usuário
  recebe um inventário falso — a conclusão pode continuar certa e o número errado contaminar tudo
depois (relatório, comparação antes/depois).

## 2b. O vazamento mais comum: filtro que rotula e não arquiva

Antes de propor filtro novo, meça quantas mensagens **na Inbox** já carregam label de usuário: percorra
os metadados da entrada e conte `[l for l in r["labels"] if l.startswith("Label_")]`, mapeando
`Label_<id> → nome` com `labels().list()`.

Filtro com `addLabelIds` e **sem** `removeLabelIds: ["INBOX"]` põe selo e deixa o e-mail na entrada
para sempre. É a causa mais frequente de "recebo lixo" quando o volume bruto é baixo — o usuário vê
Mercado Livre, Shopee e Rappi todo dia porque o filtro deles só etiqueta. O conserto é **editar a ação**
(criar substituto e apagar o antigo, §5b), não empilhar mais um filtro por cima.

## 3. Ler o que já existe antes de criar

- Escopos: confira `google_token.json["scopes"]` **antes** de propor reautorização. Se
  `gmail.settings.basic` já está lá, `settings().filters()` funciona hoje e não há fluxo OAuth a fazer.
- `users().settings().filters().list()` devolve `criteria` + `action` de cada filtro. Cruze com a
  árvore de labels (`labels().list()` mapeia `Label_<id>` → nome).
- `labels().list()` **não** traz `messagesTotal/messagesUnread` (vêm `None` nesta versão): para medir
  uso de uma label, conte com `messages().list(q="label:<nome>")`.
- `from` com domínio solto (`@dominio.com`, `@a OR @b`) é filtro morto: existe na lista, não casa com
  nada. Filtro morto dá sensação de cobertura sem proteger nada — e label "vazia" quase sempre é
  sintoma disso, não de desuso.

## 4. Classificar em classes, não em 200 remetentes

Agrupe por endereço e por domínio e anexe três sinais objetivos por remetente: nº de mensagens,
não-lidas, e presença de `List-Unsubscribe` ou `CATEGORY_PROMOTIONS` (assinatura de marketing).

- Apresente ao usuário **5–8 classes** (marketing/varejo, notificação de pedido, financeiro/fatura,
  notificação de plataforma, institucional/trabalho, jurídico, família), não uma tabela de 200 linhas —
  ele não vai auditar linha a linha e a decisão fica travada.
- **Notificação transacional do mesmo remetente do marketing** (Mercado Livre NF-e e devolução x
  "sua opinião nos interessa"; Shopee pedido x cupom) é o caso que quebra filtro por remetente puro:
  separe por assunto/palavra, ou aceite rotular em vez de tirar da Inbox.
- Remetente que aparece 1–2 vezes em 90 dias não é volume: filtrar não resolve nada e só arrisca
  esconder algo. Diga isso em vez de incluir na lista para "completar".
- **Mesmo endereço manda a conta e o folheto.** Seguradora, banco e concessionária separam campanha em
  subdomínio próprio (`novidades.portoseguro.com.br`) do domínio do contrato (`portoseguro.com.br`), e
  a mesma concessionária manda "sua fatura vence hoje" e "sua avaliação é importante" do mesmo `from`.
  Nesses casos **leia 3–5 corpos reais antes de desenhar a regra** e escolha: subdomínio de campanha no
  filtro de marketing **+** regra de proteção (`addLabelIds: ["IMPORTANT"]`, nada removido) no domínio
  pai; ou filtro por assunto quando o endereço é único. Arquivar pelo domínio solto derruba aviso de
  apólice, boleto e conta a pagar — o usuário só percebe no dia do vencimento.

## 5. Desenho das regras (ordem importa)

1. **Proteção primeiro**: remetentes-chave (família, chefia, jurídico, órgãos) com label e
   `IMPORTANT`, e nada que os remova da Inbox.
2. **Institucional/sistema** (domínios de trabalho, SEI, gov.br) → label próprio, permanece na Inbox.
3. **Transacional/financeiro** (fatura, boleto, comprovante) → label, permanece na Inbox.
4. **Marketing** → label + `removeLabelIds: ["INBOX","UNREAD"]`. **Arquivar, nunca `TRASH`**: o
   usuário pode querer o cupom, e o filtro que apaga é o que ele não consegue auditar depois.

Critério de marketing precisa ser objetivo (header/categoria), não opinião sobre o conteúdo. Filtro
que casa por assunto em pt-BR quebra no próximo rebranding do remetente; `from` + lista de
`List-Unsubscribe` sobrevive. Grupos com OR vão no campo `query` (`{"query": "from:(a@x OR b@y)"}`),
que o Gmail avalia como busca; o campo `from` é para um valor só.

### 5b. A API de filtros não tem `update`

`settings().filters()` expõe apenas `create`, `get`, `list` e `delete`. Corrigir exige **criar o
substituto, confirmar o id novo e só então apagar o antigo** — na ordem inversa, um `create` que falha
deixa o usuário sem a regra. Antes de qualquer mutação grave `filters().list()` em JSON (rollback).

Ao escolher o que apagar, case **valor exato** de `criteria`: um teste `"@qualicorp.net" in from`
também casa `boleto@qualicorp.net`, regra legítima de boleto, e a apaga sem aviso. Prefira <!-- pii-allow -->
`f["criteria"].get("from") == "..."` / `== "..."` no `query`; substring só quando o alvo é o único
com aquele trecho e você conferiu na lista.

## 6. Fechar o ciclo

- Mostre a proposta como tabela (`remetente/domínio → ação → destino`) e crie só o que ele aprovou;
  nada é gravado no Gmail sem ordem explícita.
- Depois de criar, releia `filters().list()` e confirme cada `criteria`/`action` contra a proposta, e
  rode `messages().list(q="<criteria do filtro>", maxResults=5)` para provar que a busca casa com o
  que se espera.
- **Retroativo**: o filtro só vale do futuro em diante. Para o acervo, `batchModify` por grupo
  (`addLabelIds` + `removeLabelIds: ["INBOX"]`, blocos de 1000 ids) — **depois** de criados os filtros
  de proteção, senão a limpeza pode engolir justamente o que precisava ficar visível. Idempotente por
  natureza: rode por query, não por lista de ids guardada.
- **Verificação do retroativo com contagem real**: `resultSizeEstimate` continua saturado depois da
  mutação, então prove com `list_ids("in:inbox")` antes/depois e com
  `list_ids("label:<Marketing> in:inbox") == 0`. Cite os dois números e confira que os remetentes
  protegidos continuam na entrada (ex.: `in:inbox from:(<advogado> OR <sindicato>)` > 0).
- **Não dispare `List-Unsubscribe` porque o filtro foi aprovado.** "Pode criar o filtro" não é "pode
  descadastrar do fornecedor": o descadastro é ação externa, praticamente irreversível, e pede sim
  explícito. Sinalize quem oferece 1 clique (RFC 8058, header `List-Unsubscribe-Post`) e quem só tem
  `mailto:` ou nenhum — esses dependem só do filtro.
- **Filtro que aponta para `TRASH` sai do desenho**: converta em rótulo + arquivamento. A lixeira é o
  único destino que o usuário não audita depois, e um relatório de investimento ou nota fiscal que caia
  ali some sem sinal.
