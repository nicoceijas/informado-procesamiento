"""Control general del agrupador (iteración 14, 14/12/2026).

Los casos de evaluar.py miden si los asuntos quedan bien armados, pero no cuánto produce el agrupador.
Este control repite un día de producción con las notas congeladas: una vuelta cada 30 minutos (como
«Procesar»), cada una con los ids de la anterior (como procesar.py), y en cada vuelta mide:
  - temas e historias de la semana, temas e historias de «Hoy»;
  - las historias visibles (las que titula el titulador: semana, sus «afuera» y Hoy);
  - cuántos títulos nuevos pediría el titulador, con su misma regla (titulador/produccion.py: se rehace
    el título de una historia visible cuando cambian sus notas);
  - si el editor está prendido, cuántas preguntas nuevas haría (EDITOR_SOLO_CONTAR: no llama al
    modelo; las preguntas quedan anotadas como hechas para la vuelta siguiente).

Uso:
  python evaluacion/temas/control_general.py --config RUTA_DE_INFORMADO/config \
      --titulador RUTA_DE_INFORMADO_TITULOS --desde 2026-12-11T00:00:00-03:00 --hasta 2026-12-12T00:00:00-03:00 \
      [--raiz RUTA_DEL_CODIGO_DE_PROCESAMIENTO] [--cada 30] [--salida RESUMEN.json]
--raiz permite medir el código de otra rama (por ejemplo, un clon de main) con el mismo script.
Los parámetros se cambian con PARAMS_EXTRA, como en la evaluación.
"""
import argparse
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]


