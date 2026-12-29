---
name: upscaling-fotos-fidelidade
description: "Ampliar foto sem alterar rostos: fiel ou híbrido."
version: 1.0.0
category: creative
author: Felipe M.
license: private
metadata:
  hermes:
    tags: [imagem, upscale, restauracao, fidelidade]
    related_skills: [text-to-image-free, pdf]
---

# Upscaling de foto com fidelidade de rosto

## When to Use

Usar quando o usuário pede para "melhorar a resolução", "dar mais nitidez" ou "ampliar para imprimir" uma foto com pessoas — sobretudo quando exige que os rostos NÃO saiam alterados/distorcidos (turma escolar, foto de família, retrato). Serve também para foto emoldurada/com legenda.

Suporte: `scripts/compose_faces_preserved.py <dir>` (lê `src.jpg`, `esr_x4.png` e `faces.json` do diretório e grava as duas versões).

## Regra zero — o que a IA faz com rostos

- Restauradores de rosto (GFPGAN, CodeFormer, face-enhance em geral) e GANs agressivos **reescrevem traços**: mudam boca, olhos e expressão. Nunca use quando o requisito é "não alterar os rostos" e nunca prometa "recuperar" o original.
- Real-ESRGAN `realesrgan-x4plus` em imagem inteira altera rostos (plastifica a pele e troca micro-expressões — verificado: boca fechada virava boca aberta). Ele só é aceitável **fora** da área dos rostos.
- Origem do arquivo importa mais que o modelo: um JPEG de WhatsApp (1280 px, ~200 KB) já perdeu o detalhe. Diga isso ao usuário e recomende pedir o original (celular/câmera/Google Fotos) antes de aceitar reconstrução por IA.

## Procedimento

1. **Diagnosticar a fonte** (sempre, antes de qualquer coisa):
   ```bash
   ffprobe -v error -show_entries stream=width,height,pix_fmt -of csv=p=0 foto.jpg
   ls -la foto.jpg
   ```
   ffmpeg/ffprobe em `C:/Users/felip/AppData/Local/hermes/tools/ffmpeg-*/bin/`. Anote px, bytes e px/byte (compressão).
2. **Preparar o ambiente** (o python padrão do host não tem PIL):
   ```bash
   uv venv venv && uv pip install --python venv/Scripts/python.exe pillow numpy opencv-contrib-python-headless
   ```
3. **Baixar o binário Real-ESRGAN ncnn-vulkan (Windows)** direto do GitHub release, com `curl -L` (os assets ficam em objects.githubusercontent.com; sem `-L` falha):
   `realesrgan-ncnn-vulkan-20220424-windows.zip` (tag v0.2.5.0) — traz `models/realesrgan-x4plus` e `realesr-animevideov3`. Com GPU MX550 2 GB, 1280x799 → 4x levou ~90 s com `-t 200`; faça smoke test em recorte 420x300 primeiro (~18 s) e inspecione visualmente antes da foto inteira.
4. **Detectar rostos** com YuNet (OpenCV): baixar `face_detection_yunet_2023mar.onnx` do opencv_zoo e rodar em ~1600 px de altura (escalar as caixas de volta). Confiança 0,45 acha rostos pequenos; conferir a contagem contra o número de pessoas da foto.
5. **Compor as duas versões** — `scripts/compose_faces_preserved.py` faz isto: base fiel = Lanczos 4x (sem inventar pixel), detalhe IA só no fundo/roupa/cabelo, e nas elipses de rosto usa 0,80 × Lanczos puro + 0,20 × ESRGAN para não ficar borrado; máscara elíptica (0,62 × largura, 0,66 × altura, centro em 0,52 da altura do box) com feather ≈ 5% da largura.
6. **Entregar dois arquivos**: `<nome>_rostos_preservados_4x.jpg` (recomendada) e `<nome>_fiel_4x.jpg` (só denoise leve + Lanczos + unsharp; é o máximo sem gerar pixel). Mencionar o PNG sem perda para gráfica.

## Verificação obrigatória antes de entregar

- Recortar o MESMO trecho (box × escala) do original e do resultado, reduzir para ~840 px e olhar com visão: procurar boca/olho alterado, pele de plástico, halo em volta do rosto e emenda na máscara.
- Olhar a foto inteira reduzida (~1100 px): conferir moldura, legenda e fundo por artefatos; contar rostos detectados contra pessoas visíveis.
- Se um rosto ficou sem máscara (criança pequena/parcialmente oculta), o ESRGAN mexeu nele — refaça a máscara.

## Modelos sem GAN (testados em 20/12/2026, 5 modelos no mesmo recorte de rostos)

- `realesrnet-x4plus` NÃO existe em ncnn (nem no zip, nem no HF edgetools/realesrgan) — não perca tempo procurando; o equivalente "sem GAN" prático é o EDSR do OpenCV.
- **EDSR_x4 / FSRCNN_x4 (OpenCV dnn_superres, treinados por MSE, sem GAN)**: preservam geometria e expressão do rosto e ainda dão nitidez real. EDSR é o mais natural; FSRCNN é mais contrastado e tem leve ringing. São a melhor escolha DENTRO da máscara de rosto.
- `realesr-animevideov3` também altera rostos (olhos/sobrancelhas mudam) — não usar em pessoas.
- Receita do EDSR: `opencv-contrib-python-headless==4.10.0.84` (OpenCV 5.x NÃO lê os .pb do TF em dnn_superres: `model_proto.has_graph()`), modelos `EDSR_x4.pb`/`FSRCNN_x4.pb` de Saafke/*_Tensorflow, tiling 256 px com padding de 16 px (photo inteira ~7 min, 20 tiles).
- **Versão recomendada (v2)**: ESRGAN x4plus fora do rosto + EDSR x4 puro dentro da máscara elíptica (em vez de Lanczos). Entrega `<nome>_v2_edsr_rostos.jpg`; manter a v1 e a fiel como alternativas.

## Modelos e entrega

- `realesrgan-x4plus` = foto; `realesr-animevideov3` = ilustração/anime (aceita `-s 2/3/4`), mas não usar em pessoas; `-x` (TTA) dobra o tempo sem ganho relevante aqui.
- Entregar via `MEDIA:` no chat; nada gravado no Drive/SEI sem ordem dele. Oferecer versão 40×30 cm/300 dpi para impressão (fila "PDF SEI" no trabalho).
- Não vender a IA como "recuperação": dizer o que é reconstrução plausível e o que é preservação de pixel.
