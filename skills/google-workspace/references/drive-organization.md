# Auditar e reorganizar um Drive grande

Use quando o tema for "organizar meus arquivos do Drive": auditar a estrutura
atual, propor um esquema e executar a movimentação. A ordem é sempre auditoria →
proposta → aprovação → movimento. Nada é movido nem apagado antes do "pode
fazer".

## 1. Escolher o caminho de acesso

- **Drive for Desktop montado** (`G:\Meu Drive` no host de casa): leitura rápida
de nomes e metadados, escrita direta de arquivos novos. É o caminho bom para
**escanear** e para **criar** arquivos (transcrições, índices, planilhas).
- **API** (`google_api.py`, ver SKILL.md): use para **mover** e **renomear**,
  sobretudo `.gdoc`/`.gsheet`/`.gform`. Mover essas capas pelo filesystem recria
o arquivo e pode perder ID/link/compartilhamento; `files().update(addParents=…,
removeParents=…)` preserva tudo.
- Apagar pelo mount cai na **lixeira do Drive** (recuperável 30 dias) — é seguro,
  mas o efeito colateral existe: apagar um `.gsite`/`.gform` manda o Site/Form
  inteiro para a lixeira. Avise antes.

## 2. Escanear sem travar

`find` e `du -sm` recursivos no mount do Drive estouram timeout de 3 min em
poucos milhares de arquivos (cada `stat` é uma ida à rede). Use Python com
`os.scandir` e profundidade limitada, gravando o resultado em JSON antes de
imprimir:

```python
def count(path, maxdepth, depth=1):
    n = 0
    with os.scandir(path) as it:
        for e in it:
            if e.is_dir(follow_symlinks=False):
                n += count(e.path, maxdepth, depth+1) if depth < maxdepth else 0
            else:
                n += 1
    return n
```

- Rode um scan por chamada (raiz, depois os 8-12 maiores), senão a soma ainda
  estoura; e sempre com `maxdepth` <= 3.
- Tamanho: `du` é caro. Para decidir o que é grande, `st_size` de arquivos
  individuais basta (executáveis, PDFs de 40 MB, vídeos).
- Datas: `st_mtime` no mount reflete a cópia local; para datar gravações de
  celular use os metadados do próprio arquivo (ver skill `audio-transcription`).

## 3. O que o diagnóstico precisa mostrar

Quatro sinais que justificam a proposta, sempre com números:

1. **Arquivos soltos na raiz** (contar; >20 já é bagunça) — variantes do mesmo
   documento, exports de conversa cujo nome é a primeira frase do chat, mídia
   avulsa, instaladores.
2. **Pastas sobrepostas**: o mesmo assunto com duas ou três casas (`Ebooks/` e
   `Organizar/Ebooks`, `KB/` e `Organizar/KB`, `Trabalho/` e `Documentos/Ebserh`).
3. **Pasta-depósito**: qualquer coisa chamada `Organizar`, `Outros`,
   `Downloads`, `Cópia de`. O nome é o sintoma.
4. **Ruído de versão**: `_V2.._V5`, `Cópia de …`, `(1).pdf`, `(2).png`.

## 4. Esquema a propor (base: o que o usuário já usa)

A pasta `Documentos/Pagamentos` dele já segue `00_Faturas_Cartao`,
`01_Contas_Casa` … `12_Renda` com `_Entrada`, `_Indice`, `_Arquivo`. Generalize
esse padrão em vez de inventar taxonomia nova — ele aprova o que reconhece.

Primeiro nível numerado, ~8 pastas, máximo 3 níveis:

```
00_ENTRADA  01_TRABALHO  02_FINANCAS_PESSOAIS  03_ESTUDOS
04_TECNICO_LAB  05_FAMILIA  06_HOBBY  07_IA_E_PESQUISA  08_ARQUIVO
```

Regras que acompanham a proposta: uma única casa por assunto; prefixo numérico
só no 1º nível; nome de arquivo `AAAA-MM-DD_Assunto.ext`; versões em
`_versoes/` com só a vigente na pasta principal; `00_ENTRADA` varrida
mensalmente; `08_ARQUIVO` com data de revisão.

## 5. Preferências firmes deste usuário

- **Só a versão mais atual de documentos de trabalho.** Quando ele diz que as
diretrizes "só precisam da mais atual", as intermediárias vão para a lixeira
(ele confirmou V1–V4 fora). Mas documento com nomes diferentes que parecem
versão (`_GERAL`, `_DEFESA_TRABALHADOR`) é documento distinto: confira data e
título antes de agrupar como V-n.
- **Trabalho antigo não se apaga.** Columbia, Petrobras, Dell, CTA: se está lá,
tem importância. Vão inteiros para `08_ARQUIVO/Trabalho-historico/<empresa>`,
em triagem de conteúdo e sem prazo de descarte. Retire qualquer prazo de
limpeza desse material da proposta.
- **Arquivo sem dono não é lixo por ser estranho.** Áudio chamado `Grava (1).m4a`
  pode ser prova de processo. Antes de propor exclusão, datar e identificar; se
  encaixar numa janela de processo/assunto, mantém.
- **Ruído de fato é lixo**: `.adding` (transferência incompleta, 0 byte útil),
  `desktop.ini`, `My test doc`, instalador rebaixável, cópia de manual que já
  existe.

## 6. Executar

Fases, com o usuário vendo o resultado de cada uma: índice planilha (origem→
destino) → criação das pastas → movimento em lotes pela API com log → renomeações
→ exclusões confirmadas. Depois de cada lote, listar o que mudou e o que falhou;
não declare a reorganização concluída sem conferir a contagem de arquivos contra
o inventário inicial.
