"""Por cada recolección: posición de portada de cada nota (la mejor hasta esa hora) y si estaba entre las 10
primeras en esa recolección (home_top10_corridas subió frente a la recolección anterior)."""
import os
import json, subprocess, sys
from pathlib import Path
M = Path(os.environ.get("VUELTA005_DIR", "/tmp/vuelta005"))
REPO = "/home/user/informado-recolector"
idx = [l.split() for l in (M / "indice.txt").read_text().splitlines()]
orden = [c for c, f in idx]
fin = dict((c, f) for c, f in idx)
def notas(c):
    d = M / "datos" / c / "datos" / "notas"
    out = {}
    if d.exists():
        archivos = [(p.name, p.read_text(encoding="utf-8")) for p in d.glob("*.json")]
    else:
        ls = subprocess.run(["git", "-C", REPO, "ls-tree", "--name-only", c, "datos/notas/"], capture_output=True, text=True).stdout.split()
        archivos = [(p, subprocess.run(["git", "-C", REPO, "show", f"{c}:{p}"], capture_output=True, text=True).stdout) for p in ls]
    for _, txt in archivos:
        for nid, n in json.loads(txt).items():
            out[nid] = (n["diario"], n["fecha"], n.get("home_mejor_pos"), n.get("home_top10_corridas", 0), n.get("tema"))
    return out
(M / "tapa").mkdir(exist_ok=True)
cache = {}
pedidos = sys.argv[1:]
for c in pedidos:
    dest = M / "tapa" / f"{c}.json"
    if dest.exists():
        continue
    k = orden.index(c)
    prev = orden[k - 1] if k else None
    a = cache.get(c) or notas(c)
    b = (cache.get(prev) or notas(prev)) if prev else {}
    cache = {c: a}
    top10 = [i for i, v in a.items() if v[3] > (b.get(i, (0, 0, 0, 0))[3] or 0)]
    pos = {i: [v[0], v[1], v[2], v[4]] for i, v in a.items() if v[2]}
    dest.write_text(json.dumps({"fin": fin[c], "prev": prev, "top10": top10, "pos": pos}))
    print(c[:8], fin[c], len(top10), flush=True)
