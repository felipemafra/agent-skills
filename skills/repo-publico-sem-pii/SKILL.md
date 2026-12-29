---
name: repo-publico-sem-pii
description: "Tornar skill/repo público genérico, sem PII e testado."
version: 1.1.0
author: Hermes Agent
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [git, github, skills, pii, lgpd, publicacao]
---

# Publicar skill/repositório sem PII

## When to Use

Quando o usuário pede que uma skill, automação ou repositório dele sirva para **outra pessoa**
("genérico", "qualquer usuário da Rede Ebserh pode usar", "vou publicar no GitHub"). O entregável
não é só remover nome: é o código rodar na máquina de um estranho sem nenhum valor deste aqui
(login, unidade, caminho, id de setor) e a prova disso.

Vale para repositório já existente (sanitizar) e para repo novo (nascer limpo).

## Regra permanente: agnóstico de agente

Skill publicada tem que rodar em **qualquer** agente (Hermes, Claude Code, Codex, Gemini CLI,
Antigravity, subagente). Antes do commit, varrer e remover:

```bash
grep -rniE 'hermes|claude|gemini|codex|antigravity|subagent|browser_vault|skill_view' \
  --include='*.md' --include='*.py' . | grep -v '^./LICENSE'
```

- **Frontmatter sem marca de agente**: fora `author: Hermes Agent` e o namespace
  `metadata:\n  hermes:\n    tags:` — `tags` no nível raiz é portável.
- **Env var com nome neutro e compatibilidade**: primária `BW_URL`, não `HERMES_BW_URL`; ao trocar,
  leia a nova e caia para a antiga (`os.environ.get("BW_URL") or os.environ.get("HERMES_BW_URL")`)
  para não quebrar a máquina do dono.
- **Nada de ferramenta do agente no caminho**: só `playwright`, `urllib`/`requests` e stdlib.
- **Script que a skill usa mora dentro dela.** `scripts/` da própria skill, nunca
  `python ../outra-skill/scripts/x.py` como único caminho: quem aponta o agente para o repo
  importa **uma** skill, não o vizinho. Ver o passo 7 (empacotamento).
- **Falha de dependência com mensagem de instalação**: `except ImportError: print("falta playwright:
  pip install -r requirements.txt && python -m playwright install chromium")` e saída ≠ 0 — o erro
  é o primeiro contato de quem baixou, e sem a linha exata ele não sabe o que instalar.
- **Mensagem ao usuário no README** fala "seu agente", com exemplos plurais de diretório de skills —
  não instruções de uma ferramenta só.

## Procedimento

### 1. Trabalhar sobre um clone raso, nunca na cópia de trabalho do usuário

```bash
git clone --depth 1 https://github.com/<dono>/<repo>.git "$SCRATCH/repo"
```

Editar no clone do scratch, commitar lá e só então empurrar. Se o resultado ficar errado, a cópia
local dele continua intacta.

### 2. Varredura de PII por categoria, não por intuição

```bash
python <skill>/scripts/scan_pii.py "$SCRATCH/repo"            # contagem por categoria
gpython <skill>/scripts/scan_pii.py "$SCRATCH/repo" --lista    # arquivo:linha:trecho
```

Categorias que a varredura cobre: e-mail, CPF/CNPJ, matrícula/SIAPE, telefone, CEP, caminho de
usuário (`C:\\Users\\...`, `/home/...`), login curto (`.nome`), `selOrgao=<n>` e id numérico de <!-- pii-allow -->
unidade, nome próprio, nº de processo.

Varrer **também** por termo de domínio que denuncia o dono: sigla do hospital, nome do setor,
substring de unidade usada em `select`. Foi esse grep, e não o regex de PII, que achou o
`selOrgao=18` e o nome do setor embutidos.

O regex de `nome_proprio` e de `login_colega` dá falso positivo (nome de tecnologia, `arquivo.md`):
use `--lista` e julgue linha a linha. A contagem serve para comparar antes/depois, não para
afirmar "limpo" sem leitura.

### 3. Classificar cada acerto antes de apagar

Três destinos, e a decisão precisa ser dita ao usuário no fim:

