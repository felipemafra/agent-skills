# App do quadro: operação e contrato

Detalhe que só se precisa quando o quadro está em uso. Regras gerais ficam no `SKILL.md`.

## Modelo de dados (`quadro.json`)

```json
{"titulo": "Lista de tarefas do Hermes", "atualizado": "atualizado em dd/mm HH:MM",
 "tarefas": [{
   "id": "<ms>", "titulo": "…", "status": "a_fazer|fila|em_andamento|aguardando_voce|concluido|cancelado",
   "ordem": 0, "progresso": 0, "detalhe": "", "tags": [], "executor": "sub-sei",
   "deps": ["<id>"], "triagem": false, "depende_de": "usuario", "acao_necessaria": "…",
   "atualizado_em": "dd/mm HH:MM", "thread": [{"papel": "usuario|agente", "texto": "",
   "quando": "dd/mm HH:MM", "resolvida": false, "anexos": [{"arquivo": "…", "mime": "image/png"}]}],
   "anexos": []
 }]}
```

- **`ordem` é a prioridade e é posicional**: menor = mais alto, renumerada 0..n-1 por coluna a cada
  gravação. Não existe mais campo `prioridade`; arrastar grava `ordem` e o servidor renumera a coluna
  de origem e a de destino.
- **`thread` é a conversa do cartão**; `papel: usuario` significa pedido dele. O servidor marca
  `resolvida` na pergunta pendente, limpa `depende_de`/`acao_necessaria`/`triagem` e devolve o cartão
  para a **fila** (`ordem` 0).
- **`deps`** é lista de ids; bloqueado = alguma dep fora de `concluido|cancelado`. Cartão bloqueado
  é retirado da fila por `arrumar_fila()` (marcado com `retorna_a_fila: true`) e volta sozinho quando
  a dependência é concluída. Também não conta como "pronto" para despacho e mostra `BLOQUEADO POR N`.
- **`retorna_a_fila`** só existe em cartão que saiu da fila por bloqueio — é o que autoriza o retorno
  automático. Cartão parqueado no "A fazer" por decisão do usuário não tem esse campo e fica parado.

## Rotas

| rota | corpo | efeito |
|---|---|---|
| `GET /api/estado` | — | `{estado, hash}` |
| `GET /api/hash` | — | hash de `mtime+size` (polling de 4 s) |
| `GET /api/saude` | — | `{hora, ultimo_ciclo, fila}` — alimenta a bolinha do header |
| `POST /api/mover` | `{id, status, ordem?, papel?}` | 403 para `em_andamento` **e** `concluido` sem `papel:"agente"` |
| `GET /api/capacidades` | — | `{agente: {cap, ocupados}}` |
| `POST /api/claim` | `{id, agente, worker?, lease_seg?}` | abre execução com lease + `tentativas`; 400 para o gerente, 429 capacidade cheia, 409 já rodando |
| `POST /api/release` | `{id, para?, resultado?, progresso?}` | fecha a execução, grava o resultado na thread e move para `para` |
| `POST /api/acao` | `{id, acao}` | `priorizar` (topo da coluna) · `despriorizar` · `cancelar` · `reabrir` (= fila + `tentativas` 0) |
| `POST /api/card` | `{titulo, status?, detalhe?, tags?, deps?, anexos?}` | sem `papel:"agente"` o `status` pedido é ignorado e nasce em `a_fazer` |
| `POST /api/editar` | `{id, campos:{…}}` | campos livres (`executor`, `deps`, `triagem`); ignora `id`/`thread`/`anexos` |
| `POST /api/responder` | `{id, texto, papel?, anexos?}` | grava na thread, fecha pergunta e põe o cartão na **fila** (topo) |
| `GET /api/pendentes` / `POST /api/pendentes/consumir` | — | lê / lê e esvazia a fila |

## Agentes e capacidades

