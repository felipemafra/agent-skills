import cv2, numpy as np, json, sys

W = sys.argv[1]  # diretorio de trabalho com src.jpg, esr_x4.png e faces.json
src = cv2.imread(W + "/src.jpg")
esr = cv2.imread(W + "/esr_x4.png")
H, Wd = esr.shape[:2]
faces = json.load(open(W + "/faces.json"))  # [[x,y,w,h,score], ...] em px do ESRGAN

# base fiel: Lanczos 4x (nada inventado) e variante com denoise + unsharp
faith = cv2.resize(src, (Wd, H), interpolation=cv2.INTER_LANCZOS4)
den = cv2.fastNlMeansDenoisingColored(src, None, 3, 3, 5, 15)
den4 = cv2.resize(den, (Wd, H), interpolation=cv2.INTER_LANCZOS4)
blur = cv2.GaussianBlur(den4, (0, 0), 2.2)
sharp4 = cv2.addWeighted(den4, 1.45, blur, -0.45, 0)

# mascara eliptica por rosto, com borda suave
mask = np.zeros((H, Wd), np.uint8)
for x, y, fw, fh, *_ in faces:
    cx, cy = x + fw / 2, y + fh * 0.52
    cv2.ellipse(mask, (int(cx), int(cy)), (int(fw * 0.62), int(fh * 0.66)), 0, 0, 360, 255, -1)
m = cv2.GaussianBlur(mask, (0, 0), max(1.0, 0.05 * Wd / 2.5)).astype(np.float32)[..., None] / 255.0

# dentro do rosto: pixels originais ampliados + pouca textura IA (mantem nitidez sem inventar traco)
face_layer = 0.80 * faith + 0.20 * esr
out = np.clip(sharp4 * (1 - m) + face_layer * m, 0, 255).astype(np.uint8)

cv2.imwrite(W + "/foto_rostos_preservados_4x.png", out, [cv2.IMWRITE_PNG_COMPRESSION, 4])
cv2.imwrite(W + "/foto_rostos_preservados_4x.jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 95])
cv2.imwrite(W + "/foto_fiel_4x.jpg", sharp4, [cv2.IMWRITE_JPEG_QUALITY, 95])
print("ok", out.shape, int(mask.sum() / 255))
