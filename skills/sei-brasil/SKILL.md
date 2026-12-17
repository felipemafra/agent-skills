---
name: sei-brasil
description: "Operação do SEI 4.x (Sistema Eletrônico de Informações): login, leitura de caixa, busca, edição de documentos e envio de processos."
version: 2.1.0
license: GPL-3.0
platforms: [windows, linux, macos]
tags: [sei, processos, govbr, edicao, automacao, playwright, cdp]
related_skills: [anonimizacao-lgpd, bitwarden-vault]
---

# SEI 4.x (Sistema Eletrônico de Informações)

Skill agnóstica de agente para operar o SEI 4.x via navegador (Playwright ou Chrome
DevTools Protocol / CDP).

**O que é padrão e o que não é.** O SEI é o mesmo produto em todas as instalações, então
navegação, `infra_hash`, iframes (`ifrArvore`/`ifrVisualizacao`), tabelas `infraTable`,
`trocarVisualizacao`/`verMeusProcessos`/`verHistorico` e o formulário de login do SIP
(`#frmLogin`, `#txtUsuario`, `#pwdSenha`, `#selOrgao`, `MaskedPassword`, `acaoLogin(2)`)
são iguais em qualquer órgão. O que muda é a **entrega**: id do botão de acesso, se o
`selOrgao` traz lista de órgãos, captcha depois da primeira falha, e instâncias que
substituem o login por SSO (gov.br/ICP-Brasil).

**Cobertura verificada:**

| Instância | Botão de acesso | `selOrgao` | Estado |
|---|---|---|---|
| Ebserh (`sei.ebserh.gov.br`) | `#sbmAcessar` | lista de hospitais | fluxo completo testado até a caixa |
| UFRGS (`sei.ufrgs.br`) | `#Acessar` | lista de unidades | só a tela foi lida |
| FURG (`sei.furg.br`) | `#Acessar` | lista de unidades | só a tela foi lida |

Outras instalações: rode `sei_login.py tela`, registre a diferença em
`references/login-adapters.md` e não presuma que o login passou — recusa com a mesma
frase ("Usuário ou Senha Inválida") é o sintoma de órgão não selecionado, não de senha
errada.

## Configuração

- `SEI_URL` — **obrigatório**, ex.: `https://sei.exemplo.gov.br` (a raiz já redireciona
  para o login da instalação).
- `SEI_ORGAO` — substring do órgão no `#selOrgao` (ex.: `HUSE-Unirio`). Necessário
  quando a instância lista mais de um órgão; ignorado quando não há lista.
- `SEI_USUARIO` / `SEI_SENHA` — alternativa ao cofre. O login vai **sem domínio**: o SEI
  recusa `usuario@dominio` e responde "Usuário ou Senha Inválida", que parece senha
  errada.
- `SEI_ITEM_HINT` — termo para localizar o item no cofre (padrão `sei`).
- `SEI_CDP_PORT` — porta do navegador em modo debug (padrão `9333`) para os scripts CDP.
- `BW_URL` — daemon do Bitwarden (padrão `http://localhost:8087`). `HERMES_BW_URL`
  continua aceito por compatibilidade.

## Scripts (`scripts/`)

| Script | Função |
|---|---|
| `sei_login.py` | Adaptador de login + leitura da caixa (`caixa`, `tela`, `--json`, `--headed`). |
| `verificar.py` | Diz o que falta no ambiente (python, playwright, navegador, variáveis, cofre, rede) e sai com código 1 enquanto faltar algo. **Rode antes de tudo.** |
| `sei_caixa.py` | Caixa de uma unidade na visão detalhada, paginada, com filtro por login e conferência contra o caption (`--jsonl` alimenta o CSV). |
| `sei_atribuidos.py` | Percorre as unidades do usuário e lista o que está **atribuído a ele** (filtro nativo `Ver processos atribuídos a mim`). Só leitura. |
| `sei_cdp.py` | **Transporte CDP completo** (sem Playwright): `estado`, `login`, `caixa`, `abrir`, `doc`, `pesquisa`, `js <expr>`, `abas`, `abrir-aba`, `fechar-aba`, `orgaos`, `configurar`. Fala direto com o navegador já aberto em `--remote-debugging-port`, em stdlib pura. |
| `caixa_para_csv.py` | Exporta as páginas da caixa (JSONL) para CSV. |
| `emails_para_pdf.py` | Converte e-mails/threads em PDF formatado para juntada. |
| `pdf_streams.py` | Inspeciona/extrai streams de PDFs gerados pelo SEI. |
| `pdf_logo_extrair.py` | Extrai a faixa de logotipos do topo de um PDF exportado do SEI (compõe sobre branco quando há `/SMask`) para reusar no documento montado fora do SEI. |

## Dependências

```bash
pip install -r requirements.txt        # playwright
python -m playwright install chromium  # navegador que o Playwright controla
```

- Comece por `python scripts/verificar.py`: ele lista cada item e o comando que resolve.
- **Playwright** é a única dependência obrigatória; `sei_login.py`, `sei_caixa.py` e
  `sei_atribuidos.py` param com mensagem clara se faltar.
