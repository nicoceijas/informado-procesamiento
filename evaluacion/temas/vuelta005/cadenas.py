"""Corre las cadenas de recolecciones (una por día, con 6 h de precalentamiento) en paralelo."""
import json, os, subprocess, sys, gzip, shutil
from datetime import datetime, timedelta, timezone
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
AR = timezone(timedelta(hours=-3))
M = Path(os.environ.get("VUELTA005_DIR", "/tmp/vuelta005"))
idx = [l.split() for l in (M / "indice.txt").read_text().splitlines()]
idx = [(c, datetime.fromisoformat(f)) for c, f in idx]
def chain(nombre, desde, hasta):
    return nombre, [(c, f) for c, f in idx if desde <= f <= hasta]
D = lambda s: datetime.fromisoformat(s).replace(tzinfo=AR)
cadenas = [chain("c11", D("2026-12-11T15:00"), D("2026-12-11T23:30"))]
for dia in ["2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22"]:
    d0 = D(dia + "T00:00")
    cadenas.append(chain("c" + dia[-2:], d0 - timedelta(hours=6), d0 + timedelta(hours=24, minutes=59)))
# orden: las más largas primero
cadenas.sort(key=lambda x: -len(x[1]))
for n, cs in cadenas: print(n, len(cs), flush=True)
def correr(nc):
    nombre, cs = nc
    ant = None
    for c, f in cs:
        out = M / "out" / nombre / f.strftime("%Y-%m-%dT%H%M%SZ")
        if not (out / "actual.json.gz").exists():
            if (out / "actual.json").exists():
                pass
            else:
                env = {**os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
                r = subprocess.run([str(Path(__file__).resolve().parent / "foto.sh"), c, str(out)] + ([str(ant)] if ant else []), env=env)
                if r.returncode or not (out / "actual.json").exists():
                    print("FALLO", nombre, c, f, flush=True); continue
            (out / "secciones.json").unlink(missing_ok=True)
            # guardo el actual sin comprimir para el siguiente, y comprimido
            with open(out / "actual.json", "rb") as a, gzip.open(out / "actual.json.gz", "wb") as g:
                shutil.copyfileobj(a, g)
        else:
            with gzip.open(out / "actual.json.gz", "rb") as g, open(out / "actual.json", "wb") as a:
                shutil.copyfileobj(g, a)
        if ant and ant.exists(): ant.unlink()
        ant = out / "actual.json"
        (out / "commit").write_text(c)
    if ant and ant.exists(): ant.unlink()
    print("LISTA", nombre, flush=True)
with ThreadPoolExecutor(4) as ex:
    list(ex.map(correr, cadenas))
print("TODO LISTO")
