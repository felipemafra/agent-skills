---
name: podman-pod-local
description: "Subir, testar e encerrar pods podman locais no Windows/WSL."
version: 1.0.0
license: MIT
platforms: [windows]
tags: [podman, wsl, containers, postgres, poc, windows]
---

# Pod local com podman no Windows (backend WSL)

Ciclo completo de um pod de desenvolvimento (banco + API + proxy) nesta máquina: criar a machine,
subir, **provar** que funciona e encerrar sem perder dados. Validado com podman 5.8.3 + WSL2.

## When to Use

- "Sobe isso em container", "faz uma POC rodando", "testa o pod", "liga/desliga o podman".
- Validar schema SQL e endpoints de uma aplicação antes de seguir para implementação.
- Encerrar um pod que ficou de pé sem apagar os dados.

## Quando NÃO subir em pod (decidir antes de construir)

Container é para o que precisa de **processo isolado, estado compartilhado ou porta exposta**. Biblioteca
Python pura (SDK de orquestração, cliente de API, script de análise) roda nativa e o pod só adiciona modos
de falha:

- o WSL encerra a distro por inatividade (4c) e uma execução longa morre no meio;
- o Drive em nuvem (unidade virtual no Windows) não existe dentro do distro — quem lê PDF/caderno dele fica cego no pod;
- storage rootless × rootful separa o "sumiu o dado" em dois lugares para procurar;
- custo recorrente: Quadlet, `.wslconfig`, holder destacado — para rodar o que já roda com `python x.py`.

Só pague isso quando pelo menos um for verdadeiro: (a) o serviço precisa ficar no ar e ser alcançado por
outra máquina, (b) o estado precisa ser lido das duas máquinas (aí o banco vai em pod e o código não muda),
(c) o insumo é não confiável e precisa de ambiente isolado, (d) **outra machine já está de pé para outro
projeto** — nesse caso não sequestre a conexão dela: machine nova com nome próprio (`podman-<projeto>`).

Carga de trabalho é I/O de API, não CPU: 12 núcleos ociosos esperando resposta não se resolvem com
container; paralelismo se resolve com `asyncio` no processo.

## Procedimento

### 1. Estado das machines

```bash
podman machine list                     # NAME / STATE / CPUS / MEMORY
podman machine start <nome>
```

`podman machine start` na machine padrão pode falhar com `WSL_E_DISTRO_NOT_FOUND` — a distro nunca
foi registrada. Não insista: crie uma machine dedicada ao projeto.

```bash
podman machine init podman-<projeto> --cpus 4 --memory 6144 --rootful
podman machine start podman-<projeto>
```

**`--rootful` não é opcional quando o pod vai ser operado com `sudo`/root dentro da distro.** Sem ele a
machine nasce com `Rootful: false`, o serviço rootless dela não sobe (`mkdir /run/user/1000: permission
denied` → *"Most likely podman will fail"*) e a conexão `<machine>-root` existe mas aponta para um
podman que não é o que você usa. Pela doc (`podman-machine-init(1)`), `--rootful` é o que define a
conexão remota padrão da machine; sem isso a machine fica decorativa — ver pitfall "machine decorativa".

A default costuma vir com 2 GiB, insuficiente para Postgres + API. `podman machine set --memory 4096`
altera uma existente; criar outra é mais limpo e não quebra o que já usava a default.

### 1b. Cliente do Windows continua na machine antiga

Sintoma: `podman machine start podman-<projeto>` responde `started successfully`, e o `podman` do
Windows em seguida falha com `unable to connect to Podman socket: dial tcp 127.0.0.1:<porta>:
connectex: actively refused`. Não é pod quebrado: cada machine tem **porta SSH própria**, e o cliente
do Windows segue apontado para a conexão `default` (a antiga, parada).

```bash
podman system connection list      # confira o URI/porta de cada machine e quem está com default=true
```

A coluna `Default=true` na machine errada explica o erro; o `podman info` falhar enquanto
`podman machine list` mostra `Running` é a assinatura disso.

**Não troque o default global para resolver isto.** `podman system connection default <nome>` define o
destino padrão do **serviço** Podman para todo o CLI do usuário — é um controlador, não a machine de um
projeto. Apontar o default para a machine do projeto faz todo `podman` da máquina (inclusive de outros
projetos) ir para lá, e a correção quebra no dia em que existir uma segunda machine. Escopo correto: por
comando ou por ambiente, dentro do script do projeto.

