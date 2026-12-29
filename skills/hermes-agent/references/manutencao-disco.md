# Manutenção de disco do Hermes (Windows)

Ganhos medidos em 2026-12 (~21 GB no home + 674 MB de caches fora dele).

## 1. tools/ — versões órfãs (maior ganho fácil)
`tools/facts.json` é a fonte da verdade: `packages.<nome>.entry` diz qual diretório está ativo.
Todo diretório em `tools/` que não é `entry` de nenhum pacote (nem `.links`) é lixo de upgrade:

```python
facts = json.load(open(H + "/tools/facts.json"))["packages"]
active = {p["entry"] for p in facts.values()}
# apagar dirs de tools/ fora de active, incluindo .reclaim-*
```

Rendeu ~1,6 GB (chromium duplicado, git antigo, cua-driver antigo, npm antigo). Pacote ativo ausente é re-baixado sozinho, então é seguro.

## 2. hermes-agent/ (repo do app)
- `apps/desktop/release/win-unpacked/Hermes.exe` é o app em execução — nunca apagar.
- `.cache/desktop-inputs` (electron-builder): apagável, ~420 MB.
- `git gc --prune=now` consolida packs (483 -> 411 MB).
- `apps/desktop/build` e `node_modules` (6+ GB): só com ordem explícita; regeneráveis, mas custam build/download.

## 3. backups/ e logs/
- Snapshot `state.pre-swap-*.db` de 700+ MB comprime ~1,7x com gzip level 1 em segundos — preserva a recuperação sem ocupar o espaço.
- `logs/*.log.2`, `.log.3`, `errors.log.1` são rotações mortas: apagar.
- Caches fora do home: `%LOCALAPPDATA%\npm-cache` (`npm cache clean --force`) e `%LOCALAPPDATA%\pip\cache`.

## 4. state.db ao vivo
- `PRAGMA auto_vacuum=0`: `incremental_vacuum` não faz efeito; só `VACUUM` completo encolhe o arquivo, e ele exige lock exclusivo (app fechado).
- Limpar `state_meta` de admissões terminais devolve páginas à freelist; o arquivo só diminui no VACUUM offline.
- Depois: `PRAGMA quick_check` e `wal_checkpoint(TRUNCATE)` para zerar o `-wal`.