| Acerto | Destino |
|---|---|
| Dado de pessoa (e-mail, nome de colega, login, matrícula, telefone, id de usuário) | **placeholder** |
| Valor que muda por instalação (URL da unidade, região, sigla do HU, id de `selOrgao`) | **placeholder + variável de ambiente** |
| Identificador institucional público (domínio do órgão, porta do daemon local, nome de campo do formulário, nº de processo de ato publicado) | **mantém** |

Placeholders por tipo, para o texto ficar legível: `<sigla-do-seu-hu>`, `<codigo-da-sua-unidade>`,
`<login-do-colega>`, `<sobrenome>`, `<regiao>`, `<setor>`, `NNNNN.NNNNNN/AAAA-NN`.
Mascaramento (`12***34`) pode ficar: é exemplo do padrão, não dado real.

Nº de processo de **ato normativo publicado** fica; nº de processo interno do usuário sai. Se
estiver na dúvida, mantém e declara na resposta — apagar citação oficial empobrece a skill.

### 4. Parametrizar o script: argumento > env var > fail-fast

Regra: o valor específico da instalação vem de `--flag` (com env var de mesmo nome) e o script
**falha com mensagem útil** quando nada foi passado, em vez de montar URL com `<regiao>` literal.

```python
REGIAO = os.environ.get("BSE_REGIAO", "<regiao>")
...
def main():
    if REGIAO.startswith("<") or not SIGLA or SIGLA.startswith("<"):
        raise SystemExit("Defina BSE_REGIAO e BSE_SIGLA, ex.: BSE_REGIAO=sudeste BSE_SIGLA=huabc")
```

Filtro de unidade lido da página: comparar por **substring case-insensitive** da `option`, nunca por
placeholder literal — placeholder nunca casa com a `option` real e o script passa a fazer nada em
silêncio.

**Import de dependência opcional dentro da função**, não no topo: `playwright`, `PIL` e afins
quebram `--help` em máquina sem o pacote, e `--help` é justamente o teste de sanidade que roda
numa instalação limpa.

### 5. Provar que continua funcionando (gates antes do push)

1. `python -m py_compile` em **todos** os scripts tocados — rc 0 em cada.
2. `--help` em cada script com CLI — rc 0 sem dependência opcional instalada.
3. Rodar o script sem as env vars e confirmar que ele **sai com erro claro** (rc ≠ 0).
4. Rodar com env var fictícia (`BSE_SIGLA=huabc`) e confirmar rc 0.
5. Reexecutar a varredura do passo 2 e relatar o que sobrou — total declarado é total recontado.
6. **Instalação limpa, do clone público, não da cópia de trabalho:** `git clone` do GitHub para outro
   diretório + `python -m venv` novo + `pip install -r requirements.txt` + `verificar.py` (exit 0) +
   **um comando real** do fluxo. Rodar só na cópia de trabalho prova que a sua máquina funciona, não
   que o repo funciona — é o teste que responde "quem apontar o agente para cá já consegue usar?".
   Declare o que não foi exercitado do zero (ex.: download de ~150 MB de navegador que já estava em
   cache) e o que depende do ambiente de quem instala (VPN, credencial, rede interna).

**Script que consulta API remota: exercite offline, sem credencial.** Suba um `http.server` em
thread servindo um catálogo/resposta falsa em `127.0.0.1:0`, importe o módulo com
`importlib.util.spec_from_file_location` e chame a `main()` com `sys.argv` e env de teste,
capturando o stdout (`contextlib.redirect_stdout`). Roda em segundos, não gasta token e pega o bug
de cálculo que `py_compile` e `--help` não pegam (tarifa de tier caindo no preço cheio e o relatório
então recomendando o modelo errado). **Confira os números impressos à mão**: o gate passa quando o
resultado bate com o cálculo esperado, não quando o script "não explodiu" — e a primeira asserção
que falha costuma ser expectativa errada do teste, então olhe o valor real antes de "consertar" o
script.

**Limpar efeito colateral do teste.** Script que gera árvore de pastas (`~/KB`, cache, índice) cria
lixo na máquina ao ser executado; apagar e provar que sumiu (`existe? False`) antes de commitar. O
lixo nunca entra no commit: `.gitignore` com `__pycache__/`, `*.pyc`, `.env`.