```bash
# _conn.sh sourced pelos scripts do projeto
CONN="${PODMAN_CONNECTION:-${CONTAINER_CONNECTION:-$(podman machine list --format '{{.Name}}' | grep -m1 -- '-<projeto>')}}"
PODMAN="podman"
[ -n "$CONN" ] && PODMAN="podman --connection=$CONN"
```

Assim o script funciona em qualquer máquina (o nome da machine muda, a resolução não) e o default do
usuário fica intocado. Só mude o default se o próprio usuário pedir.

Se o cliente continuar recusando mesmo com `--connection`, siga pelo podman **de dentro** da distro
(seção 2) apenas como **diagnóstico/recuperação pontual** — nunca como modelo de operação — e não
conclua que a machine subiu quebrada.

Antes de afirmar qualquer coisa sobre o pod, meça o estado pela API da própria machine:

```bash
podman machine inspect <machine> | grep -E '"Rootful"|"LastUp"|"State"'   # LastUp 0001-01-01 = nunca startada pelo podman
podman --connection=<machine>-root pod ps -a
podman --connection=<machine>-root volume ls          # o pod só existe se os volumes estiverem AQUI
```

`podman machine list` mostrando `Stopped` **não** autoriza dizer "o pod está parado": pode não haver pod
nenhum naquele storage. Só depois de listar containers/volumes pelo socket da machine é que se fala em
"parado" ou "de pé".

### 2. Se o cliente do Windows não falar com a machine (diagnóstico)

Uso legítimo: inspecionar/consertar. **Não** crie pod nem rode `kube play` por aqui em regime — o que
você criar com `-u root` fica fora da API da machine e desaparece do `podman machine`/`--connection`
(é o caminho que produz a machine decorativa).

Sintoma: `podman` no Windows dá `Acesso negado` na chave SSH. Use o podman **de dentro** da distro:

```bash
MSYS_NO_PATHCONV=1 wsl.exe -d podman-<projeto> -u root -- podman pod ps
MSYS_NO_PATHCONV=1 wsl.exe -d podman-<projeto> -u root -- podman kube play /mnt/c/.../pod.yaml
```

No git-bash/MSYS, `MSYS_NO_PATHCONV=1` é obrigatório: sem ele `/F`, `/PID` e caminhos com barra são
convertidos e o comando falha com "argumento inválido".

**O nome da distro tem prefixo:** machine `meu-projeto` = distro `podman-meu-projeto`. Usar
`wsl.exe -d meu-projeto` devolve `WSL_E_DISTRO_NOT_FOUND` (código 127). Conferir com `wsl.exe -l -q`.

**`podman machine start` pode falhar com o pod já utilizável:** sai `Error: machine did not transition
into running state: ssh error: machine not in running state`, mas `wsl.exe -d podman-<machine> -u root --
podman info` responde normalmente. Não insistir no start — seguir pelo podman de dentro da distro.

### 3. Se o pod não subir rootless

Erros de `aardvark-dns`/`dbus` e container que reinicia em loop com PID 1 diferente de `init`:
habilite systemd na distro da machine e reconstrua a imagem no storage do root.

```bash
# dentro da distro
printf '[boot]\nsystemd=true\n' >> /etc/wsl.conf
# no Windows
MSYS_NO_PATHCONV=1 wsl.exe --terminate podman-<projeto>
```

Depois subir o pod de novo. `hostPath` no `pod.yaml` tem de ser caminho **do WSL** (`/mnt/c/...`), não
`C:\...`.

### 4. Provar que funciona (não basta o container estar Up)

Colete sempre três evidências distintas:

1. **containers**: `podman ps --format "{{.Names}} {{.Status}}"` (postgres tem de estar `healthy`);
2. **aplicação**: `curl -s localhost:<porta>/health` e um endpoint autenticado de verdade;
3. **banco**: uma consulta direta no psql dentro do container e **um teste de regra** — por exemplo
   inserir uma linha que deve ser rejeitada por constraint e conferir que a contagem não mudou.

Se os três não fecham, o pod não está provado. Em particular: **aplicação que responde de dados em
memória não prova o banco**. Rode a mesma pergunta no psql; se a API devolve 2 itens e o banco tem 12,
confira o contrato do endpoint (pode ser raiz só) antes de gritar inconsistência — e registre o que
é stub.

