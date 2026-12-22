"""Diagnóstico: grupos con notas en «otros». Uso: python3 diag_otros.py COMMIT [patrón]"""
import json, os, re, subprocess, sys, tempfile
from collections import Counter
from datetime import datetime
from pathlib import Path
M = Path(os.environ.get("VUELTA005_DIR", "/tmp/vuelta005"))
c = sys.argv[1]
W = M / "datos" / c
if not (W / "datos").exists():
    W.mkdir(parents=True, exist_ok=True)
    subprocess.run(f"git -C /home/user/informado-recolector archive {c} datos | tar -x -C {W}", shell=True, check=True)
datos = W / "datos"
tmp = Path(tempfile.mkdtemp(dir=M))
PROC = "/home/user/informado-procesamiento"
subprocess.run([sys.executable, "-m", "clasificador", "--notas", str(datos / "notas"), "--config", "/home/user/informado/config",
                "--recoleccion", str(datos / "ultima_recoleccion.json"), "--salida", str(tmp / "secciones.json")], cwd=PROC, check=True,
               capture_output=True)
os.environ["PARAMS_EXTRA"] = json.dumps({"editor": 0, "historias_juez": 0, "fichas_partidos": 0, "partir_pais": 0,
                                         "cohesion_significado": 0, "reagrupar_sacadas": 0, "historias_significado": 0})
os.environ["INFORMADO_CONFIG"] = "/home/user/informado/config"
sys.path.insert(0, PROC); os.chdir(PROC)
from agrupador import agrupar as A
A.NOTAS = datos / "notas"; A.SALIDA = tmp; A.SECCIONES = json.loads((tmp / "secciones.json").read_text())
capt = {}
orig = A.agrupar
def envuelta(*a, **k):
    g = orig(*a, **k); capt["g"] = g; return g
A.agrupar = envuelta
fin = json.loads((datos / "ultima_recoleccion.json").read_text())["fin"]
A.main(datetime.fromisoformat(fin))
sem = A._NOTAS_SEMANA
perdidos, achicados, temas = [], [], 0
for g in capt["g"]:
    ns = [sem[i] for i in g]
    todos = {n["diario"] for n in ns}
    sec = {n["diario"] for n in ns if n["tema"] != "otros"}
    if len(sec) >= 2:
        temas += 1
        if len(todos) >= 3 and len(todos) > len(sec):
            achicados.append((len(sec), len(todos), ns[0]["titulo"][:70]))
    elif len(todos) >= 3:
        perdidos.append((len(sec), len(todos), ns[0]["titulo"][:70]))
# Las notas en «otros» que están solas (grupo de 1) pero tienen pares en algún tema
pat = sys.argv[2] if len(sys.argv) > 2 else None
res = {"fin": fin, "temas": temas, "perdidos": len(perdidos), "achicados": len(achicados),
       "ej_perdidos": sorted(perdidos, key=lambda x: -x[1])[:15], "ej_achicados": sorted(achicados, key=lambda x: -(x[1]-x[0]))[:15],
       "otros_motivos": Counter(n.get("motivo", "?") for n in sem if n["tema"] == "otros").most_common(8)}
if pat:
    from agrupador.texto import normalizar
    for g in capt["g"]:
        ns = [sem[i] for i in g]
        hits = [n for n in ns if re.search(pat, normalizar(n["titulo"]))]
        if hits:
            res.setdefault("patron", []).append([len(ns), sorted({(n["diario"], n["tema"]) for n in hits})])
print(json.dumps(res, ensure_ascii=False, indent=1))