### 6. README: o que muda por HU vira tabela

O README precisa de uma seção curta "Ajustar ao seu HU" com tabela `variável → para que serve` e
um valor padrão por linha. Sem isso a skill é genérica no código e inútil na leitura.

### 6-B. `references/` gerado de corpus local: reescreva o cabeçalho e prove a completude pelo remoto

Índice, mapa ou tabela extraída de um corpus da máquina (norma baixada, PDF paginado, `data/…`)
costuma vir com um cabeçalho que conta **como foi gerado** — caminho do dump, script do perfil,
diretório de cache. Isso é justamente o que denuncia a instalação: troque o bloco inteiro por um
cabeçalho de leitura (o que o arquivo é, de que fonte veio, para que serve, qual regra de uso) antes
de publicar. O corpo (a tabela) fica como está.

Completude se prova por contagem no arquivo **publicado**, não na cópia de trabalho:

```bash
curl -sL https://raw.githubusercontent.com/<dono>/<repo>/master/skills/<nome>/references/<arquivo>.md \
  | grep -cE '^\| [0-9]+ \|'          # tem de bater com o total conhecido da fonte
```

Número que não fecha é arquivo truncado na extração — não é "quase completo".

Skill puramente documental (só `SKILL.md` + `references/`) declara no fim `## Dependências: nenhuma`
e **não** ganha `requirements.txt` de fachada; o pacote fechado do passo 7 se aplica ao que tem script.

### 6-C. Espelho: repo publicado vira a fonte canônica

Quando o mesmo procedimento existe no repo e numa skill local, a ordem "atualiza no repo" (ou
"substitui pela versão que estamos publicando") transforma o repo em **canônico** e a cópia local em
**espelho**: publique primeiro, depois propague, e deixe escrito na skill local o commit e a versão do
canônico, com a regra "divergência resolve a favor do publicado". Ao mudar **cardinalidade** (5 → 6
superfícies, 3 → 4 votos, 7 → 8 gates), o espelho não acompanha sozinho: varra o numeral e o rótulo
antigos em todos os arquivos do espelho (`grep -rnE 'cinco superf|três votos|sete gates'`) e conserte
cada acerto — prosa, tabela, checklist e template de parecer. Espelho desatualizado é pior que espelho
inexistente, porque o rito passa a ter duas versões válidas na mesma máquina.

Cópia viva em Drive (Doc de diretriz, planilha, .txt do cliente) **não** é espelho do repo e não se
sobrescreve por conta de "substitua": publicar no GitHub não altera o Doc. Diga em uma linha onde o
canônico ficou e pergunte qual alvo ele quer substituir antes de gravar no Drive.

### 7. Empacotar: a skill é um pacote fechado, não um ponteiro

Depois do push, a pergunta que vem é "e quem apontar o agente para o repositório, já consegue usar?".
A resposta tem de ser sim, e ela depende de três arquivos que se esquece de criar:

```
AGENTS.md                       # raiz do repo: ordem de execução para qualquer agente
skills/<nome>/SKILL.md          # procedimento
skills/<nome>/requirements.txt  # dependências, com o comando de instalação no cabeçalho
skills/<nome>/scripts/*.py      # tudo que o SKILL.md manda rodar
skills/<nome>/scripts/verificar.py  # portão de ambiente
```

- **`requirements.txt` + seção `Dependências` no SKILL.md**, distinguindo obrigatória de opcional, e
  para as opcionais **onde obtê-las** (ex.: skill de anonimização e de cofre em outro repo, com URL).
  Skill que só diz "use a skill X" não é instalável: a dependência externa não é baixada por ninguém.
- **`AGENTS.md` na raiz é a porta de entrada, não enfeite.** Quem aponta outro agente (Antigravity,
  Claude Code, Codex, Cursor) para o repo lê um arquivo só: verificar ambiente → configurar variáveis
  pelo nome → comando de consulta → gate de PII → regras que valem para qualquer agente (não assinar,
  não imprimir segredo, não montar URL de sessão à mão). Explicar como registrar a skill em cada
  agente (`~/.claude/skills`, `~/.gemini/skills`, …) fecha a lacuna entre "baixou" e "usou".