### 4b. Quando a app responde de stub e não do banco

Sintoma: pod no ar, `/health` 200, e no entanto a resposta não vem do banco. Diagnóstico rápido, nesta ordem — cada um custa um `grep`:

1. `grep -n "memoria\|in-memory\|stub\|fonte" api/main.py` — muito esqueleto devolve `"fonte": "memoria-poc"` no `/health` e mantém listas Python em memória no lugar do repositório;
2. `cat api/requirements.txt` — sem `psycopg`/driver a app **não pode** estar lendo o Postgres, por mais que o banco esteja impecável;
3. `grep -n DATABASE_URL pod.yaml` — senha `***` é placeholder e quebra no primeiro uso real;
4. compare a contagem da API com o `count(*)` no psql **antes** de chamar de bug: endpoint de árvore devolve só as raízes e aninha os filhos — leia o handler antes de acusar inconsistência.

Para fechar: driver no `requirements`, uma camada `repo.py` com as mesmas consultas usando as funções/views do banco, os mesmos modelos Pydantic na saída, `/health` informando `fonte: postgres`, e carga idempotente (coluna de origem para separar seed fictício de dado real). Só depois de um `count(*)` no psql bater com a resposta da API o stub deixou de existir.

### 4c. Serviço de longa duração (app que precisa ficar no ar)

**A causa medida não é "falta de processo segurando a distro".** O WSL derruba distro e VM por
inatividade, processo ou não: `instanceIdleTimeout` em `[general]` do `.wslconfig` (padrão **15000 ms**)
e `vmIdleTimeout` em `[wsl2]` (padrão **60000 ms**). Sintoma que denuncia isso: pod `Up` e a distro
`Stopped` segundos depois, porta `000` no Windows mesmo com o container respondendo 200 por dentro.

Receita correta, sem `sleep infinity` (que **não** impede o desligamento e morre junto com a sessão do
agente):

```ini
# %UserProfile%\.wslconfig
[wsl2]
vmIdleTimeout=86400000
[general]
instanceIdleTimeout=-1
```

```bash
# dentro da distro: systemd PID1 (sem isso não há dono do ciclo do pod)
printf '[boot]\nsystemd=true\n' >> /etc/wsl.conf && wsl.exe --terminate podman-<projeto>
loginctl enable-linger user          # sessão do usuário sem login
```

Unidade **Quadlet** de usuário — não template `podman-kube@`, não `kube play` na mão — em
`/home/user/.config/containers/systemd/<app>.kube` (`[Kube] Yaml=<app>.yaml`,
`[Install] WantedBy=default.target`) com o manifesto em `<app>.yaml` no mesmo diretório.
O gerador roda `podman kube play --replace` e `kube down` no stop, e a unidade entra em
`default.target.wants` sozinha — `systemctl --user enable` responde `transient or generated` e **isso é
normal**, não é erro.

O manifesto tem segredos e o Drive em nuvem **não existe no WSL**: o script copia para o ext4 da distro
(`cat > .../app.yaml`), nunca aponta para a unidade virtual do Drive.

Última peça no Windows: a distro não sobe sozinha no boot. Atalho/`.vbs` em
`Startup` chamando `podman machine start podman-<machine>` (comando oficial). Encadeamento provado:
`wsl --shutdown` → vbs → pod no ar com os mesmos volumes.

O trecho abaixo fica como histórico de um caso anterior (holder); prefira o Quadlet.

```ini
# /etc/systemd/system/<app>.service — o container é definido na unidade, não criado à mão
[Service]
Type=simple
ExecStartPre=-/usr/bin/podman rm -f <app>
ExecStart=/usr/bin/podman run --name <app> -p 127.0.0.1:8765:8765 \
  -v /mnt/c/.../<app>:/app:Z -e TZ=America/Sao_Paulo <imagem>
ExecStop=/usr/bin/podman stop -t 10 <app>
Restart=always
RestartSec=5
[Install]
WantedBy=multi-user.target
```

```bash
systemctl enable --now <app>.service      # dentro da distro
wsl.exe -d podman-<machine> -u root -- sleep infinity   # segura a distro viva (no Windows, background)
```