def cargar_notas(carpeta):
    dias = {}
    for f in sorted(Path(carpeta).glob("*.json*")):
        crudo = gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes()
        dias[f.name.replace(".gz", "")] = json.loads(crudo.decode("utf-8"))
    return dias


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--notas", default=str(AQUI / "notas"))
    ap.add_argument("--config", required=True)
    ap.add_argument("--titulador", required=True, help="clon de informado-titulos (usa su regla de qué titular)")
    ap.add_argument("--desde", required=True)
    ap.add_argument("--hasta", required=True)
    ap.add_argument("--cada", type=int, default=30, help="minutos entre vueltas")
    ap.add_argument("--raiz", default=str(RAIZ), help="código de procesamiento a medir")
    ap.add_argument("--tope-hoy", type=int, default=0,
                    help="propuesta: el titulador titula solo las primeras N historias de Hoy (0 = todas)")
    ap.add_argument("--rehacer-min-notas", type=int, default=0,
                    help="propuesta: un título se rehace solo si la historia sumó al menos N notas desde que se "
                         "tituló (0 = con cualquier cambio de notas, como hoy)")
    ap.add_argument("--salida")
    a = ap.parse_args()

    sys.path.insert(0, str(Path(a.titulador).resolve()))
    from titulador.produccion import planear, huella, visibles
    sys.path.insert(0, str(Path(a.raiz).resolve()))
    from agrupador.continuidad import ids_de

    dias = cargar_notas(a.notas)
    desde, hasta = datetime.fromisoformat(a.desde), datetime.fromisoformat(a.hasta)
    tmp = Path(tempfile.mkdtemp())
    env = dict(os.environ)
    if json.loads(os.environ.get("PARAMS_EXTRA") or "{}").get("editor"):
        # Una copia de las respuestas guardadas: las preguntas contadas se anotan ahí.
        copia = tmp / "editor_cache.json"
        base = os.environ.get("EDITOR_CACHE")
        if base and Path(base).exists():
            shutil.copy(base, copia)
        env.update(EDITOR_CACHE=str(copia), EDITOR_SOLO_CONTAR="1")
        env.pop("EDITOR_SOLO_IDS", None)

    anterior_ids, titulos, vueltas = None, {}, []
    t = desde
    while t <= hasta:
        ahora = t.isoformat()
        carpeta = tmp / "notas"
        shutil.rmtree(carpeta, ignore_errors=True)
        carpeta.mkdir()
        for nombre, dia in dias.items():
            sel = {k: n for k, n in dia.items() if datetime.fromisoformat(n["fecha"]) <= t}
            if sel:
                (carpeta / nombre).write_text(json.dumps(sel, ensure_ascii=False), encoding="utf-8")
        secciones, salida = tmp / "secciones.json", tmp / "salida"
        extra = []
        if anterior_ids:
            (tmp / "ids_anterior.json").write_text(json.dumps(anterior_ids, ensure_ascii=False), encoding="utf-8")
            extra = ["--ids-anterior", str(tmp / "ids_anterior.json")]
        editor_linea = ""
        for args in (["-m", "clasificador", "--notas", str(carpeta), "--config", a.config, "--salida", str(secciones)],
                     ["-m", "agrupador", "--notas", str(carpeta), "--config", a.config, "--salida", str(salida),
                      "--ahora", ahora, "--secciones", str(secciones), *extra]):
            r = subprocess.run([sys.executable, *args], cwd=a.raiz, capture_output=True, text=True, env=env)
            if r.returncode != 0:
                raise SystemExit(f"Falló {args[1]} con ahora={ahora}:\n{r.stderr[-2000:]}")
            editor_linea = next((l for l in r.stderr.splitlines() if l.startswith("editor:")), editor_linea)
        actual = json.loads((salida / "actual.json").read_text(encoding="utf-8"))
        anterior_ids = ids_de(actual)
        hoy_todas = len(actual["hoy"].get("historias", []))
        if a.tope_hoy:
            actual["hoy"]["historias"] = actual["hoy"].get("historias", [])[:a.tope_hoy]
        # El titulador: misma regla que en producción; se supone que titula todo lo pendiente.
        vigentes, pendientes, historias = planear(actual, {"titulos": titulos})
        if a.rehacer_min_notas:
            # Un título que ya existe sigue valiendo mientras la historia no sume N notas.
            pendientes = [h for h in pendientes if not vigentes.get(h)
                          or historias[h]["n_notas"] - vigentes[h]["n_notas"] >= a.rehacer_min_notas]
            for e in vigentes.values():
                e.pop("desactualizado", None)
        for hid in pendientes:
            vigentes[hid] = {"titulo": "x", "huella": huella(historias[hid]), "n_notas": historias[hid]["n_notas"]}
        titulos = vigentes
        m = re.search(r"(\d+) preguntas, (\d+) nuevas", editor_linea)
        v = {
            "ahora": ahora,
            "temas": len(actual["temas"]),
            "historias": len(actual["historias"]),
            "hoy_temas": len(actual["hoy"]["temas"]),
            "hoy_historias": hoy_todas,
            "visibles": len(visibles(actual)),
            "titulos_nuevos": len(pendientes),
            "editor_preguntas": int(m.group(1)) if m else None,
            "editor_nuevas": int(m.group(2)) if m else None,
        }
        vueltas.append(v)
        print(json.dumps(v, ensure_ascii=False), file=sys.stderr, flush=True)
        t += timedelta(minutes=a.cada)

    # La primera vuelta titula (y pregunta) todo desde cero: no cuenta para el gasto del día.
    resto = vueltas[1:]
    prom = lambda k: round(sum(v[k] for v in vueltas) / len(vueltas), 1)
    resumen = {
        "desde": a.desde, "hasta": a.hasta, "vueltas": len(vueltas), "cada_minutos": a.cada,
        "params_extra": json.loads(os.environ.get("PARAMS_EXTRA") or "{}"), "tope_hoy": a.tope_hoy,
        "rehacer_min_notas": a.rehacer_min_notas,
        "temas_prom": prom("temas"), "historias_prom": prom("historias"),
        "hoy_temas_prom": prom("hoy_temas"), "hoy_historias_prom": prom("hoy_historias"),
        "visibles_prom": prom("visibles"),
        "titulos_primera_vuelta": vueltas[0]["titulos_nuevos"],
        "titulos_dia": sum(v["titulos_nuevos"] for v in resto),
    }
    if vueltas[0]["editor_nuevas"] is not None:
        resumen["editor_primera_vuelta"] = vueltas[0]["editor_nuevas"]
        resumen["editor_nuevas_dia"] = sum(v["editor_nuevas"] or 0 for v in resto)
        resumen["editor_nuevas_max_vuelta"] = max(v["editor_nuevas"] or 0 for v in resto)
    texto = json.dumps({"resumen": resumen, "vueltas": vueltas}, ensure_ascii=False, indent=1) + "\n"
    if a.salida:
        Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
        Path(a.salida).write_text(texto, encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=1))
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
