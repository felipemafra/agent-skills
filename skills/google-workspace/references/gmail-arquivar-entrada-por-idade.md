# Arquivar a Caixa de entrada por idade ("arquive o que é antigo")

Pedido do tipo "arquive todas as conversas com mais de uma semana", "deixe a entrada só com o de
hoje", "tira da entrada o que já passou". É manutenção da **entrada inteira por data**, não desenho de
filtro (para filtro, ver `gmail-inventario-e-filtros.md`).

## Regra de ouro: arquivar ≠ excluir

`removeLabelIds: ["INBOX"]` e nada mais. Nunca `trash`/`delete`, nunca remover `UNREAD` de brinde. A
mensagem sai da entrada, continua em "Todos os e-mails" e volta com um clique — diga isso na resposta,
porque é o que faz o usuário autorizar sem hesitar.

## 1. Recomputar o corte, sempre

A contagem envelhece: e-mail novo cai enquanto você conversa com ele. **Recalcule o corte no mesmo run
que arquiva**, nunca reuse a lista aprovada de 20 minutos atrás.

| Pedido | Corte (epoch ms) |
|---|---|
| "mais de uma semana" / "mais de N dias" | `int((time.time() - N*86400) * 1000)` |
| "que não é de hoje" / "anteriores a hoje" | `int(datetime.now().replace(hour=0,minute=0,second=0,microsecond=0).timestamp()*1000)` |

"Não é de hoje" é **meia-noite local**, não "últimas 24h" — os dois números divergem e o usuário
percebe na hora. Imprima o corte em ISO no output para provar qual regra rodou.

## 2. Listar threads, não mensagens

O corte é a data da **mensagem mais recente da thread** (`max(internalDate)`). Cortar pela primeira
mensagem arquiva conversa que está viva agora.

```python
ids, tok = [], None
while True:                                    # threads().list paginado
    r = retry(lambda: svc.users().threads().list(userId="me", q="in:inbox",
                maxResults=500, pageToken=tok).execute())
    ids += [t["id"] for t in r.get("threads", [])]
    tok = r.get("nextPageToken")
    if not tok: break

for tid in ids:                                # 1 chamada por thread, formato mínimo
    t = retry(lambda: svc.users().threads().get(userId="me", id=tid, format="minimal").execute())
    last = max(int(m["internalDate"]) for m in t["messages"])
    (older if last < CUT else today).append(tid)
```

`messages().list` não devolve `internalDate` (KeyError mesmo pedindo em `fields`); `format="minimal"`
já traz `internalDate` e `labelIds` sem custo de corpo. Envolva cada chamada em retry — o Gmail
derruba a conexão no meio da paginação.

## 3. Prévia com lista, e o alerta que ele precisa ler

Uma `clarify` por rodada: número exato que sai, número que fica, e a lista `DATA · DE · ASSUNTO`
das que saem (metadados de `format="metadata"` com `metadataHeaders=["Subject","From","Date"]`).
Sem lista, ele não consegue discordar — e é justamente aí que ele quer discordar.

**Antes da prévia, marque as que têm consequência**, mesmo que ele vá arquivar tudo: falha de
pagamento (Google Pay/boleto), pedido cancelado (Rappi/loja), convocação de assembleia ou sindicato,
advogado/processo, prazo de órgão público. Este usuário escolhe arquivar integralmente mesmo assim —
ofereça uma variante "arquiva N−3" **uma vez**, aceite a resposta e não repita o alerta.

## 4. Executar em lote com fallback

```python
for i in range(0, len(ids), 20):
    try:
        svc.users().threads().batchModify(userId="me",
            body={"ids": ids[i:i+20], "removeLabelIds": ["INBOX"]}).execute()
    except Exception:                        # um id ruim derruba o lote inteiro
        for tid in ids[i:i+20]:
            svc.users().threads().modify(userId="me", id=tid,
                body={"removeLabelIds": ["INBOX"]}).execute()
    time.sleep(0.4)
```

Lote de 20 (a API aceita 1000, mas o fallback por thread fica caro); `sleep` curto entre lotes evita
rate limit. Registre `ok`/`fail` por id em vez de confiar no retorno do batch.

## 5. Verificar relendo a entrada (obrigatório)

Depois do batch, reliste `in:inbox` e prove **os dois lados**:

```
entrada agora: <N>
dos <M> a arquivar ainda na entrada: 0          # nenhum sobrou
dos que deviam ficar ainda na entrada: K de K   # nada foi engolido
```

Só então diga "feito". O segundo número é o que garante que o corte não levou o que era de hoje.

## 6. Formato da resposta

Curto: quantas saíram, entrada antes → depois, a prova (batchModify + releitura), o limite (o critério
foi a data da última mensagem, não o conteúdo) e a ressalva das sensíveis que saíram junto. Não ofereça
filtro automático `older_than:7d` no mesmo turno sem lembrar que ele prefere disparo manual sob demanda.

## Pitfalls

- **Não reaproveite a lista de uma rodada anterior** — entre a aprovação e a execução chega e-mail; o
  corte muda e o número aprovado deixa de valer (recompute e, se o número mudou, diga o novo).
- **Critério novo supersede o antigo**: quando ele troca "mais de uma semana" por "que não é de hoje",
  a segunda rodada é o pedido vigente — não arquive as duas coisas nem pergunte qual das duas vale.
- **Não confunda arquivar com marcar como lido**: `removeLabelIds: ["INBOX"]` apenas; `UNREAD`
  removido junto é alteração que ele não pediu.
- **Thread com resposta recente é recente**: sempre `max(internalDate)`, nunca a primeira mensagem.
- **Não prometa "caixa zerada para sempre"**: sem filtro, amanhã está cheia de novo. Filtro é oferta
  separada ("disparo manual" é a preferência dele).
