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
    ap.add_argument("--rehacer-regla", default="notas", choices=["notas", "representativa", "proporcion", "hecho"],
                    help="14/12: notas = con N notas nuevas (--rehacer-min-notas); representativa = cuando cambia la "
                         "nota que el agrupador elige como «lo que cuenta ahora» en el tema principal; proporcion = "
                         "cuando las notas nuevas son al menos --rehacer-proporcion de las que tenía; hecho (17/12) = "
                         "la regla de producción (titulador/novedad.py), con la hora simulada")
    ap.add_argument("--rehacer-proporcion", type=float, default=0.3)
    ap.add_argument("--editor-cada", type=int, default=0,
                    help="14/12: el editor corre solo en las vueltas múltiplo de N minutos, y solo sobre las notas de "
                         "las historias visibles de la vuelta anterior (0 = en todas las vueltas, sin restringir)")
    ap.add_argument("--franjas", help="17/12: JSON {\"habil\": [[\"HH:MM\", minutos], ...], \"finde\": [...]}: "
                                      "minutos entre vueltas según la hora; reemplaza a --cada")
    ap.add_argument("--contar-desde", help="17/12: las vueltas anteriores calientan la memoria y no cuentan en el día")
    ap.add_argument("--salida")
    ap.add_argument("--volcar", help="15/12: JSONL.gz con las notas de cada historia visible en cada vuelta, para "
                                     "reproducir reglas de títulos sin volver a correr el agrupador")
    a = ap.parse_args()
    franjas = json.loads(a.franjas) if a.franjas else None

    def siguiente(t):
        """La próxima vuelta: según la franja de la hora t; nunca saltea el comienzo de otra franja."""
        if not franjas:
            return t + timedelta(minutes=a.cada)
        tabla = sorted(franjas["finde" if t.weekday() >= 5 and "finde" in franjas else "habil"])
        cortes = [t.replace(hour=int(h[:2]), minute=int(h[3:]), second=0, microsecond=0) for h, _ in tabla]
        actual = [m for c, (_, m) in zip(cortes, tabla) if c <= t]
        minutos = actual[-1] if actual else tabla[-1][1]          # antes del primer corte sigue la última franja
        prox = [c for c in cortes + [cortes[0] + timedelta(days=1)] if c > t]
        return min(t + timedelta(minutes=minutos), min(prox))
    volcado = gzip.open(a.volcar, "wt", encoding="utf-8") if a.volcar else None

    sys.path.insert(0, str(Path(a.titulador).resolve()))
    from titulador.produccion import planear, huella, visibles
    try:
        from titulador.produccion import foto
    except ImportError:
        foto = None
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

    params_base = json.loads(os.environ.get("PARAMS_EXTRA") or "{}")
    con_editor = bool(params_base.get("editor"))
    anterior_ids, titulos, vueltas, visibles_ids = None, {}, [], None
    t = desde
    while t <= hasta:
        if con_editor and a.editor_cada:
            toca = int((t - desde).total_seconds() // 60) % a.editor_cada == 0 and visibles_ids is not None
            env["PARAMS_EXTRA"] = json.dumps({**params_base, "editor": 1 if toca else 0})
            (tmp / "solo.json").write_text(json.dumps(sorted(visibles_ids or [])), encoding="utf-8")
            env["EDITOR_SOLO_IDS"] = str(tmp / "solo.json")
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
            # 16/12: la línea con el total («N preguntas, M nuevas»), no las de nota por nota o fuera de lugar
            editor_linea = next((l for l in r.stderr.splitlines() if l.startswith("editor:") and " nuevas" in l),
                                editor_linea)
        actual = json.loads((salida / "actual.json").read_text(encoding="utf-8"))
        anterior_ids = ids_de(actual)
        hoy_todas = len(actual["hoy"].get("historias", []))
        if a.tope_hoy:
            actual["hoy"]["historias"] = actual["hoy"].get("historias", [])[:a.tope_hoy]
        # El titulador: misma regla que en producción; se supone que titula todo lo pendiente.
        temas_por_id = {x["id"]: x for x in actual["temas"]}
        rep = {h["id"]: temas_por_id[h["temas"][0]]["titulo"] for h in actual["historias"] if h["temas"]}
        vis = visibles(actual)
        notas_de = {x["id"]: [n["id"] for n in x["notas"]] for x in actual["temas"]}
        visibles_ids = {i for h in actual["historias"] if h["id"] in vis for tid in h["temas"] for i in notas_de.get(tid, [])}
        vigentes, pendientes, historias = (planear(actual, {"titulos": titulos}, ahora=t) if a.rehacer_regla == "hecho"
                                           else planear(actual, {"titulos": titulos}))
        if volcado:
            for orden, hid in enumerate(vis):
                volcado.write(json.dumps({"ahora": ahora, "orden": orden, "historia": hid,
                                          "titulo_actual": historias[hid]["titulo_actual"],
                                          "notas": [n["id"] for n in historias[hid]["notas"]]}, ensure_ascii=False) + "\n")
        if a.rehacer_regla == "representativa":
            pendientes = [h for h in pendientes if not vigentes.get(h) or vigentes[h].get("rep") != rep.get(h)]
            for e in vigentes.values():
                e.pop("desactualizado", None)
        elif a.rehacer_regla == "proporcion":
            pendientes = [h for h in pendientes if not vigentes.get(h)
                          or historias[h]["n_notas"] - vigentes[h]["n_notas"] >= max(1, a.rehacer_proporcion * vigentes[h]["n_notas"])]
            for e in vigentes.values():
                e.pop("desactualizado", None)
        elif a.rehacer_min_notas:
            # Un título que ya existe sigue valiendo mientras la historia no sume N notas.
            pendientes = [h for h in pendientes if not vigentes.get(h)
                          or historias[h]["n_notas"] - vigentes[h]["n_notas"] >= a.rehacer_min_notas]
            for e in vigentes.values():
                e.pop("desactualizado", None)
        for hid in pendientes:
            vigentes[hid] = {"titulo": "x", "huella": huella(historias[hid]), "n_notas": historias[hid]["n_notas"],
                             "rep": rep.get(hid)}
            if a.rehacer_regla == "hecho":
                vigentes[hid].update(foto=foto(historias[hid]), foto_ids=[n["id"] for n in historias[hid]["notas"]],
                                     generado=t.isoformat())
        titulos = vigentes
        m = re.search(r"(\d+) preguntas, (\d+) nuevas", editor_linea)
        mp = re.search(r"(\d+) pedidos", editor_linea)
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
            "editor_pedidos": int(mp.group(1)) if mp else None,
        }
        editor_linea = ""
        vueltas.append(v)
        print(json.dumps(v, ensure_ascii=False), file=sys.stderr, flush=True)
        t = siguiente(t)

    # La primera vuelta titula (y pregunta) todo desde cero: no cuenta para el gasto del día.
    # Con --contar-desde, tampoco cuentan las vueltas de calentamiento (17/12).
    if a.contar_desde:
        corte = datetime.fromisoformat(a.contar_desde)
        calentamiento = [v for v in vueltas if datetime.fromisoformat(v["ahora"]) < corte]
        vueltas = [v for v in vueltas if datetime.fromisoformat(v["ahora"]) >= corte]
        resto = vueltas
    else:
        calentamiento = []
        resto = vueltas[1:]
    prom = lambda k: round(sum(v[k] for v in vueltas) / len(vueltas), 1)
    resumen = {
        "desde": a.desde, "hasta": a.hasta, "vueltas": len(vueltas), "cada_minutos": a.cada,
        "franjas": franjas, "contar_desde": a.contar_desde, "vueltas_calentamiento": len(calentamiento),
        "params_extra": json.loads(os.environ.get("PARAMS_EXTRA") or "{}"), "tope_hoy": a.tope_hoy,
        "rehacer_min_notas": a.rehacer_min_notas, "rehacer_regla": a.rehacer_regla,
        "rehacer_proporcion": a.rehacer_proporcion, "editor_cada": a.editor_cada,
        "temas_prom": prom("temas"), "historias_prom": prom("historias"),
        "hoy_temas_prom": prom("hoy_temas"), "hoy_historias_prom": prom("hoy_historias"),
        "visibles_prom": prom("visibles"),
        "titulos_primera_vuelta": (calentamiento or vueltas)[0]["titulos_nuevos"],
        "titulos_dia": sum(v["titulos_nuevos"] for v in resto),
    }
    if any(v["editor_pedidos"] is not None for v in vueltas):
        resumen["editor_pedidos_dia"] = sum(v["editor_pedidos"] or 0 for v in resto)
        resumen["editor_pedidos_max_vuelta"] = max(v["editor_pedidos"] or 0 for v in resto)
    if any(v["editor_nuevas"] is not None for v in vueltas):
        resumen["editor_primera_vuelta"] = (calentamiento or vueltas)[0]["editor_nuevas"]
        resumen["editor_nuevas_dia"] = sum(v["editor_nuevas"] or 0 for v in resto)
        resumen["editor_vueltas"] = sum(v["editor_nuevas"] is not None for v in vueltas)
        resumen["editor_nuevas_max_vuelta"] = max(v["editor_nuevas"] or 0 for v in resto)
    if volcado:
        volcado.close()
    texto = json.dumps({"resumen": resumen, "vueltas": vueltas}, ensure_ascii=False, indent=1) + "\n"
    if a.salida:
        Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
        Path(a.salida).write_text(texto, encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=1))
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