- **Bitwarden** (opcional): `bw serve` em `http://localhost:8087` com o item do SEI
  guardado (ver skill `bitwarden-vault`). Sem cofre, use `SEI_USUARIO`/`SEI_SENHA`.
- **`anonimizacao-lgpd`** (recomendada, não incluída): obrigatória antes de ler processo
  com dado pessoal. Vive no catálogo genérico
  (`https://github.com/felipemafra/agent-skills` → `skills/anonimizacao-lgpd`).
- **`bitwarden-vault`** (recomendada, não incluída): mesmo catálogo.
- **`sei_cdp.py`** é o transporte alternativo, sem Playwright: exige só um navegador já aberto
  com `--remote-debugging-port` (aceita `SEI_CDP_PORT` ou `SEI_CDP_PORTA`; se não responder,
  descobre a porta em `%LOCALAPPDATA%\chromium\*\DevToolsActivePort`). Use quando a máquina não
  tem Playwright, quando a sessão é longa com muitas leituras pequenas, ou quando precisa de
  controle de frame/mundo isolado. Para varredura completa, o caminho Playwright mede menos tempo.
  Primeira vez: `python scripts/sei_cdp.py orgaos` (lista `#selOrgao` por HTTP, sem navegador) e
  `python scripts/sei_cdp.py configurar` (pergunta URL e órgão uma vez e grava em
  `%APPDATA%\sei-cdp\config.json`; sem terminal, sai com código 2 e diz o que definir).
  Precedência: ambiente > `.env` > config > padrão.

## Regras de segurança e operação

1. **Nunca envie PII bruta nem documento restrito ao LLM** — use `anonimizacao-lgpd`
   antes de ler processo restrito/sigiloso.
2. **Nunca peça senha no chat** — use `bitwarden-vault` (`bw serve`) ou variáveis de
   ambiente, e mantenha o valor só em variável: nada de JSON temporário com senha.
3. **Confirmação antes de ação irreversível:** assinar, enviar processo para outra
   unidade, concluir processo ou alterar nível de acesso só depois do "pode" explícito.
   A skill autentica, lê, preenche e — quando pedido — tramita; **para antes do clique de
   assinar**.
4. **Nunca montar URL de ação à mão.** `controlador.php?acao=...` sem o `infra_hash` da
   sessão devolve "Link sem assinatura" e derruba a sessão. Parta sempre de um link da
   página atual (menu, pesquisa rápida, `onclick`).
5. **Login é adaptativo, não mágico:** se `sei_login.py` devolver `motivo` de SSO ou de
   captcha, pare e resolva no navegador — esta skill não automatiza SSO nem captcha.
6. **Gravar documento não é o clique que devolve `ok`.** A prova é a **versão nova relida**:
   `OK n+1` / `hdnVersao` ou a linha `Lista de Versões (N registros)` com usuário e data/hora.
   Salvar cria versão nova; **não invente efeito colateral** ("derruba assinatura", "notifica a
   unidade") que você não leu na página.
7. **Documento juntado como PDF é anexo e não se edita:** para acrescentar conteúdo ao processo,
   cria-se documento SEI próprio. Trocar o arquivo de um documento externo preserva `id_documento`
   e número SEI (muda só o `id_anexo`); documento já assinado exige excluir e reincluir, e aí o
   número muda — confirme com o usuário antes.
8. **Uma edição por vez, com o texto novo reportado em uma linha.** Trecho que o usuário citou
   costuma ser compressão, não texto literal: localize o parágrafo real e reescreva apenas o que
   foi pedido, mantendo sujeito e objeto originais.

## Referências (carregar sob demanda)

- Telas de login, campos mascarados e variações por instalação: `references/login-adapters.md`
- Navegação, `infra_hash`, iframes, atribuídos a mim e extração: `references/navegacao-e-extracao.md`
- Edição no editor (CKEditor): abrir a URL do editor, escolher a instância do corpo, `updateElement()`
  + `submit()` para salvar, provar a versão nova, markup inline/entidades HTML, recriar o frame de
  visualização, anexo PDF, troca de arquivo preservando o número e modelo interno:
  `references/edicao-documento-ckeditor.md`
- Link entre documentos (`ancora_sei`/`linkseiDialog`), fallback `infraTooltipMostrar` e estilo de
  tabela que sobrevive ao salvar: `references/links-e-formatacao.md`
- Modelo de despacho de resposta: `templates/despacho-resposta.md`
- Documento em PDF com o visual de export do SEI (faixa de logotipos, bloco de endereço da unidade,
  rodapé `SEI <proc> / pg. N`, tipografia leve e conferência): `references/documento-pdf-padrao-sei.md`

## Skill complementar por instituição

O que é da instalação — URL, valor do órgão no selector, ids e nomes das unidades,
marcadores internos, item do cofre, fluxo de atribuição — mora em skill própria
(ex.: `sei-hub-brasil`), que referencia esta. Não traga esses dados para cá: é o caminho
mais curto para vazar dado de um órgão em repositório público.