Verificado: com o holder de `sleep infinity` ativo, `Up` cresce e a porta responde estável; sem ele,
volta o loop. No login do Windows, um `.bat` na pasta Startup chamando `wsl … sleep infinity` e depois
`systemctl start <app>` resolve sem Agendador de Tarefas. `--restart=always` **não** basta para serviço de uso diário: sem `instanceIdleTimeout=-1` a distro (e
a VM) desligam por inatividade e o container fica `Exited (0)` até alguém chamar a distro de novo.

**O holder tem de ser destacado do processo que o criou.** Se você sobe o `sleep infinity` como
`terminal(background=true)` do agente, ele morre junto com a sessão/limpeza de background e leva a
distro e o serviço com ele — o usuário vê a app cair horas depois sem ninguém ter tocado nela. Lance
desacoplado e prove que sobreviveu:

```bash
powershell.exe -NoProfile -Command "Start-Process -WindowStyle Hidden -FilePath wsl.exe \
  -ArgumentList '-d','podman-<machine>','-u','root','--','sleep','infinity'"
# depois: wsl.exe -d podman-<machine> -u root -- bash -lc 'ps aux | grep -c "[s]leep infinity"'
```

Em código de daemon, faça o auto-cura ser idempotente antes de cada ciclo: se o HTTP falhar, subir
distro + `systemctl start <app>` e esperar ~20×2 s antes de desistir — é o que transforma uma queda
do WSL em 20 segundos de indisponibilidade em vez de serviço morto até alguém notar.

### 4e. Porta publicada que para de encaminhar (app sã, rede do WSL quebrada)

Sintoma: `podman exec <c> curl …` devolve **200**, `curl` dentro da VM devolve **000**, `curl` do
Windows devolve **000**, e o `netstat` do Windows até mostra listener em `:8765` (proxy velho). Reiniciar
container, `--network=host` e mexer na unidade **não resolvem** — não é a app nem o forward do conmon,
é o relay Windows→WSL que ficou inconsistente.

Diagnóstico nesta ordem, uma chamada cada:

1. app: `podman exec <c> curl -s -o /dev/null -w %{http_code} http://127.0.0.1:<porta>/`
2. bind na VM: `ss -ltnp | grep <porta>` e `curl` de dentro da distro
3. Windows: `netstat -ano | grep :<porta>` e `curl`

Com (1) 200 e (2)/(3) 000, o conserto é resetar a pilha do WSL — `wsl.exe --shutdown`, esperar ~6 s,
subir o holder destacado (4c) e `systemctl start <app>`. Sai `200` nos dois lados. Depois de um
`wsl --shutdown`, espere o poll de até ~40 s antes de concluir qualquer coisa: o forward volta junto
com o serviço, não antes.

### 4d. Trocar nativo ↔ pod sem derrubar o serviço

Alternar as duas formas na mão deixa a porta ocupada por proxy velho e o usuário com a app fora.
Escreva um script: para o nativo, sobe a unit, **polling de até 40 s** em `curl -o /dev/null -w %{http_code}`,
confirma `200` e, se não vier, faz rollback sozinho (para a unit e sobe o processo nativo). Um único
`curl` logo depois do start devolve `000` com o serviço são — não conclua "a publicação de porta não
funciona" antes de esperar.

### 4f. Pod portátil com volumes nomeados (manifesto + backup no Drive)

Quando o pedido é "quero isso rodando e replicável em outro computador, com backup no Drive":
manifesto em formato **kube** (roda igual em qualquer Podman, sem `podman-compose`), volumes
**nomeados** via `persistentVolumeClaim` — `podman kube play` cria um volume nomeado com o nome da
claim, e isso evita o problema de `chown` em `/mnt/c` (drvfs).

`kube play` **não lê arquivo de env**: mantenha `pod.yaml.tpl` com placeholders (`__SECRET_KEY__`) e
renderize para `pod.yaml` no `deploy.sh` (bloco Python de `str.replace`, não `sed` — senha com `/`,
`&` ou `+` quebra sed). O manifesto renderizado contém os segredos: ele fica **fora** da pasta
sincronizada; o `.env` mora em `~/.config/<app>/.env` com `umask 077`, e a pasta do Drive guarda só
tpl + scripts + `.env.example`.

Portabilidade fecha com dois pares de comandos:

