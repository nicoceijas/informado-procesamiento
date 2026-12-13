"""Corre la evaluación de los temas con cada variante de experimento.json y deja un resumen (12/12).
Lo usa el workflow «Experimento de temas», que corre en la máquina de GitHub (ahí se pueden bajar los
modelos de significado)."""
import json, os, subprocess, sys
from pathlib import Path

aqui = Path(__file__).parent
notas, config, salida = sys.argv[1], sys.argv[2], Path(sys.argv[3])
variantes = json.loads((aqui / "experimento.json").read_text(encoding="utf-8"))["variantes"]
lineas = []
for v in variantes:
    env = dict(os.environ, PARAMS_EXTRA=json.dumps(v["params"]))
    r = subprocess.run([sys.executable, str(aqui / "evaluar.py"), "--notas", notas, "--config", config],
                       capture_output=True, text=True, env=env)
    lineas.append(f"### {v['nombre']} {json.dumps(v['params'])}")
    lineas.append(r.stdout if r.returncode == 0 else "FALLÓ\n" + r.stderr[-3000:])
    lineas += [l for l in r.stderr.splitlines() if "editor:" in l]
    salida.write_text("\n".join(lineas) + "\n", encoding="utf-8")
