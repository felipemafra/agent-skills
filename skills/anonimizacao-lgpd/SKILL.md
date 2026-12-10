---
name: anonimizacao-lgpd
description: "Anonimizar dados pessoais (PII) em PDF, DOCX, HTML e TXT antes de enviar documentos para LLMs ou agentes externos."
version: 1.0.0
license: GPL-3.0
platforms: [windows, linux, macos]
tags: [lgpd, privacidade, anonimizacao, pii, lai, seguranca]
---

# Anonimização de documentos antes do envio ao LLM

## Quando usar

Use sempre que um documento administrativo, e-mail, contrato ou qualquer arquivo com dado pessoal (PII) for entrar no contexto de um agente ou LLM externo. Suporta PDF (via `pdftotext`), DOCX/XLSX/PPTX, HTML, TXT/MD e `stdin`.

**Regra de ouro:** o texto bruto nunca entra no contexto. A ordem é sempre:

1. **Classificação primeiro:** conteúdo sigiloso (reservado/secreto/ultrassecreto) **não** entra no contexto nem anonimizado. Documentos ostensivos podem conter dados pessoais (art. 31 da LAI / LGPD) e devem passar pelo passo seguinte.
2. **Gate (`--check`):** rode `python scripts/anonimizar.py <arquivo> --check`.
   - Exit `0`: `SEM_PII` (pode prosseguir).
   - Exit `3`: `RESTRITO` (contém PII — obrigatório anonimizar).
3. **Anonimizar:** gere um arquivo `.anon.txt` e **leia apenas o `.anon.txt`**. 
4. **Trabalhar e restaurar:** analise ou redija sobre o texto anonimizado e, se precisar devolver o texto final com os dados reais, restaure localmente usando o mapa JSON gerado.

> Nunca execute `cat` ou `--stdout` no arquivo original antes de rodar `--check`.

## Comandos principais

```bash
# 1. Verificar se há PII (exit 3 se encontrar, 0 se limpo)
python scripts/anonimizar.py doc.pdf --check

# 2. Anonimizar para arquivo (nunca imprime o texto bruto no stdout)
python scripts/anonimizar.py doc.pdf -o doc.anon.txt

# 3. Mostrar texto JÁ anonimizado no stdout
python scripts/anonimizar.py doc.html --stdout

# 4. Mascarar nomes próprios (ex.: saúde, correcional)
python scripts/anonimizar.py doc.txt --mascarar-nomes
python scripts/anonimizar.py doc.txt --mascarar-nomes --nomes nomes.txt

# 5. Manter número de processo administrativo (opcional)
python scripts/anonimizar.py doc.txt --manter-processo

# 6. Restaurar dados originais localmente a partir do mapa
python scripts/anonimizar.py doc.anon.txt --restaurar <mapa.json> -o original.txt

# 7. Saída em JSON para automações
python scripts/anonimizar.py doc.pdf --check --relatorio-json

# 8. CPF com dígito verificador inválido (erro de digitação, digitalização ruim)
python scripts/anonimizar.py doc.pdf --cpf-permissivo -o doc.anon.txt
```

**CPF é validado por dígito verificador.** Por padrão, um número com DV inválido **não** é
mascarado (evita falso positivo em data/valor). Isso é um vazamento quando o documento traz
CPF digitado errado: nesse caso, `--cpf-permissivo` mascara todo padrão de CPF, válido ou
não.

*(Dica: não canalize o `--check` por `head`/`tail` quando precisar do código de saída, pois o pipe mascara o exit code `3`.)*

## Armazenamento do mapa de reidentificação

O mapa JSON é a chave de reidentificação e é tão sensível quanto o documento original.

- **Precedência de diretório:** `SEI_PII_DIR` (variável de ambiente) > `%LOCALAPPDATA%/sei-pii/config.json` (`{"dir": "..."}`) > `%LOCALAPPDATA%/sei-pii/maps/` (padrão local).
- Mantenha os mapas **fora** de repositórios Git e pastas sincronizadas em nuvens pessoais.
