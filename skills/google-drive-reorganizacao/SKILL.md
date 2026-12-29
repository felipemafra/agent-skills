---
name: google-drive-reorganizacao
description: Reorganizar pastas do Google Drive em lotes.
---

# Reorganizar o Google Drive em lotes

## Antes de mover
1. Monte o Drive (DriveFS) e trabalhe por caminho de filesystem — evita API e preserva ID/link.
2. Levante a estrutura com `os.scandir` limitado em profundidade. `find`/`du -s` sobre o Drive estouram timeout, e contagens por profundidade SUBESTIMAM o total (acervo de 8 mil fotos pode aparecer como 3 mil). Nunca apresente esse número como total real.
3. Gere um CSV de plano (`tipo, origem, destino, obs`) e peça aprovação. Use destinos `00_ENTRADA` (triagem) e `DESCARTE` como valores especiais.

## Armadilha que custa horas
O destino do CSV é a PASTA, não o caminho completo. `alvo_unico(dest, basename(orig))` aninha `Fotos` em `05_FAMILIA/Fotos/Fotos`.
- Sempre, depois de mover, rode um flatten: se uma pasta tem um único filho com o mesmo nome (compare com acentos/espaços normalizados), suba o conteúdo e remova o filho.
- Mesmo com nomes diferentes pode haver aninhamento (ex.: `Vídeos` dentro de `Videos`); trate merges de pares equivalentes explicitamente.

## Execução
- `os.rename` primeiro; `shutil.move` só como fallback. Registre status por item (`ok-rename` = movimentação atômica server-side, prova de que nada foi copiado/duplicado).
- Rode em background com notificação: mover milhares de itens via DriveFS leva minutos e o `terminal` em foreground estoura o timeout.
- Nunca apague sem autorização explícita; remova pastas vazias com `os.rmdir` após conferir `listdir`.
- Ao final confira: raiz sem arquivos soltos, nenhum aninhamento repetido, contagem por pasta de topo.

## Convenção aprovada pelo usuário (2026)
`00_ENTRADA` / `01_TRABALHO` / `02_FINANCAS_PESSOAIS` / `03_ESTUDOS` / `04_TECNICO_LAB` / `05_FAMILIA` / `06_HOBBY` / `07_IA_E_PESQUISA` / `08_ARQUIVO`, máximo 3 níveis, nomes `AAAA-MM-DD_assunto.ext`, versões em `_versoes`. Pastas genéricas (`Organizar`, `Outros`, `Downloads`) não sobrevivem; trabalho antigo de empresas vai inteiro para `08_ARQUIVO/Trabalho-historico` sem triagem de conteúdo.