```bash
# backup (dados)
for v in <vol1> <vol2>; do podman volume export "$v" | gzip -1 > backup/$v.tar.gz; done
podman save -m -o backup/imagens.tar <img1> <img2> <img3>     # imagens para uso offline
# restore em outra máquina
podman load -i backup/imagens.tar
podman volume exists "$v" || podman volume create "$v"
gunzip -c backup/$v.tar.gz | podman volume import "$v" -
```

`podman volume export` só é consistente com o container/pod parado. Para **banco de dados**, não exporte
o volume nem pare o serviço: use `podman exec <db> pg_dump -U <user> -Fc <db> > backup/db.dump`, que é
snapshot transacional com o banco no ar. Parar a app não basta — o Postgres segue escrevendo WAL, então
"app parada + export de pgdata" ainda pode restaurar até a metade de uma transação. Volumes de **arquivo**
(`media`, `data`, `uploads`) são imutáveis e podem ser exportados a quente.

Receita completa de pod documental (volume nomeado, `pg_dump`, espelho navegável do `media/` no Drive,
restore provado em machine nova): skill `acervo-documental-paperless`.

### 5. Encerrar preservando dados

```bash
MSYS_NO_PATHCONV=1 wsl.exe -d podman-<projeto> -u root -- podman kube play --down /mnt/c/.../pod.yaml
podman machine stop podman-<projeto>
```

- `kube play --down` remove pod e containers e **mantém os volumes nomeados** — é o encerramento
  correto quando os dados devem sobreviver. Confira com `podman volume ls`.
- `podman machine stop` **sem nome** para a machine *default* e deixa a sua rodando. Sempre passe o nome.
- Confirme o encerramento por fora: `curl` na porta da API deve falhar (`http_code=000`).

## Pitfalls

- **Rootful × rootless: `podman --connection=<machine>` é ROOTLESS**, com storage em
  `/home/user/.local/share/containers/storage`; `wsl -u root -- podman` olha `/var/lib/containers`, que
  fica vazio. Concluir "os volumes foram apagados" olhando o storage do root foi erro real: os 941 MB de
  `media` estavam no storage do usuário. Antes de qualquer alarme de perda, liste os dois.
- **`podman machine start` pode responder `machine did not transition into running state: ssh error` e
  a machine estar funcionando** (o cliente conecta e o pod sobe). Confirme por `podman info`, não pela
  mensagem do start.
- **Quadlet `.kube` NÃO é YAML do Kubernetes**: o arquivo é uma unidade systemd com `[Kube]` +
  `Yaml=arquivo.yaml`. Jogar o manifesto dentro de `x.kube` gera
  `file contains line 1: "apiVersion: v1" which is not a key-value pair`.
- **CRLF quebra unidade gerada**: arquivo escrito do Windows entra com `\r`; passe por `tr -d '\r'` antes
  de `daemon-reload`.
- **`systemctl --user enable` em unidade Quadlet falha** com `transient or generated` — é esperado: a
  unidade é ligada por `WantedBy=default.target` escrita pelo gerador.
- **Google Drive (unidade virtual no Windows) não existe dentro do WSL.** Ele não é montado em `/mnt/<letra>`: a unidade do Drive é virtual. Backup guardado no Drive **não é restaurável direto** de dentro da distro — copie primeiro para um disco real (`C:`) e leia de `/mnt/c/...`.
- **`podman machine` nova nasce sem systemd e a rede falha** com `netavark: aardvark-dns failed to start: Transport endpoint is not connected`. Antes de subir pod numa machine recém-criada: `printf '[boot]\nsystemd=true\n' >> /etc/wsl.conf` e `wsl.exe --terminate <distro>`.
- **Não aninhe `bash -lc "for v in ...; podman volume import app-\$v"` a partir do git-bash.** O `$v` é expandido no shell externo e vira vazio (cria volume `app-`). Escreva um `.sh` no disco e execute com `wsl.exe -d <distro> -u root -- bash /mnt/c/.../script.sh`.
- **`podman images --format` aceita UMA referência, não uma lista.** Para identificar versão de várias imagens, use `podman image inspect --format '{{.Id}}'` por imagem; senão o hash sai vazio e o backup "pula" a gravação como se já existisse.
- **Backup com `podman save` de todas as imagens a cada execução domina o espaço** (2,7 GB contra 9 MB de dados reais). Separe em dois artefatos: dados por timestamp e imagens por hash de versão, gravadas só quando mudam.