- **Portão de ambiente executável (`scripts/verificar.py`)**, não lista de dependências no README:
  checa versão do Python, import do pacote obrigatório, binário do navegador, variáveis de ambiente,
  credencial (só o estado: `unlocked`/`locked`, nunca o valor) e alcance de rede do alvo, imprimindo
  por item `[OK ]`/`[FALTA] -> <comando que resolve>`; exit 1 enquanto faltar algo, `--json` para CI.
  Sem ele quem instala descobre o problema no meio da execução, e o relato de falha chega como "a skill
  não funciona" em vez de "falta o chromium".
- **O portão nunca pode estourar.** Serviço que responde em formato inesperado (o `/status` do cofre
  embrulha o estado em `data.template.status`) vira `desconhecido` no relatório, não `Traceback`: um
  verificador que quebra é indistinguível de uma skill quebrada. Leia a resposta de forma defensiva e
  mostre as chaves que encontrou.
- **Nunca `cp` silencioso entre repos.** Quando o repo de perfil precisa dos mesmos scripts do catálogo
  genérico, copie com um `scripts/ORIGEM.md` declarando a fonte canônica, o comando de recópia e a
  verificação (`sha256` normalizando CRLF nos dois lados). Sem isso a mecânica se bifurca e o próximo
  conserto acontece só de um lado.
- **Dependência que é gate de segurança vem vendorada, não citada.** Skill de anonimização/LGPD que o
  perfil manda rodar antes de ler documento tem de estar **dentro** do pacote (skill inteira, com
  `ORIGEM.md`), porque no momento em que ela falta o agente segue sem o gate. Dependência só de
  conveniência (cofre, notificação) pode ficar como link para outro repo, com URL explícita.
- **Diga no README o que é cópia.** Uma seção curta listando quais skills vieram de fora e que a fonte
  canônica é o outro repo, senão alguém conserta a cópia e a divergência volta na próxima recópia.
- **Contar as peças ao anunciar**: `SKILL.md` + N scripts + requirements, e nomear o que **não** vem
  incluído. "Publicado" sem essa conferência foi o que produziu o "cadê os scripts?" duas vezes.

### 8. Commit e push com prévia

`git add -A && git commit -m "..."` no clone. **Quando o pedido é publicar, o commit local não é
entrega:** empurre na mesma sessão, com prévia e "vai" quando a ordem não veio explícita, e diga em
uma linha que o push aconteceu. Commit parado no scratch com a resposta dizendo "pronto" é o que faz
o dono voltar perguntando onde estão os arquivos — e a resposta certa nessa hora é empurrar e provar,
na mesma chamada, que o remoto mudou. Mensagem de commit em pt-BR listando: parametrização, fail-fast,
placeholders, README.

Repositório público é irreversível na prática (fork, cache, indexação), então `gh repo create --public`
já publica nome, descrição e visibilidade antes do primeiro push.

### 9. Especificidade de instalação vira skill de perfil, não renome do repo

Quando a varredura mostra que só um punhado de arquivos é preso a uma instalação (um script com filtro
fixo, um template com timbre), a saída é **duas skills**: a genérica parametrizada e uma skill de
*perfil de instalação* curta (URL, órgão, ids, marcadores, regras locais) que aponta para a genérica.
Não renomeie o repositório genérico com o nome da instituição: repo pessoal com nome de órgão sugere
endosso institucional e abre discussão de titularidade, enquanto 12 de 13 skills seguem neutras.

O perfil pode ficar local se contiver nomes de servidores, contatos ou ids internos — decidir com o
dono antes de empurrar, e dizer em uma linha o que ele expõe (nomes e ids de unidade são públicos, mas
mapeiam a instituição).