Definidos no próprio `trello.html` (`AGENTES`). A capacidade é o que impede dois cartões disputarem
o mesmo recurso:

| id | capacidade | por quê |
|---|---|---|
| `orquestrador` | **0** | gerente: triagem, dependências, delegação e consolidação — **não executa** |
| `sub-geral` | 3 | trabalho genérico, redação e consolidação; é o fallback do despacho |
| `sub-sei` | 1 | sessão SEI é única; dois fluxos derrubam o login |
| `sub-doc` | 3 | extração de PDF/OCR no docworker paraleliza |
| `sub-licit` | 2 | TR, quantitativos, 13.303/RCC |
| `sub-outlook` | 1 | COM do Outlook é sessão única |

As capacidades de verdade ficam no **servidor** (`capacidades.json`, padrão em `board.py`); a lista do
`trello.html` só exibe. Mudar capacidade é editar o arquivo — a UI não decide nada.

Heurística do `despachar` (palavra-chave em título+detalhe+tags, nessa ordem de precedência):
`sei|processo|classific|sigilo|lai|lgpd` → `sub-sei`; `pdf|ocr|extra|docworker|digitaliz` → `sub-doc`;
`licita|edital|termo de ref|quantitativ|13.303|rcc|contrato` → `sub-licit`;
`e-mail|email|outlook|caixa|mensagem` → `sub-outlook`; senão **`sub-geral`**. `executor` já definido num
subagente nunca é sobrescrito; `executor: "orquestrador"` conta como não definido.

## Ciclo de execução (claim → trabalho → release)

O quadro é livro-caixa; **quem executa é subagente**. O ciclo honesto, por cartão:

```bash
python bin/quadro/quadro.py despachar -n 3 --iniciar   # gerente escolhe executor e abre lease
python bin/quadro/quadro.py iniciar <id> --agente sub-geral --lease 1800
#   → delegate_task com contexto autossuficiente (o cartão é o brief)
python bin/quadro/quadro.py finalizar <id> --resultado "o que foi feito, com números" --para concluido
```

- `lease_ate` vencido sem `release` faz o `GET /api/estado` devolver o cartão para a `fila` e gravar
  "Lease vencida" na thread — worker morto não deixa cartão preso.
- `tentativas` conta claims; cartão com muitas tentativas é sinal de brief ruim, não de worker ruim.
- Marcar `em_andamento` sem claim é estado falso: devolva para a fila.
- **O ciclo manual só anda em turno.** Sem daemon no ar, nada acorda o agente: a execução acontece
  quando você está na conversa. Para rodar sem o usuário no chat, ver "Autonomia" abaixo.

## Autonomia (worker headless)

`autonomo.py` fecha o ciclo sem o usuário no chat: roda na máquina, fala com o quadro por HTTP e usa
um worker headless (`hermes -z "<brief>"`) como motor. Onde esse worker roda é **por executor**
(`worker_por_executor`): container quando o trabalho é local, host quando precisa de sessão. Detalhe
na seção "Worker em container" abaixo.

| chave (`autonomia.json`) | padrão | função |
|---|---|---|
| `ativo` | false | nada roda sem ligar (`quadro.py autonomia on`) |
| `paralelo` | 2 | workers simultâneos |
| `max_por_dia` | 6 | teto de execuções pagas; contador em `autonomia_estado.json`, zera na virada do dia |
| `timeout_seg` | 900 | vira o lease; estouro devolve o cartão para a fila |
| `max_tentativas` | 3 | acima disso o daemon não pega mais (vira problema humano) |
| `executores_permitidos` | sub-geral, sub-doc | só quem funciona sem sessão autenticada |
| `intervalo_seg` | 30 | pausa entre ciclos |

Ciclo: `GET /api/estado` → escolhe da `fila` por `ordem` → `POST /api/claim`
(`worker: "autonomo"`, lease) → `hermes -z` → `POST /api/release` com o resumo (concluído se rc=0 e
saída não vazia; senão volta para a fila com o erro).

