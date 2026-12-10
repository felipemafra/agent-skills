# Esqueleto de despacho de resposta (documento interno "Despacho")

Usar quando a unidade foi provocada a responder algo dentro de um processo. Numeração de itens,
frases curtas, tudo referenciado por documento e processo. Nunca assinar; entregar o texto ao
usuário e inserir no SEI só depois do "pode".

```
HOSPITAL UNIVERSITÁRIO DOS SERVIDORES DO ESTADO DA UNIVERSIDADE
FEDERAL DO ESTADO DO RIO DE JANEIRO

Processo nº <número>
Interessado: <unidade que originou a demanda>

À <unidade que pediu a informação>
C/c <unidade interessada>

ASSUNTO: <objeto em uma linha>

1. Em atenção ao Despacho SEI nº <id do documento que pediu a informação>[, e ao
Despacho SEI nº <id do pedido original>], informamos o que segue.

2. <O que existe de fato: escopo, processo de referência, fase, contratação. Uma ideia por
item, cada afirmação ancorada em documento ou processo.>

3. <Status real, sem promessa: "em fase de licitação", "sem contrato firmado", "sem ordem de
serviço". Se não há prazo, diga que não há.>

4. <O que a unidade NÃO tem / não cobre — delimitando responsabilidade sem transferir
culpa.>

5. Sugere-se:
   a) o relacionamento deste processo ao SEI nº <processo>;
   b) o relacionamento ao SEI nº <processo> (mesmo objeto/ambiente);
   c) <providência que depende de outra unidade, nomeando a unidade e o que ela precisa
      decidir>. 

À consideração superior.
```

Regras:

- **Antes de redigir, confirmar o objeto com o usuário.** O que o processo pede não se deduz de um
  despacho isolado: o mesmo "cabeamento de rede" pode ser obra definitiva, ligação provisória ou
  teste de pontos já instalados, e cada um muda o item 2 e o item 3 inteiros. Perguntar em uma linha
  ("o objeto aqui é X ou Y?") custa menos que reescrever a minuta e que assinar premissa errada.
- **Objeto provisório tem itens próprios:** vigência ("até a conclusão do processo <n>"), o que a
  unidade fará agora (teste por amostragem, com registro do resultado nos autos) e quem informa a
  ativação lógica (SETISD/UISTI — ponto de origem, switch, VLAN, endereçamento). Não tratar
  provisório como demanda de projeto novo.
- Um assunto por item numerado; sem adjetivo e sem "é importante ressaltar".
- Toda afirmação de escopo cita o documento que a prova (anexo, caderno, edital, despacho).
- A alínea "c" é a única parte opinativa: quando ela cria atrito com outra unidade, avisar o
  usuário e oferecer remover.
- Não encerrar o processo por conta própria: responder e informar a ação seguinte é decisão dele.
- **Relacionar, nunca anexar** (item 5a/5b). Anexar é permanente, tira a independência do processo e
  impede documentos novos nele; o manual confirma que só o administrador desfaz. Ver
  `references/processos-relacionados-e-anexos.md`.
- **O corpo termina em "Atenciosamente," — sem nome, sem cargo, sem linha de assinatura.** O SEI
  insere nome e cargo do cadastro do signatário no carimbo da assinatura eletrônica, então escrever
  isso no corpo duplica a qualificação — e inventar cargo, ou copiar o de outro membro da equipe, é
  erro no documento assinado. Nem `[cargo / função]` como marcador: o campo não existe no texto,
  existe no cadastro do usuário.
- **Quantitativo que vem de prancha se ancora na prancha.** No item que informa o número, citar
  título, revisão, emissão, escala e autor/CAU da prancha **e** o documento SEI em que ela foi
  juntada ("Planta SEI nº <id>"), para o número ser conferível contra o desenho. Se a prancha não
  nomeia ambientes, dizer que a distribuição por sala depende do quadro de pontos do projeto — não
  publicar tabela por sala montada por proximidade de rótulo.
- **Número ainda pendente de confirmação ocupa UM lugar no texto.** Se o quantitativo vai ser
  confirmado com o projetista, escrever o valor num único parágrafo e deixar aviso junto da minuta
  ("é o único campo a trocar"); repetir o total em três itens transforma uma correção em reescrita.