Quando o dono quiser o perfil **público**, o padrão é anonimizar o exemplo em vez de esconder a skill:
placeholders para host (`https://<HOST-DO-SEI>`), sigla do órgão, ids de unidade e unidades, com o
README do repo de perfil declarando a divisão ("mecânica genérica no catálogo X; aqui só o que é da
instalação") e instruindo a preencher por variável de ambiente. Antes disso, decidir com ele qual dos
dois caminhos — repo separado público anonimizado, ou perfil só local — e registrar o que ele escolheu.
Isso exige um repo próprio: não enfie o perfil institucional no catálogo genérico "só como exemplo",
por mais que esteja anonimizado — foi exatamente a contradição que ele apontou.

## Pitfalls

- **Antes de commitar num clone, confirme que o remoto ainda existe.** Repo renomeado ou apagado deixa
  o clone local intacto e o `git push` falha com `Repository not found` só no fim, com o trabalho todo
  feito e o commit órfão. Cheque `git remote -v` + `gh api repos/<dono>/<repo> --jq .full_name` (ou
  `gh repo list`) **ao abrir** o clone; se o remoto morreu, descubra o repo atual pela API, reaplique
  as edições no clone certo e só então commite.
- **Identidade do commit é parte da sanitização.** `git config user.name`/`user.email` pode não estar
  setado (o commit falha) e, quando está, o e-mail institucional vai para o histórico público — que é
  permanente e só sai com `git filter-repo` + force-push, operação que exige ordem explícita do dono.
  Commite com `-c user.name="<nome>" -c user.email="<usuario>@users.noreply.github.com"` e confira com
  `git log -1 --format='%an <%ae>'` antes de empurrar.
- **Confirme a grafia do nome institucional antes de `gh repo create`.** Palavra do órgão no slug é
digitada de memória e sai errada ("HU Brasil" com um B; domínio `hubbrasil.gov.br`); o dono corrige no
primeiro olhar. Errado depois de criado, o conserto não é criar outro repo: `gh repo rename <novo>
--repo <dono>/<antigo> --yes` mantém redirect 301 do nome velho (prove com `curl` na URL antiga e
`gh api repos/<dono>/<novo> --jq .full_name`), e é **obrigatório** corrigir também os blocos de
`git clone`/`cd` do README, os links entre skills e o `git remote set-url origin` de cada clone local
— depois varra `grep -rIl '<slug-antigo>'` até não sobrar nada.
- **`gh` ausente não é bloqueio**: `git` direto faz commit/push. Só o `gh` que falta; o remote já
  está configurado pela clonagem.
- **`write_file` recusa sobrescrever arquivo lido com paginação parcial** ("last read with
  offset/limit pagination"). Para reescrever README/docs grandes, use `patch`/`execute_code` com
  replace de string, ou releia inteiro primeiro; e prefira `patch` a reescrever o arquivo inteiro
  quando a mudança é de poucas frases — a recusa custa a chamada e o rewrite custa a revisão inteira.
- **Conteúdo lido por `read_file` (inclusive o `read_file` do `execute_code`) vem prefixado com
  `NNN|`.** Transformar esse texto por programa (cortar cabeçalho, filtrar linhas, reescrever tabela)
  sem remover o prefixo corrompe o resultado — num split por `|` a linha `| 12 | art. 12 …` vira
  ` 12 | art. 12 …`. Normalize antes (`re.sub(r"^\d+\|", "", l)` por linha) e **valide pela contagem
  de linhas parseadas** contra o total conhecido; foi a contagem zero que denunciou a tabela destruída
  antes do commit.
- **Placeholder trocado em alguns arquivos só**: a mesma unidade costuma aparecer em `SKILL.md`,
  `references/*.md` e no docstring do script. Varra o repo inteiro e conte as ocorrências antes e
  depois — troca parcial deixa a skill genérica com um resíduo que denuncia o dono.
- **Não confunda "genérico" com "vazio"**: endereço institucional, CEP e telefone da sede são
  públicos, mas também não acrescentam nada à skill — descreva o bloco funcionalmente
  ("o rodapé que o SEI repete no pé de todo documento") em vez de reproduzir o dado.
- **Diff de fim de linha**: com `core.autocrlf=true` o git avisa LF→CRLF em quase todo arquivo; é ruído,
  não corrupção. Mas **não** passe `-c core.autocrlf=false` no `git add`: ele grava o CRLF que estava no
  disco e o commit fica com o arquivo inteiro reescrito no histórico público (aconteceu: 2 arquivos
  tocados viraram 597 linhas de diff). O conserto é declarativo — `.gitattributes` na raiz com
  `* text=auto eol=lf` (+ `*.png binary`) e `git add --renormalize .` —, nunca force-push por isso;
  e o commit de normalização vem com mensagem própria, dizendo que é só fim de linha.
- **Contagem residual não é falha**: matrícula mascarada e nº de ato público podem ficar. O erro é
  não dizer ao usuário o que sobrou e por quê.
- **A varredura por token não pega o nome da instituição escrito por extenso.** Timbre de template
  (`<NOME COMPLETO DO ÓRGÃO EM CAIXA ALTA>`) não contém sigla nem e-mail e passa ileso pelo grep: abra
  os `templates/` e exemplos de documento e leia o cabeçalho/rodapé linha a linha.
- **`py_compile` e `--help` não provam que o script funciona.** `import os` faltando e filtro fixo de
  órgão passaram pelos dois e pela leitura — o erro só aparece no caminho principal. Exercitar de fato
  cada script cujo caminho dá para rodar (contra o ambiente do próprio dono se preciso) e declarar no
  SKILL.md a cobertura verificada x o que ficou não testado.
- **Descrição da linha da tabela do README e o script precisam contar a mesma história.** Ao trocar um
  script por outro (ex.: login adaptador no lugar do antigo com órgão fixo), atualizar a linha do
  README e remover o script morto — arquivo órfão publicado vira armadilha para quem importar.
- **Atualização posterior: porte o delta substantivo, não recopie o local.** O repo publicado já é a
  versão agnóstica (placeholders `<IP>`, `<NOME_DO_DISPOSITIVO>`, `BW_URL`, caminhos genéricos) e o
  local carrega o específico (IP da casa, `G:\Meu Drive`, `%LOCALAPPDATA%\hermes`, nome de família).
  Copiar o arquivo inteiro reintroduz tudo isso — além de poder **retroceder**: script local mais
  antigo que o publicado (sem uma flag nova, sem um `import`) passa batido e o push apaga a melhoria
  do repo. Compare par a par (`difflib` arquivo a arquivo, house style ignorado) e classifique cada
  delta: substância vira edição no repo; cosmético/agent-específico fica de fora. Registre no relatório
  os pares em que o repo ganhou (nada a fazer) — são a maioria.
- **Verifique o publicado, não o local.** Depois do push, leia o conteúdo remoto e faça a varredura
  nele: `curl -sL https://raw.githubusercontent.com/<dono>/<repo>/master/<arquivo>` e a árvore via
  `api.github.com/repos/<dono>/<repo>/git/trees/master?recursive=1`. Working tree limpo prova o
  commit, não o que está no GitHub; e `gh repo create --public` já publica antes do primeiro push
  (nome, descrição e visibilidade ficam expostos na hora). Em repo com cópia entre skills, compare
  `sha256` local × remoto normalizando CRLF (o git-bash reescreve LF→CRLF sem corromper nada).
- **Exercitar a cópia descobre furo no canônico — conserte na origem.** Ao rodar o script recém-copiado
  com uma entrada que tem a forma do dado real (documento com CPF, planilha com matrícula), o defeito
  costuma aparecer no código publicado: corrija no repo canônico, empurre, recopie e compare `sha256`.
  Consertar só a cópia deixa o catálogo genérico entregando o bug para todo mundo.
- **Dois repos, um commit em cada:** catálogo genérico e repo de perfil se atualizam juntos quando a
  mecânica muda. Publique os dois na mesma rodada e relate o SHA de cada um — atualizar só o genérico
  deixa o perfil chamando uma assinatura de função que já mudou.
- **Conteúdo institucional que entrou no commit**: copie o arquivo para fora do repo antes de remover,
  depois `git rm -r --cached <pasta> && rm -rf <pasta> && git commit --amend`. `--amend` só enquanto
  o commit **não** foi empurrado; se já subiu, novo commit de remoção (o histórico guarda o anterior).

## Relatório final

Quatro linhas: o que mudou (contagem de arquivos e frentes), a prova (gates do passo 5), o limite
(normalmente "não consegui testar o caminho autenticado") e o estado do push.
