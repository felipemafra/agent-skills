---
name: gestao-assinaturas-streaming
description: "Cancelar, reassinar e comparar planos de streaming."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [assinaturas, streaming, netflix, prime-video, paramount, cancelamento]
---

# Assinaturas de streaming: cancelar, reassinar, escolher plano

## When to Use

Usuário diz "não vou continuar com o X", "pode cancelar o Y", "pode reassinar o Z" ou "verifique se
vale a pena o plano anual". Também vale quando ele abre uma conta de cobrança (falha de pagamento,
"nova forma de pagamento necessária").

## Regras sempre válidas

- **Não há "retentar" quando a cobrança falha.** O provedor cancela a assinatura e o painel só oferece
  assinar de novo — é compra nova, não reativação. Antes de reassinar com o mesmo cartão que falhou,
  pergunte se o problema foi limite/vencimento ou bloqueio intencional dele: reassinar o que ele
  acabou de barrar é o erro mais caro desta tarefa.
- **Cartão, CVC e código nunca são digitados pelo agente.** Login pode vir do cofre (`bw` + `fill_input`
  no mesmo script, ver skill `bitwarden-vault`); pagamento, não. Se a tela pedir reconfirmação do
  cartão, pare e entregue o último clique ao usuário.
- **Preço nunca vem da memória.** Leia a página oficial de preços do provedor no momento (ou a tela de
  checkout) e cite a fonte. Tabela de preço de streaming muda a cada poucos meses.
- **Prove o resultado pelo estado da página, não pelo clique.** "Assinatura ativa" é o catálogo
  mostrando *"Incluído com sua assinatura"*; "cancelada" é a página de conta dizendo que terminou.
  Print/elemento lido > memória do que foi clicado.
- **Escolher entre periódico e anual é conta, não opinião:** `anual ÷ 12` contra o mensal efetivo,
  considerando promoções dos primeiros meses. Inclua o ponto de equilíbrio em meses
  (`promo1 + mensal×(n−promo_meses) = anual`) — é o número que decide, porque plano anual só compensa
  se ele mantiver além dele.
- **Canal de terceiro × assinatura direta:** o canal (Prime Video Channels, Apple TV) cobra na conta
  do marketplace e não oferece todo plano; a assinatura direta costuma ter plano anual. Não conclua
  "não existe plano anual" olhando só a página de vitrine do canal — o checkout pode oferecer.
  Só o parcelamento/desconto do canal às vezes compensa nos primeiros meses.

## Cancelar (Netflix — fluxo validado)

1. Login normal em `netflix.com/login` (e-mail + senha do cofre) e **só depois** navegar para
   `netflix.com/cancelplan`. O formulário especial de cancelamento deslogado é instável: perde o
   estado preenchido, redireciona para o login comum e o botão vira "Entrar" no meio do caminho.
2. Já autenticado, `cancelplan` vira "Gerencie sua assinatura": abrir a seção **Cancelar** e clicar em
   **Quero cancelar** (o botão só aparece depois de expandir a seção).
3. Escolher a modalidade: padrão é **término deste período de cobrança**; "Imediatamente" exige
   comprovante. Informar qual foi escolhida — na prática a página confirma com *"Sua assinatura
   Netflix terminou"*, ou seja, efeito imediato mesmo pela opção do fim do ciclo; diga isso ao usuário
   em vez de prometer acesso até o fim do período.
4. Reverter é "Reiniciar assinatura" na mesma página de conta — ofereça, não faça por conta própria.

## Assinar/ reassinar canal no Prime Video (fluxo validado)

1. Página do canal → o CTA "Hero Carousel" aponta para `/-/pt/offers?benefitId=<canal>`.
2. Nessa página, "Comece a assistir" → login Amazon (`input[name=email]` → Continuar →
   `input[name=password]` → `#signInSubmit`). A conta do Prime Video é a mesma Amazon do item do cofre.
3. A tela final mostra **plano, preço e cartão já salvos** — leia em voz alta (ex.: "Visa 0218",
   "R$ x/mês por 2 meses, R$ y depois") e só então clicar em *Iniciar assinatura*.
4. Verificar volta ao storefront com o canal ativo e títulos marcados como inclusos.

## Consultar e finalizar contas financeiras (corretora, banco)

- Encerrar conta de investimento não é assinatura: exige **posição zerada E saldo zerado**, e a venda
  dos ativos é decisão do usuário (gera apuração e DARF). Peça a confirmação de que ele zerou antes de
  abrir o pedido — não venda posição por conta própria.
- **Posição zerada não significa conta zerada.** Confira o saldo em caixa no painel: sobra de
  dividendos/proventos (centavos de dólar bastam) trava o encerramento e o usuário não sabe que ela
  existe. Trate como achado a reportar, com os dois números lado a lado (patrimônio × disponível).
- **2FA de corretora costuma ser token do próprio app**, não e-mail: o portal pede um código de 6
  dígitos gerado no aplicativo (com a opção "escolher outro método" aparecendo só depois de um
  contador). Isso é portão que só o dono abre — abra a tela, avise que ele precisa do celular e pare.
- **Não tente o navegador de automação em portal de corretora:** Cloudflare devolve o desafio de bot e
  não passa. Abra no navegador real do usuário (`firefox.exe -new-tab <url>`, autofill do cofre pela
  extensão) — a sessão é dele e o desafio é resolvido normalmente.
- **App de corretora não expõe elementos para automação de desktop.** Se o `computer_use` só enxerga a
  moldura do navegador, cada clique é chute de coordenada numa sessão logada: peça ao usuário para
  abrir a tela de encerramento ("Perfil → Encerrar conta") e assuma a partir daí. Antes de qualquer
  clique em termo de responsabilidade, mostre o texto inteiro.
- **Procedimento oficial sem conseguir abrir o FAQ:** o índice de busca traz o trecho citável da
  própria página do fornecedor — use isso, mas **diga que é snippet**, não leitura direta, e junte os
  canais de atendimento (WhatsApp/telefone) como alternativa ao autoatendimento.
- O encerramento costuma levar **até 30 dias para refletir no Registrato** e cancelar contas vinculadas;
  avise antes que ele pergunte por que a conta ainda aparece ativa.
