---
name: biblioteca-skills-publica
description: "Publicar skills anonimizadas e agnósticas de agente."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [skills, publicacao, lgpd, anonimizacao, multi-agente, github]
---

# Biblioteca pública de skills

## When to Use

- O usuário quer publicar/partilhar skills com colegas (repo público, GitLab interno, Drive do setor).
- Pedido de "skill para qualquer unidade/HU/órgão", "que sirva no Claude/GPT/Antigravity também".
- Antes de tornar público qualquer `SKILL.md` que nasceu da operação real dele (contém login, nome de
  colega, id de cofre, caminho `C:\Users\<pessoa>`, CNPJ).

## Postura

A pergunta que chega é "crio um repo que usa o genérico e faz as alterações?". Responder **sim sem
ressalva é entregar um fork** — e fork diverge em silêncio: o genérico corrige um seletor, a cópia
institucional fica com o bug, e ninguém sabe qual está certa. Diga isso na cara e proponha camada
(abaixo). Discordar da **forma** para proteger o objetivo é o trabalho; concordar por educação custa
meses depois.

## Arquitetura: três camadas, não fork

| Camada | Onde vive | Contém | Pode ter dado institucional? |
|---|---|---|---|
| **core** | repo genérico | procedimento, seletores, armadilhas, scripts | não |
| **perfil** | `perfis/<instalacao>.yaml` | código do órgão, ids de unidade, prefixo de processo, domínio de e-mail, tipos locais | só o público |
| **delta** | `skills/<nome>/SKILL.md` com `extends: <skill-do-core>` | só o que difere do core | não |

**Teste binário do delta:** "isso serve a qualquer instituição?" → sobe para o core (PR) e sai daqui.
Skill institucional que repete o core em vez de referenciá-lo é o começo do fork.

O que **precisa** ser perfil, porque muda por instalação: código do órgão no `selOrgao`, ids de
unidade, **prefixo do número de processo**, árvore de tipos, domínio de e-mail, quem assina o quê.
Enquanto isso estiver escrito dentro da skill, ela só funciona na mesa de quem a escreveu.

Perfil é o que torna "multi-HU" verdadeiro: template comentado, campos obrigatórios, script que
**para com erro claro** quando falta campo. Nunca default silencioso — unidade errada produz leitura
falsa, não erro.

## Camada privada: Drive com git local, não segundo repo

Skill de máquina e skill institucional internalizada não entram no repo público — e um segundo repo
privado no GitHub resolve menos do que parece: o que ele acrescenta de fato é histórico e diff, e
um `git init` **sem remote** dentro da pasta do Drive entrega o mesmo sem hospedar configuração
institucional em servidor externo nem esbarrar em norma de uso da máquina do trabalho. Drive já é
canal sancionado no fluxo dele; GitHub externo não é.

Layout, scripts e comandos: `references/camada-privada-drive.md`.

O que o desenho carrega (cada item custou um teste):

- **Master no Drive, árvore viva na máquina.** A árvore que o agente carrega fica em
  `%LOCALAPPDATA%/hermes/skills`; o master fica no Drive para sobreviver a troca de máquina. Editar
dos dois lados gera cópia de conflito do File Stream, e skill com conflito silencioso é pior que
  skill velha.
- **Um zip por data em `snapshots/`, nunca a árvore viva sincronizando.** Dezenas de arquivos
  pequenos no FS do Drive é o cenário de loop de CPU; um arquivo por snapshot elimina o problema.
- **O master espelha o layout local** (`productivity/<skill>/`, `.archive/<skill>/`). Comparar por
  caminho relativo só fecha 1:1 se a estrutura for a mesma; espelhado, o sync sai com
  `novos: 0 | alterados: 0 | iguais: N` e o diff volta a significar alguma coisa. Sem espelhar, todo
  arquivo aparece como "novo" em toda execução e o operador desliga o script.
- **Prévia por padrão; `--apply` explícito** para escrever, e remoção só com `--delete`. Ele prefere
  disparar com prévia a confiar em automação silenciosa.
- **Selecionar antes de copiar:** o master recebe o que é dele e **não** existe no repo público
  (skill que já é pública vive lá; duplicar é o começo do fork).

