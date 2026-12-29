# Adicionar um escopo ao token (reautorização sem copiar código à mão)

Quando o pedido exige um escopo que o token atual não tem (Tasks, por exemplo), o fluxo do
`setup.py --auth-url` aponta para `http://localhost:1`, e o navegador **recusa a porta 1**: a página
final não carrega e o código fica preso na barra de endereço, dependendo de o usuário copiar e colar.

Receita que evita a cópia manual, verificada ponta a ponta:

1. Acrescente o escopo novo na lista `SCOPES` de **`scripts/setup.py` e `scripts/google_api.py`** — as
   duas, senão o CLI segue sem o escopo e as chamadas voltam 403.
2. Rode `setup.py --auth-url` uma vez: ele grava `google_oauth_pending.json` com `state` e
   `code_verifier` (PKCE).
3. Suba um servidor de loopback próprio (stdlib) na porta 8899 que só captura `code` e `state` em
   `/` e grava num JSON; **antes de subir, reescreva `redirect_uri` no `google_oauth_pending.json`**
   para `http://127.0.0.1:8899` e monte a URL de autorização com o `code_challenge` = S256 do
   `code_verifier` guardado. O `state` é o mesmo.
4. Abra a URL no navegador do usuário e espere a captura; depois rode
   `setup.py --auth-code "<code>"` — ele usa o `redirect_uri` do pending, que agora casa com o da
   requisição (divergência ali dá `redirect_uri_mismatch`).
5. Confirme com `setup.py --check` e exercite o subcomando novo.

## A API precisa estar ligada no projeto do Google Cloud

Reautorizar não habilita a API. `HttpError 403 … "has not been used in project <n> before or it is
disabled"` é decisão do console, não do código: abra a URL de ativação que vem no próprio erro no
navegador do usuário e espere a propagação (minutos). `tasks.googleapis.com` é o caso típico.

## Tasks

`google_api.py tasks list [--lists-only] [--pending-only] [--list-id ID]`, `tasks add --title …` e
`tasks update --id … --notes|--due|--status`. O endpoint é `service.tasklists()` (plural) —
`service.tasklist()` não existe e o erro é `AttributeError`.

A API **não tem campo de estrela nem de prioridade**: urgência só existe como `due`. Quando o usuário
pede "ordenar por urgência", ordene por vencimento, destaque as atrasadas e proponha a convenção
(`!!` no título ou data), em vez de prometer leitura de marcador que a API não expõe.

Busca por nome em lista de tarefas: filtro por token com AND sobre o nome normalizado
(`nome_norm LIKE '%luiz%' AND … '%mafra%'`), não pela string inteira — nome do meio derruba o match.
