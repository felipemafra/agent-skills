---
name: windows-navegador-padrao
description: "Definir navegador padrão no Windows 11 pela UI, com prova."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [windows, default-apps, navegador, firefox, userchoice, gpo]
---

# Trocar o navegador padrão no Windows 11

## When to Use

"Coloca o Firefox como navegador padrão", "meu link está abrindo no Edge".

## Regra: no Windows 11 não se escreve `UserChoice` à mão

O hash do `UserChoice` é validado e, se estiver errado, o Windows reverte para o Edge. O caminho
confiável é a UI de Configurações dirigida por `computer_use` — ela grava hash válido de uma vez.

## Passo 1 — Ler o estado real (script, não `-Command`)

Escrever `.ps1` e rodar com `-File`. Em `-Command` pelo bash, `\$p` e `\\` viram caminho inválido e
o `Test-Path` devolve falso — foi assim que um diagnóstico inicial reportou "sem UserChoice" para
tudo quando havia chaves.

```powershell
foreach ($p in @('http','https')) {
  $k = "HKCU:\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\$p\UserChoice"
  if (Test-Path $k) { "$p -> " + (Get-ItemProperty $k).ProgId }
}
```

ProgIds do Firefox: `FirefoxURL-<hash>` (http/https), `FirefoxHTML-<hash>` (.htm/.html).

## Passo 2 — UI

1. `Start-Process 'ms-settings:defaultapps'` (o `?registeredAppUser=Firefox` **não** abre na página
do app de forma confiável; cair na lista geral é o caso normal).
2. `computer_use` capture do app `Configurações` (hospedado por `ApplicationFrameHost.exe`).
3. Digitar no campo "Pesquisar aplicativos" com **`set_value`** (ValuePattern). `type` em modo
   background não chega nesse Edit de app UWP — a tela volta inalterada.
4. Abrir a linha do Firefox e clicar em **"Definir padrão"** ("Set default"). Ele resolve http,
   https, .htm e .html; o botão vira um ✓ e o texto diz "O navegador padrão foi definido".

## Passo 3 — Provar

Reler os `UserChoice` (script do passo 1) **e** conferir a lista de tipos na própria página do
Firefox: as linhas .htm/.html/HTTP/HTTPS devem mostrar Firefox. A captura anterior ao clique fica
velha — reconferir a captura nova antes de repetir o clique.

A API `IApplicationAssociationRegistration.QueryCurrentDefault` só serve com o enum certo:
`level=0` (AL_EFFECTIVE) e `type=1` para URL protocol (`0` para extensão); passar `type=0` em `http`
lança "O valor não recai no intervalo esperado". Ela pode devolver `htmlfile` para `.html` mesmo com
UserChoice correto — nesse caso vale o registro, não a API.

## Pitfalls

- **GPO pode já mandar um XML de associações**: em `HKLM\SOFTWARE\Policies\Microsoft\Windows\System`,
  `DefaultAssociationsConfiguration` apontando para um share de TI. Se o share está inacessível a
  política não aplica (e é por isso que o padrão real era o Edge); se voltar ao ar, ela reimpõe o que
  manda o XML — avisar o usuário em vez de brigar com a política.
- `.svg`, `.xht`, `.xhtml` e `.shtml` continuam no Edge depois do botão; citar como resíduo e só
alterar se ele pedir.
- Não mexer em `.pdf` sem perguntar: pode estar de propósito em leitor dedicado (SumatraPDF, no meu caso).