## Agnóstico de agente (contrato)

1. O contrato é **`SKILL.md` (frontmatter YAML + markdown) + scripts CLI que imprimem JSON**, saída 0/2/3.
2. Nenhum `SKILL.md` cita nome de ferramenta de agente (`browser_exec`, `Bash`, `read_file`). Fale de
   **capacidade**: "navegador com avaliação de JS e cookie persistente", "execução de shell".
3. Se o agente não tem a capacidade, o script do repo faz por conta própria (Playwright/CDP) — ou a
   skill diz o que pedir ao usuário. Nunca finge que executou.
4. Segredo vem do gerenciador **do usuário**; a skill descreve *o que pedir*, não a senha, e não fixa
   nome de item nem UUID.
5. `adapters/AGENTES.md`: uma tabela curta (onde instalar, como é lido) + tabela de capacidades. É o
   único arquivo específico de agente, e é documentação, não código.
6. `description` ≤ 60 caracteres; passo numerado com sinal de verificação ao lado; estado persistente
   em arquivo de workspace, não na memória do agente.

## Anonimização é portão, não disciplina

Pedir cuidado não funciona. Rode `scripts/check_pii.py` (deste skill) sobre o diretório **antes** de
qualquer push, e no CI:

```bash
python scripts/check_pii.py .            # exit 0 = limpo; 1 = achados, com arquivo:linha e a regra
python scripts/check_pii.py . --json     # para o CI
```

Ele cobre: e-mail nominal, CPF, CNPJ, login com unidade, caminho `C:\Users\<pessoa>`, UUID, matrícula,
telefone, senha/token literal e nome de pessoa (lista de primeiros nomes + sobrenome capitalizado).
Opt-out explícito por linha com o marcador `pii-allow` — sem isso o portão vira inimigo e alguém o
desliga.

Medido numa skill real de operação (SEI de hospital): **43 achados** — 18 e-mails (10 nominais de
colegas), 1 CNPJ, 1 caminho de usuário, 2 UUIDs de item de cofre e 11 nomes de pessoas, incluindo
marcadores que carregavam nome de gente. Nenhum desses parece "dado sensível" para quem escreveu a
skill; todos são dado pessoal de terceiro.

Substituições padrão (mantêm a skill útil, removem a pessoa): `{{LOGIN_SEI}}`, `{{GESTOR_UNIDADE}}`,
`{{FISCAL_CONTRATO}}`, `{{EMAIL_SETOR}}`, `{{CNPJ_UNIDADE}}`, `%USERPROFILE%`.
E-mail **de grupo/setor** (`sif.<unidade>@…`) não é PII, mas entrega mapa interno de graça: trocar por
placeholder também.

## Passo a passo

1. **Inventariar** o que existe no diretório de skills: nome, `description`, linhas, e contagem de
   marcadores institucionais (`ebserh|HUSE|SEI|HU-`). Isso separa o que é genérico do que é local.
2. **Rodar o portão** e agrupar os achados por regra. Não corrigir à mão um por um: gerar a versão
   anonimizada por script e revisar o diff.
3. **Escrever o perfil** (`perfis/_modelo.yaml` comentado + um exemplo fictício). Campos obrigatórios
   com validação; sem defaults silenciosos.
4. **Reduzir a skill a delta** (`extends:`), movendo tudo o que é genérico para PR no repo core.
5. **Passar o portão** no repo montado (tem de sair 0) e de novo na skill antiga para medir o quanto
   ficou de fora.
6. **Nome e endosso**: repo em conta pessoal com aviso "iniciativa pessoal, sem vínculo ou endosso
   institucional"; **sem** brasão, logo ou identidade visual da instituição no repo público. Nome
   neutro (`ebserh-skills`, `hu-skills`) para poder ser transferido se um dia virar oficial. Confira
   também o **autor do commit** (`git log --format='%ae' | sort -u`): e-mail institucional no
   histórico de repo público contradiz o aviso de não-endosso e não sai mais de lá sem reescrever
   história. Se já houver commit com ele, decida com o usuário antes do primeiro push (noreply, ou
   repo que nasce em conta pessoal).
