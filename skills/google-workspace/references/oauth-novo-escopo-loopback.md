# Adicionar um escopo novo ao Google (quando o `localhost:1` bloqueia a captura do code)

Sintoma: o usuário autoriza um escopo adicional, mas o Firefox recusa a página final
(`http://localhost:1` é porta restrita) e a URL fica truncada na barra de endereço — não há como
copiar o `code` para `setup.py --auth-code`.

## Ordem que funciona

1. **Coloque o escopo novo no código antes de gerar a URL**, nos dois arquivos: `SCOPES` em
   `scripts/setup.py` e em `scripts/google_api.py`. URL gerada antes disso devolve token sem o escopo
   e a chamada falha depois, sem indicar o motivo.
2. `setup.py --auth-url` grava `google_oauth_pending.json` no `HERMES_HOME` com `state` e
   `code_verifier`. Leia esse arquivo: é ele que permite trocar o `redirect_uri` sem invalidar o PKCE.
3. Suba um servidor local que capture o `code`:

```python
import base64, hashlib, json
pending = json.load(open(PENDING))
challenge = base64.urlsafe_b64encode(
    hashlib.sha256(pending["code_verifier"].encode()).digest()).decode().rstrip("=")
pending["redirect_uri"] = "http://127.0.0.1:8899"      # grave de volta no arquivo
# HTTPServer em 127.0.0.1:8899 que lê ?code&state e grava o resultado em JSON
```

4. Monte a URL com `client_id` de `google_client_secret.json` (bloco `installed`/`web`), os `SCOPES`
   completos, o `state` do pending e o `challenge` recalculado, `access_type=offline` e
   `prompt=consent`. Abra no navegador do usuário (`firefox.exe -new-tab "<url>"`), nunca no navegador
   de automação — o consentimento é dele.
5. O usuário autoriza, o servidor grava `{"code": ...}` e a página pode dizer "pode fechar".
   Rode `setup.py --auth-code "<code>"` e confirme `--check`.
   O `redirect_uri` do pending tem de ser o **mesmo** que foi na URL, senão a troca é recusada.
6. **Exercite o endpoint novo** antes de dizer que está pronto: `403 SERVICE_DISABLED` no erro significa
   API desligada no projeto do Google Cloud, e a mensagem já traz o link de ativação para o usuário
   clicar. Confirme também o escopo gravado em `google_token.json`.

## Complementos que economizam rodada

- Escopo novo quase sempre exige **subcomando novo** no `google_api.py` (ex.: `tasks list/add/update`);
  sem ele o token serve para nada. Some meses de validade e o formato de `due` (RFC3339) antes de testar.
- O caminho antigo (`localhost:1` + copiar o code da barra) só vale quando o usuário consegue
  selecionar a URL inteira; em Firefox com página de bloqueio, o texto visível é truncado.
- **Servidor no ar antes do navegador.** Confira a porta livre (`socket.bind`) e suba o `HTTPServer`
  **antes** de abrir a URL: redirect sem servidor é `code` perdido, e a rodada seguinte gera outro
  `--auth-url` — que sobrescreve o `code_verifier` e invalida qualquer URL ainda aberta.
- `setup.py --auth-url` **não aceita `--format json`**: a URL sai crua no stdout (e em
  `google_oauth_last_url.txt`). Capture o stdout; pedir JSON faz o comando falhar no argparse.
- Escopo amplo (`cloud-platform`) pede aviso **antes** do consentimento: dá poder sobre IAM, billing e
  recursos de todo projeto que a conta alcança, e o token fica em disco no `HERMES_HOME`. Diga o
  alcance, e ofereça `setup.py --revoke` + reautorização sem ele quando não precisar mais.
- Não gravar senha em nenhum ponto: o fluxo é de consentimento, não de credencial.

## Token revogado (não é só escopo novo)

`setup.py --check` respondendo `TOKEN_REVOKED: invalid_grant: Token has been expired or revoked`
quer dizer que o refresh token morreu (revogação no usuário, troca de senha, inatividade): o caminho é
reautorizar **inteiro**, com `prompt=consent`, e não "renovar". Nesse caso:

- **Pule direto para o loopback.** Pedir ao usuário "aprove e me manda a URL de redirect" termina em
  captura de tela com o `code` **cortado na borda da janela** — o código tem ~40 caracteres e a barra
  de endereço do Firefox não os mostra todos. Na primeira tentativa possível, suba o servidor em
  `127.0.0.1:8899` e o `code` chega sozinho; o usuário só clica "permitir".
- Rode `--auth-url` **uma vez** para criar o `google_oauth_pending.json` e reaproveite esse pending
  (recalcule só o `challenge` e troque o `redirect_uri`). Rodar `--auth-url` de novo sobrescreve o
  `code_verifier` e invalida qualquer URL já aberta no navegador.
- Antes de prometer leitura das tarefas, confirme o escopo no token:
  `json.load(open('google_token.json'))['scopes']` precisa conter
  `https://www.googleapis.com/auth/tasks` — sem ele `tasks list` falha depois do trabalho todo.
- Enquanto o token está revogado, tudo que depende do Google (Tasks, Gmail, Calendar, Drive por API)
  está parado: diga isso de saída, em vez de tentar cada ferramenta e reportar vários erros.
