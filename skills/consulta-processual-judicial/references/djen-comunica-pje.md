# DJEN / Comunica PJe (CNJ) — receita

Fonte pública, sem captcha, que devolve o **texto** dos atos de qualquer tribunal que publique no
DJEN (TRF1, TRF2, TJRJ na maior parte das varas, e-Proc e PJe). É o primeiro lugar a olhar quando a
pergunta é "o que foi decidido", e o plano B quando o DataJud está degradado ou o portal do tribunal
está atrás de Cloudflare.

## Endpoint

```
GET https://comunicaapi.pje.jus.br/api/v1/comunicacao
    ?numeroProcesso=NNNNNNN-DD.AAAA.J.TR.OOOO   # COM máscara, formato CNJ
    &itensPorPagina=20                          # default pequeno; use 20
    &pagina=1
```

Headers mínimos: `accept: application/json`, `User-Agent` de navegador. Sem chave, sem login.

## Campos úteis de cada item

| Campo | Serve para |
|---|---|
| `data_disponibilizacao` | data da publicação (a que conta prazo a partir do DJEN) |
| `tipoComunicacao` | `Sentença`, `Despacho/Decisão`, `Intimação`, `Ata de sessão`, `Lista de distribuição`, `Pauta de Julgamentos` |
| `nomeOrgao` | vara, turma ou gabinete que praticou o ato |
| `texto` | inteiro teor (ou extrato) em HTML/XML — **é aqui que está o dispositivo** |

O `texto` vem com HTML e às vezes XML declaration (`<?xml version="1.0" encoding="ISO-8859-1"?>`)
embutida; limpe antes de ler ou citar.

## Parser (stdlib, sem dependência)

```python
import json, re, html, urllib.request

def djen(num_cnj, n=20):
    url = ("https://comunicaapi.pje.jus.br/api/v1/comunicacao"
           "?numeroProcesso=%s&itensPorPagina=%d" % (num_cnj, n))
    req = urllib.request.Request(url, headers={"accept": "application/json",
                                              "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        # strict=False: o HTML do `texto` traz caracteres de controle crus e
        # json.loads estrito estoura com "Invalid control character" no meio da lista
        return json.loads(r.read(), strict=False)

def limpa(s):
    s = re.sub(r"<(script|style).*?</\1>", " ", s or "", flags=re.S | re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return re.sub(r"\s+", " ", s).strip()

for it in djen("5029893-68.2026.4.02.5101")["items"]:
    print(it["data_disponibilizacao"], "|", it.get("tipoComunicacao"), "|", it.get("nomeOrgao"))
    print(limpa(it.get("texto"))[:900])
```

## Busca por nome da parte (sem número, ou para achar o número novo)

```
GET https://comunicaapi.pje.jus.br/api/v1/comunicacao
    ?nomeParte=LUIZ+FELIPE+MARSIGLIA+MAFRA       # nome completo, em maiúsculas, sem acento
    &siglaTribunal=TJRJ                          # TRF1, TRF2, TJRJ... restringe e evita ruído
    &dataDisponibilizacaoInicio=AAAA-MM-DD       # opcional: filtra por data de publicação
    &itensPorPagina=20
```

Devolve `count` e `items[]` com `numero_processo` (20 dígitos), `numeroprocessocommascara`,
`nomeOrgao`, `nomeClasse`, `tipoComunicacao`, `tipoDocumento`, `link` (consulta pública do eProc/PJe)
e `destinatarios[]` (`nome`, `polo`). Use isso para:

- achar o número quando o usuário só sabe "tenho um processo contra X" (confira depois pelos
  `destinatarios` o nome da parte ré e a classe);
- localizar o **número novo** de processo remetido de outro ramo (o tribunal de destino publica
  `Lista de distribuição` — número e vara aparecem dias depois do trânsito em julgado);
- detectar mais de um processo simultâneo do mesmo autor no mesmo tribunal (compare `nomeOrgao`).

Pitfall: `count` é a quantidade dentro do filtro atual (muda com filtro de data/tribunal); não use
para afirmar "são exatamente N processos na vida do usuário".

## O que cada tipo de ato entrega (para não confundir os estados)

- **`Pauta de Julgamentos`** → inclusão em sessão. Só isso. Não é julgamento.
- **`Ata de sessão`** → o **resultado**: "A 7ª TURMA ... DECIDIU, POR UNANIMIDADE, RECONHECER DE
  OFÍCIO A INCOMPETÊNCIA ... PARA ANULAR A SENTENÇA E TORNAR PREJUDICADO O RECURSO, DETERMINANDO A
  REMESSA". Sai dias depois da sessão (a sessão virtual pode ter ocorrido semanas antes — leia o
  intervalo de datas no próprio extrato).
- **`Intimação` com ementa/voto** → o acórdão publicado: relatório, fundamentação e dispositivo. É a
  fonte para dizer ao usuário *por que* ganhou ou perdeu.
- **`Despacho/Decisão`** → o ato monocrático ou de 1º grau, com o comando (citar, deferir/indeferir
  liminar, diferir apreciação de tutela recursal — art. 1.019, II, CPC).
- **`Lista de distribuição`** → distribuição e órgão julgador, nada de mérito.

## Pitfalls

- **`itensPorPagina` pequeno esconde o ato recente? Não — a API devolve em ordem decrescente de
  disponibilização.** Se o ato mais novo não aparece, ele não foi publicado; não é paginação.
- **A API não devolve `total`** (`total: None`): conte `len(items)` e diga a quantidade consultada em
  vez de afirmar "são todos".
- **DJEN não substitui a consulta de autos.** Não traz as peças das partes, o teor da contestação nem
  o valor atualizado; para esses, o caminho é o PJe/e-Proc (com captcha) ou pedir ao advogado.
- **DataJud × DJEN divergem**: índice com só `Distribuição` e DJEN com ata de sessão = julgamento
  ocorrido e índice atrasado. Nunca conclua "não houve julgamento" pelo DataJud sozinho.
- **Ata sem trânsito em julgado não autoriza remessa.** Declínio de competência só remete depois de
  esgotados os prazos (ED de 5 dias úteis a partir da publicação). Enquanto isso, "não está no TJ" é o
  estado correto — diga isso em vez de sugerir atraso de cartório.