7. **Publicar uma skill funcionando e limpa** antes de trazer o pacote todo. Cinco skills meio
   anonimizadas é pior que uma bem feita — e as de ponto/licitações têm mais dado sensível que a de
   sistema.
8. Nada é criado no GitHub nem publicado sem ordem explícita dele: entregar o esqueleto e o diff no
   chat primeiro.
9. **Confirme o push pelo remoto, nunca pelo comando.** Compare `git rev-parse HEAD` com
   `git ls-remote origin <branch>`; `git status -sb` mostrando `[ahead N]` significa que **não**
   subiu, mesmo com o push aparentando sucesso. Sem credencial guardada o `git push` fica pendurado
   esperando usuário em vez de falhar — rode com `GIT_TERMINAL_PROMPT=0` e timeout para receber o
   erro na mão, e diga ao usuário que o commit existe local e o push não foi feito.

## Pitfalls

- **Submódulo git do repo core vs link.** Submódulo é reprodutível e hostil para leigo; link +
  convenção `extends:` não quebra clone. Padrão: link, e copiar o core só no release.
- **Allowlist de termos do portão precisa incluir nomes de sistema** (Ebserh, SEI, Arkmeds, Mentorh),
  senão o primeiro run acusa falso positivo e alguém conclui que o portão "não presta".
- **Portão que acusa a si mesmo**: as regex de token aparecem no próprio script e o exemplo de caminho
  proibido aparece no README. Marcar essas linhas com `pii-allow` — e nunca relaxar a regra para
  "resolver" isso.
- **Falso positivo é melhor que vazamento**: marcador institucional com nome de pessoa ("Rosa Claro") <!-- pii-allow -->
  cai como `nome_pessoa`. Aceite; reescreva o marcador.
- **Não publicar print de tela** de sistema institucional, mesmo com dado borrado: data, número de
  processo e layout identificam.
- Repo público ≠ repo institucional: se ele pedir caminho oficial depois, o repo já nasce limpo para
  transferência — por isso o nome neutro e o aviso de não-endosso desde o primeiro commit.
- **Existe uma quarta classe, e ela não é perfil nem core: skill de máquina.** Atalho que só funciona
  naquela instalação (ponte de credencial, fila de impressão local, id de pasta do Drive pessoal,
  caminho de binário) não serve para o repo público e não é "perfil de instituição". Vai para um
  **repo privado** próprio, e a regra dele é dura: guarda o **procedimento**, nunca o dado de
  terceiro. Na prática dele esse repo privado é a pasta do Drive com git local (seção "Camada
  privada"), não um repo no GitHub. O que pega o usuário não é o ToS do GitHub (repo privado é uso normal) — é LGPD: procedimento
  com nome de colega, matrícula ou relação de filiados em servidor de terceiro é tratamento de dado
  pessoal fora do controlador, sem base legal nem contrato.
- **Técnica que depende de credencial de terceiro: público usa o caminho suportado.** Quando a skill
  só funciona remontando token (refresh do cofre do SO + client id/secret do fornecedor), a versão
  pública descreve o fluxo OAuth oficial do próprio fornecedor (`<cli> auth login`) e o atalho fica
  na versão privada. Calibre o motivo sem inflar: `client_secret` de app instalado **não** é
  confidencial (RFC 8252 §8.5) e o pior cenário realista é o grant ser revogado, não processo — o que
  justifica podar é fragilidade (hash/caminho muda) e a varredura de segredo do GitHub marcando o
  repo, não ilegalidade. Dizer "é ilegal" é tão ruim quanto não podar: o usuário deixa de confiar no
  parecer.
- **Repo privado grátis não tem secret scanning ligado por padrão.** Quem cria repo privado nasce com
  `.gitignore` para token/estado e o `check_pii.py` como pre-commit — porque commit de segredo
  continua recuperável no histórico depois de apagado.

## Limite honesto

O portão pega o óbvio por regex; nome não listado, apelido interno e referência indireta ("o processo
que caiu no dia X") passam. Ele reduz a chance, não certifica. A revisão final é humana, e a skill
deve dizer isso em vez de prometer anonimização garantida.

Nada é publicado, assinado ou gravado sem confirmação explícita do usuário.