**Contrato do prompt do worker:** cartão (id, título, detalhe, executor, últimas 4 falas da thread) +
regras fixas — não assinar documento no SEI, não inventar dado, anonimizar antes de ler documento com
dado pessoal, parar e registrar o bloqueio quando faltar acesso — e terminar com resumo de até 8
linhas. Quem grava o resultado é o daemon: não peça ao worker para chamar a CLI do quadro.

Pitfalls:

- **`--simular` tem de aplicar os mesmos filtros do ciclo real** (executor permitido, tentativas,
  dependência, `depende_de: usuario`). Sem isso ele anuncia cartões que nunca seriam executados.
- **Ordem de subida no login:** distro WSL com keep-alive → `systemctl start quadro` → esperar ~12 s →
  só então o daemon. Daemon antes do board fica em erro de conexão.
- Instância única por trava de socket em `127.0.0.1:8771`; o segundo daemon sai com mensagem (o lease
  evitaria duplicidade de cartão, mas gastaria token em dobro).
- Custo: cada cartão é um agente completo com contexto próprio. Subir `paralelo` ou `max_por_dia` é
  decisão do usuário, com número na mesa.
- **O container não tem cofre, perfil de navegador nem COM do Outlook.** Por isso `sub-sei` e
  `sub-outlook` continuam no host mesmo quando o resto vai para o container — ver "Worker em
  container".

## Worker em container (portabilidade)

Objetivo dele: "preciso de portabilidade" — o mesmo worker em qualquer máquina que rode container.
O que funciona, e o que custou para descobrir:

| item | valor / regra |
|---|---|
| imagem | `docker.io/nousresearch/hermes-agent:v0.23.1` (~3,3 GB) — **use a tag igual à versão local** (`hermes --version`) |
| volume | `/opt/data` do container, apontando para **ext4 dentro da distro** (`/var/lib/quadro-worker`), nunca `/mnt/c` |
| chaves | `--env-file <HERMES_HOME>/.env`, traduzido para caminho WSL |
| execução | `podman run --rm --init --env-file … -v …:/opt/data <img> -z "<prompt>"` |
| preparo | `bin/quadro/preparar_worker_pod.sh <HERMES_HOME-visível-no-WSL>` copia `config.yaml`, `skills` **e o cofre** (`vault/`) para o volume, faz o `chown` e roda o teste de capacidades |
| imagem com ferramentas | `Containerfile.worker-full` → `quadro-worker:1`: `poppler-utils`, `tesseract-ocr(-por)`, `qpdf`, `tzdata`, `TZ=America/Sao_Paulo` por cima da imagem oficial |
| roteamento | `worker_por_executor`: `sub-geral`/`sub-doc`/`sub-licit` → `container`; `sub-sei`/`sub-outlook` → `host` |

O que **já funciona** dentro do container (medido): `pdftotext` 25.x, `tesseract` 5.x, `imaplib`/
`smtplib` do Python da imagem e **`browser_vault action=list` lendo o item "SEI Ebserh"** — o cofre
vai copiado no volume (`vault/vault.json.enc` + `vault.key`) e abre sem pedir nada. Ou seja: o que
falta no container não é segredo, é **sessão** (perfil de navegador para o SEI, COM para o Outlook).
Consequência prática: migrar e-mail de COM para IMAP/SMTP com a credencial do cofre é o caminho que
remove a última dependência nativa; SEI segue exigindo um teste de login dentro do container, que só
se faz com autorização do usuário (tentativa falha pode bloquear a conta).

Regras que economizam horas:

- **Não dá para construir imagem a partir do fonte:** o `setup.py` do agente recusa explicitamente
  wheel/sdist ("distribuído via shell installer, Docker image ou Nix"). Tentar `pip install .` num
  Linux esbarra nisso e, antes, num conflito real de pin (`Pillow==13.0.0` do agente contra
  `pillow==12.3.0` do `browser-harness`). Use a imagem oficial.
