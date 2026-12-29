# Camada privada de skills: Drive + git local

Onde guardar skill que nunca vai para o repo público (a de máquina e a institucional
internalizada), e como sincronizar entre duas máquinas sem fork, sem repositório externo e sem
estourar o File Stream do Drive.

## Decisão: três destinos, um dono por skill

| Destino | O que vai | Por quê |
|---|---|---|
| repo git público | procedimento genérico, anonimizado | compartilhável |
| **pasta no Drive, com `git init` sem remote** | institucional internalizada + skill de máquina | privado com histórico; nada hospedado em servidor externo |
| `%LOCALAPPDATA%/hermes/skills` | árvore viva que o agente carrega | FS local, carregamento rápido |

Repo privado no GitHub só se o usuário pedir colaboração — para uma pessoa, o ganho sobre o git
local no Drive é nulo e adiciona exposição de configuração institucional.

## Estrutura do master

```
<drive>/hermes-skills/
  README.md              regra da casa: o que vai onde
  .gitignore             __pycache__, snapshots/, *.env, *_token.json, credentials*.json
  skills/<categoria>/<nome>/...   espelha o layout local, caminho relativo idêntico
  scripts/sync.py        master <-> máquina
  scripts/snapshot.py    zip datado + manifesto sha256 + relatório de PII
  snapshots/             hermes-skills_AAAAMMDD-HHMMSS.zip (+ .manifest.txt)
```

`skills/` **precisa** espelhar as categorias da árvore local (`productivity/`, `.archive/`,
`autonomous-ai-agents/`). O sync compara caminho relativo; sem espelhar, todo arquivo aparece como
novo em toda execução.

## Scripts

`sync.py` — pull (padrão) master→máquina, `--push` máquina→master; `--apply` para escrever,
`--delete` para remover no destino o que sumiu da origem; sem `--apply` imprime
`novos | alterados | iguais` e a lista. Compara por sha256 de cada arquivo.

`snapshot.py` — um zip por data, manifesto `sha256 tamanho caminho`, roda o `check_pii.py` em modo
informativo (diretório privado: relatar, não bloquear) e mantém os N mais recentes (`--keep`,
padrão 8). Nunca versiona `snapshots/` no git: zip não faz diff e engorda o histórico.

## Procedimento de montagem

1. Criar a pasta do master e os scripts; `git init`; commit inicial.
2. Selecionar o conteúdo: skills locais **menos** as que já estão no repo público (duplicar é fork).
   Copiar preservando `categoria/nome`.
3. `git commit`. Conferir `git status --short` limpo.
4. `python scripts/snapshot.py` — verificação: um `.zip` + `.manifest.txt` em `snapshots/`.
5. `python scripts/sync.py` — verificação: `novos: 0 | alterados: 0 | iguais: N` numa árvore já
   idêntica. Qualquer outra coisa significa layout dessincronizado, não conteúdo diferente.

## Pitfalls

- **Estrutura achatada quebra o sync.** Master com `skills/<nome>/` e local com
  `skills/<categoria>/<nome>/` faz o script anunciar N arquivos novos toda vez. Espelhe a categoria.
- **Árvore viva no FS do Drive entra em loop de CPU.** Dezenas de `.md` e `.py` sincronizando é o
  caso clássico; por isso snapshot em zip, não pasta.
- **Duas máquinas editando = cópia de conflito.** Convenção: uma escreve, a outra só puxa.
- **O portão de PII no master privado relata, não bloqueia** — mas relatório lido e ignorado não é
  portão: ao selecionar, revise a lista e trate dado de terceiro (e-mail nominal de colega, CPF,
  telefone) antes do primeiro ciclo de sync.
- **`du` na árvore de skills mente** se contada a partir do pai errado (inclui cache/instalações);
  meça somando os arquivos de cada diretório que tem `SKILL.md`.
