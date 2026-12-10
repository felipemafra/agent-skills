# Desempenho medido: script do repo x script CDP

Mesma tarefa nos dois (`sei_atribuidos.py`, 3 unidades, saída idêntica: **9 designações,
8 processos distintos**), mesma máquina, mesmo SEI, 2026-12-10.

| Execução | Tempo | Resultado |
|---|---|---|
| Repo (Playwright), pausas originais | 84–85 s | 9/8 ok |
| Repo, `SEI_ESPERA_FACTOR=0.5` | 42–45 s | 9/8 ok |
| Repo, `SEI_ESPERA_FACTOR=0.3` (**padrão**) | 31–35 s | 9/8 ok |
| Repo, `SEI_ESPERA_FACTOR=0.2` | 27–28 s | 9/8 ok |
| Local CDP (`sei_fast.py`, navegador já logado) | 49 s | 9/8 ok |

## Por que a pausa fixa existia e por que dá para encurtar

89% do tempo do script era `time.sleep` (22 chamadas, 74 s de 84 s — medido com
`cProfile`). As pausas existem porque o SEI atualiza a tela por ajax depois do
`load`. Encurtar sem perder acerto: `SEI_ESPERA_FACTOR` escala todas as pausas de uma vez.

## O que NÃO funcionou (não repita)

- **Trocar pausa por espera por condição** (`wait_for_function` em `#lnkInfraUnidade`,
  `#tblProcessosDetalhado`, contagem de linhas): o `load` dispara antes do ajax e a
  tabela é lida vazia — uma execução voltou **0 designações** e duas caíram com
  *Execution context destroyed*. Pausa calibrável é mais confiável que condição de DOM aqui.
- **Perfil persistente do Chromium** (`launch_persistent_context`) para pular login: o SEI
  usa cookie de sessão, que morre ao fechar o navegador — 82 s e 85 s, igual ao navegador
  limpo. Login custa ~12 s e não tem como reaproveitar.
- **Trocar `networkidle` por `load`** sozinho: sem efeito mensurável (85 s → 84 s).

## Como medir de novo

```shell
cProfile: python -m cProfile -s tottime scripts/sei_atribuidos.py
tempo:    for f in 1 0.5 0.3 0.2; do SECONDS=0; SEI_ESPERA_FACTOR=$f python scripts/sei_atribuidos.py >/dev/null; echo "$f -> ${SECONDS}s"; done
```

Critério de aceite: a linha `N designações, M processos distintos` tem de bater com a
referência (aqui 9/8). Se subir o fator para 1.0 resolver, é sinal de SEI lento no dia —
aí o fator é a válvula, não o código.