- **Em `/mnt/c` o `chown` é no-op** (drvfs): a imagem exige `/opt/data` com uid 10000 e falha com
  `unsafe_control_path`. Volume em ext4 dentro da distro resolve — e é por isso que o `quadro.json`
  (que fica em `bin/quadro`, no Windows) não é o volume do worker.
- **O `--env-file` tem de ir em caminho WSL.** Passar `C:\Users\…\.env` para o podman dentro da
  distro produz `parsing file "C:Usersfelipe…"` (barras comidas). Converta `C:\x` → `/mnt/c/x`.
- **Use `--init`** e o entrypoint padrão da imagem; sobrescrever o entrypoint gera aviso de PID 1 e
  zumbis.
- **Primeira execução custa ~10-15 s** de partida do container por cartão, além do modelo. Com
  `paralelo` alto isso pesa.
- **O worker de container não vê `/mnt/c`, `data/ebserh` nem o `kanban.db` da sessão**, e não herda
  perfil de navegador nem COM. Cartão de SEI/e-mail executado ali devolve bloqueio honesto (registrar
  e parar, nunca autenticar por conta própria) — o comportamento correto, não um defeito a
  "uniformizar". O cofre vai junto; a sessão não.
- Em Linux/macOS o daemon chama `podman`/`docker` direto; no Windows via `wsl.exe -d <distro> -u root --`.
  `autonomo.py` já resolve os três casos e cai para o host se `worker` não for `container`.

## Contadores do header

`rodando` = cartões em `em_andamento`. `prontos` = na fila, com executor e com slot livre, sem
bloqueio. `aguardando subagente` = na fila mas com executor no limite ou sem executor.
`bloqueados` = na fila esperando dependência. Ele usa esse recorte para decidir onde intervir.

## Preferências de UX já aprovadas (não perguntar de novo)

- Desfazer de ~6 s em mover/priorizar/status em vez de confirmação prévia; confirmação só para o
  destrutivo.
- Atalhos `/` busca · `n` novo cartão · `Esc` fecha · `m` foca o seletor de status, com rodapé fixo
  listando as teclas.
- Indicador de saúde do watcher no header (verde < 90 s, amarelo atrasado, vermelho sem resposta).
- Filtros persistidos em `localStorage`: executor, tag, "só depende de mim", "só bloqueados",
  "modo compacto"; resumo `N de M cartões` sempre visível.
- Selo `PARADO HÁ N DIA(S)` em cartão em execução sem atualização há mais de um dia.
- Rascunho do campo de resposta em `sessionStorage` — o auto-reload de 4 s não pode apagar o que ele
  está digitando; limpar a chave quando a mensagem é enviada.
- Evitar: mais cores por coluna, animação longa, modal dentro de modal, campo obrigatório na criação.

## Migrar carimbos escritos em UTC

Quando o quadro rodou dentro do container antes do fix de fuso, os carimbos ficaram 3 h à frente.
Corrigir **só o que é inconfundível**: parseie `dd/mm HH:MM`, subtraia 3 h apenas quando a hora for
maior que a hora local atual — carimbo gravado pelo servidor nativo já estava certo, e subtrair dele
introduz erro de 3 h para trás. Depois do fix, confirme com `GET /api/saude` (deve trazer offset `-03:00`).

## Verificação rápida

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8765/          # 200
curl -s http://127.0.0.1:8765/api/saude                               # hora com -03:00
curl -s -o /dev/null -w "%{http_code}\n" -X POST -H "Content-Type: application/json" \
  -d '{"id":"<id>","status":"em_andamento"}' http://127.0.0.1:8765/api/mover   # 403 sem papel=agente
python bin/quadro/quadro.py despachar -n 2 --dry                      # o que ele despacharia
```
