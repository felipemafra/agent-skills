import re, zlib, sys
p = sys.argv[1]
d = open(p, 'rb').read()
txt = []
for m in re.finditer(rb'stream\r?\n', d):
    s = m.end(); e = d.find(b'endstream', s)
    if e < 0: continue
    try:
        raw = zlib.decompress(d[s:e])
    except Exception:
        continue
    if b'Tj' not in raw and b'TJ' not in raw: continue
    for blk in re.findall(rb'\[(.*?)\]\s*TJ|\((?:\\.|[^\\()])*\)\s*Tj', raw, re.S):
        pass
    for t in re.findall(rb'\((?:\\.|[^\\()])*\)', raw):
        txt.append(t[1:-1].decode('latin-1'))
out = ' '.join(txt)
out = re.sub(r'\\([()\\])', r'\1', out)
out = re.sub(r'\s+', ' ', out)
print(len(out))
open(p + '.txt', 'w', encoding='utf-8').write(out)
for kw in ['Mafra', '384', 'novembro', 'Boletim']:
    for m in re.finditer(kw, out):
        print('---', kw, ':', out[max(0, m.start()-200):m.start()+250])
        break