- **Volume em `/mnt/c` não aceita dono fixo.** Imagem que exige uid específico (ex.: `10000`) falha
  com `unsafe_control_path` porque `chown` em drvfs é no-op: o arquivo continua com o dono do Windows
  por mais que você rode `chown` como root. Para volume dessas imagens use **ext4 dentro da distro**
  (`/var/lib/<app>`) e copie para lá o que a app precisa (`config`, `skills`).
- **Caminho de `-v`/`--env-file` passado ao podman dentro da distro tem de ser caminho WSL.**
  Mandar `C:\Users\…\.env` produz `parsing file "C:Users…"` (as barras somem no caminho MSYS→WSL).
  Converta `C:\x` → `/mnt/c/x` antes de montar; script em Python resolve com
  `os.path.splitdrive` + `replace("\\", "/")`.
- **Caminho de origem/destino do `podman cp` (executado no Windows) tem de ser caminho Windows.**
  Passar `/tmp/x.tar` ou `/c/Users/...` devolve `could not be found on the host`; o binário é nativo e
  não traduz MSYS. Converta com `cygpath -w "$ARQ"` antes de chamar, e o mesmo vale para o destino de
  `cp` (o diretório alvo precisa existir antes, criado com `mkdir -p`).
- **Teste de portabilidade em machine nova precisa de porta diferente.** Restaurar o backup numa segunda
  machine e subir o mesmo manifesto colide na porta do pod de produção (`port already in use`).
  Renderize uma cópia com outra porta (`sed 's/hostPort: 8000/hostPort: 8010/'`), suba, compare os dados
  entre as duas instâncias e **destrua a machine de teste** (`podman machine rm -f <nome>`) no fim.
- **Worker one-shot: `podman run --rm --init … <img> -z "…"`.** Sem `--init` o processo fica como PID 1
  sem reaper e acumula zumbis; sobrescrever o entrypoint da imagem também dispara aviso de PID 1 —
  passe o argumento para o entrypoint padrão em vez de trocá-lo.
- **Não confie no relógio do container para carimbo que o usuário lê.** A imagem roda em UTC: `datetime.now()`
  lá dentro grava 3 h à frente de Brasília, e o sintoma aparece em dado de negócio ("atualizado 15:07" às
  12:07). Corrija **no código** com `ZoneInfo("America/Sao_Paulo")` e fallback de offset fixo −3 (Brasil sem
  horário de verão desde 2019, e imagem slim não traz `tzdata`); `-e TZ=` na unidade resolve só quando a libc
  tem base de fusos. Depois prove por um endpoint que devolva ISO com offset (`-03:00`), não pelo `ps`.
  Ao corrigir carimbos já gravados, não subtraia 3 h de tudo: o que foi escrito pelo processo nativo já estava
  local — só o que está à frente da hora atual é UTC.
- **Container "Up X segundos" repetido não é crash da app**: é a distro WSL sendo encerrada por
  `instanceIdleTimeout`/`vmIdleTimeout` (ver 4c). Mexer no `.wslconfig` antes de investigar log de
  aplicação.
- **`000` vindo do Windows não é código de erro, é ausência de resposta.** Antes de revisar a app,
  responda "a app responde lá dentro?": `podman exec <c> curl …` = 200 + `curl` na VM = 000 significa
  problema de encaminhamento, e a solução é `wsl --shutdown` (4e), não editar código nem trocar para
  `--network=host`.
- **Teste de capacidade de imagem é um cartão/prompt, não uma sequência de palpites.** Pergunte ao
  container o que ele tem (`pdftotext -v`, `tesseract --version`, `import imaplib`) com a mesma montagem de volume que o worker real usa — assim o resultado prova a
  portabilidade de uma vez, em vez de uma dependência por rodada.
- **`000` do Windows logo após subir não prova porta quebrada.** O forward só entra depois de o
  container bindar; poll até ~40 s antes de mudar a configuração (com `--network=host` a app precisa
  bindar `0.0.0.0`, e aí a bolinha é outra).
- **Não mate processos enquanto o container está subindo**: sobra proxy/conmon órfão na porta e o
  próximo start parece falhar sem motivo. Pare, espere a porta liberar (`netstat`), depois suba.
