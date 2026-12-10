# Tela de login do SEI: o que é contrato e o que é entrega

## O contrato (SIP/SEI 4.x, igual em qualquer instalação)

- `<form id="frmLogin" name="frmLogin" action="login.php?sigla_orgao_sistema=...&sigla_sistema=SEI" method="post" onsubmit="return acaoLogin(2);">`
- `#txtUsuario` — login. **Sempre sem domínio.**
- `#pwdSenha` — campo visível, mascarado por `new MaskedPassword(...)`, e o
  `input[type=password][name=pwdSenha]` — o que o servidor recebe. São nós DOM
  independentes.
- `#selOrgao` — presente só quando a instância atende mais de um órgão. Sem valor (ou
  `'null'`) o SEI responde **"Usuário ou Senha Inválida."**, que é mensagem de formulário
  e não de credencial.
- `acaoLogin(2)` valida e envia; `form.submit()` cru ignora a validação.

## A entrega (muda por instalação — medir, não presumir)

| Item | Variação observada |
|---|---|
| id do botão | `#sbmAcessar` (Ebserh), `#Acessar` (UFRGS, FURG), templates do Gov.br usam `#Acessar` |
| `selOrgao` | lista de hospitais, lista de unidades, ou ausente (instância de órgão único) |
| captcha | ausente no primeiro acesso; aparece em `#txtInfraCaptcha` depois de uma falha |
| SSO | algumas instâncias não têm campo de senha: botão/link gov.br ou ICP-Brasil |
| tema | classes diferentes (`infraCorBarraSuperior`, `br-button`), mesmo DOM funcional |

Como medir a tela sem autenticar:

```bash
SEI_URL=https://sei.exemplo.gov.br python scripts/sei_login.py tela
```

Devolve `temForm`, `usuario`, `senhaOculta`, `senhaVisivel`, `mascara`, `orgaos[]`,
`botoes[]`, `captcha`, `sso`. Registre a linha nova na tabela de cobertura do `SKILL.md`.

## Receita de login (a que funciona sem depender do id do botão)

1. Abrir `SEI_URL` (a raiz redireciona para o login).
2. Escolher o órgão por **substring do texto** de uma `<option>` de `#selOrgao`, quando
   houver lista; sem `SEI_ORGAO` e com lista, pare e mostre as opções.
3. Escrever o valor nos **dois** campos de senha (visível e oculto): qual é qual depende
   da instalação/navegador, e o servidor usa o do `name=pwdSenha`. Use o setter do
   protótipo + eventos `input`/`change` — atribuir `.value` cru não persiste em todos os
   casos.
4. Conferir comprimentos antes de submeter: `len` zero nos dois campos = senha que não
   chegou (cofre travado), e o sintoma seguinte é idêntico a credencial errada.
5. Submeter por `frmLogin.requestSubmit()` (roda a validação da página e não depende de
   id de botão). Se a instância não tiver `requestSubmit`, `frm.submit()`.
6. Critério de sucesso: existe `#lnkInfraUnidade` com texto. Voltar para `login.php` sem
   mensagem legível = suspeitar de mecanismo; com "Usuário ou Senha Inválida" = conferir
   **login sem domínio e órgão selecionado** antes de acusar a senha.

## Armadilhas

- **`#lnkInfraUnidade` costuma existir em duplicata** (barra fixa + barra responsiva): o
  primeiro está invisível e `page.click` do Playwright estoura em timeout esperando
  visibilidade. Pegue o `onclick` do elemento visível e navegue pela URL que ele já
  traz assinada.
- **`Input.insertText`/digitação acrescenta** ao conteúdo: limpe o campo antes ou use o
  setter do protótipo. `usuario` digitado duas vezes vira `usuariousuario` e o login falha
  sem mensagem.
- **HTML vem em ISO-8859-1**: procurar "inválido" em UTF-8 não acha. Decodifique
  `latin-1` antes de concluir que não houve mensagem.
- **Captcha em headless**: `validarCampos()` dispara `alert()` invisível e o clique em
  ACESSAR não envia nada. Não insista — resolva no navegador e siga pelos scripts de CDP
  na sessão já autenticada.
- **Três tentativas é o limite prático.** Falha repetida com os campos conferidos pede
  regravação da credencial no cofre, não variação do preenchimento.
- **Login e-mailado**: `usuario@dominio` é recusado mesmo com a senha certa (resposta de
  ~33 kB com a frase de senha). Login curto devolve a página autenticada (centenas de kB
  com `lnkInfraUnidade`).