- **Worker de documento (PDF -> texto, custo zero de token):** imagem `docworker` com
  `poppler-utils tesseract-ocr tesseract-ocr-por qpdf python3` (debian bookworm-slim, 225 MB). Uso:
  `podman run --rm -v <dir>:/app:ro -v <docs>:/in:ro -v <dir>/out:/out docworker:1 "python3 /app/extract.py '/in/x.pdf' /out"`.
  Devolve JSON com páginas, páginas que precisaram de OCR (`pdftoppm -r 300` + `tesseract -l por`),
  caracteres e tokens estimados. Medido nesta máquina: 22 páginas com camada de texto em 2 s, 94 mil
  caracteres. **PDF com camada de texto já pode ser lido diretamente sem container** — o worker paga por si
  em (a) escaneado sem camada, (b) lote grande fora do contexto, (c) PDF não confiável isolado.
  Passar o script e os arquivos por `-v` (não COPIAR no build) para não reconstruir a imagem a cada ajuste.
  `-l por` no tesseract é obrigatório: sem o pacote de idioma o OCR sai com acentuação quebrada.
- **Credencial placeholder em `pod.yaml`** (`postgresql://user:***@host/db`) passa despercebida
  enquanto a app não usa o banco e quebra no instante em que o driver entra. Ao escrever o manifesto,
  deixe a senha vindo de `secret`/env real e anote no README o que falta.
- Não use `podman-compose` como pré-requisito: nesta máquina ele não existe; `kube play` cobre o mesmo.
- **`kube play` não expande variável de ambiente nem lê `--env-file`.** Placeholder no manifesto sem
  renderização prévia sobe container com a string literal (`__DB_PASSWORD__`) e o app falha na conexão
  ao banco só na primeira consulta — sintoma tardio e confuso. Renderize sempre no `deploy.sh`.
- **Não misture bind mount do Drive com imagem que roda como uid fixo** (paperless roda `10000`): o
  volume nomeado resolve; `-v /mnt/c/...` reproduz `unsafe_control_path` mesmo como root.
- **Machine decorativa: criada sem `--rootful` e operada por `wsl.exe -d <distro> -u root -- podman`.**
  A machine continua listada em `podman machine list` (é o mecanismo documentado no Windows, `podman-machine(1)`),
  mas não orquestra nada: `Rootful: false`, `LastUp: 0001-01-01`, serviço rootless morto por falta de
  `/run/user/1000`, e o pod vive num storage que o socket da machine não enxerga. Consequência prática:
  `podman machine start` "sobe" a machine e o serviço continua fora do ar, porque o ciclo de vida do pod
  ficou amarrado a comandos `wsl.exe`. Corrija criando a machine com `--rootful` e passando a operar tudo
  por `--connection=<machine>-root`; `wsl.exe` fica só para diagnóstico.
- **Antes de relatar estado de serviço, liste o storage certo.** `podman machine list` parado + porta
  `000` não distingue "pod parado" de "pod inexistente". `podman volume ls`/`pod ps` pelo
  `--connection` correspondente resolvem a dúvida em uma chamada; sem isso, um acervo aparentemente
  "só desligado" pode já ter perdido volumes — e o usuário descobre pela sua resposta errada.
- `podman machine stop`/`start` sem argumento agem na default — erro que deixa a machine do projeto no ar.
- Depois de `--down`, o volume fica; `podman volume rm` é que destrói os dados. Nunca rode sem pedido.
- Guarde as saídas brutas (psql, curl) num log do projeto: relatar "está no ar" sem log é o que faz o
  usuário descobrir a falha depois.

## Verificação

- [ ] Estado lido pelo socket da machine (`--connection=<machine>-root`): `pod ps` e `volume ls` batem
      com o esperado — e não por `wsl.exe`.
- [ ] `podman machine inspect` mostra `Rootful: true` e `LastUp` coerente (não `0001-01-01`).
- [ ] `podman ps` mostra os containers do pod, banco `healthy`.
- [ ] `/health` responde e um endpoint real devolve dado coerente com o banco.
- [ ] Uma regra do schema foi exercitada (insert rejeitado / contagem estável).
- [ ] Log com as saídas reais salvo no diretório do projeto.
- [ ] Ao encerrar: pod removido, volume preservado, machine parada pelo nome, porta sem resposta.
- [ ] Serviço de longa duração sobrevive a reinício da distro: `wsl --terminate <distro>`, religar,
      `systemctl is-active <app>` = `active` e `curl` = `200` (três medidas seguidas valem mais que uma).
