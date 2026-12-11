"""Procesa una recolección de Informado y deja listo el JSON para publicar.

1. Lee las notas y la configuración de una copia del repositorio de Informado.
2. Si esa recolección ya se procesó (misma hora de fin), no hace nada.
3. Corre el agrupador con la hora de fin de la recolección como «ahora»: así el resultado depende
   solo de las notas, y cualquiera puede repetirlo.
4. Valida el resultado. Si no pasa, falla sin publicar: Informado sigue con el último JSON bueno.
5. Escribe actual.json, notas_semana.json y origen.json (de qué recolección salió) en la carpeta
   de salida, que el workflow publica en la rama `publicado`.

Ids estables (4/12): con --actual-anterior (el actual.json publicado antes), los temas y las historias
que siguen siendo los mismos conservan su id (agrupador/continuidad.py). Los ids que se usaron se
publican en ids_anterior.json, para que la verificación pueda repetir la corrida.

Uso: python procesar.py RUTA_A_INFORMADO CARPETA_SALIDA [--anterior RUTA_A_ORIGEN_ANTERIOR]
     [--actual-anterior RUTA_A_ACTUAL_ANTERIOR] [--forzar]
     [--disparo aviso|respaldo|manual]
Sale con código 0 y escribe «nada_nuevo» en CARPETA_SALIDA/estado si no había nada que hacer.
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def validar(actual):
    """Lo mínimo para que la app pueda mostrarlo. Devuelve la lista de problemas (vacía si está bien)."""
    problemas = []
    for clave in ("generado", "semana", "hoy", "historias", "temas", "secciones", "diarios"):
        if clave not in actual:
            problemas.append(f"falta «{clave}»")
    if not actual.get("temas"):
        problemas.append("no hay temas")
    if not actual.get("historias"):
        problemas.append("no hay historias")
    if not actual.get("semana", {}).get("propuestos"):
        problemas.append("la semana no tiene propuestos")
    ids = {h["id"] for h in actual.get("historias", [])}
    faltan = [i for i in actual.get("semana", {}).get("propuestos", []) if i not in ids]
    if faltan:
        problemas.append(f"propuestos que no están entre las historias: {faltan[:3]}")
    return problemas


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("informado")
    ap.add_argument("salida")
    ap.add_argument("--anterior", help="origen.json de la última publicación, para no repetir")
    ap.add_argument("--actual-anterior", help="actual.json de la última publicación, para mantener los ids")
    ap.add_argument("--forzar", action="store_true", help="procesar aunque ya se haya hecho")
    ap.add_argument("--datos", help="carpeta con notas/ y ultima_recoleccion.json (11/12, paso 3: datos/ de "
                    "informado-recolector); por defecto, datos/ de la carpeta de Informado")
    ap.add_argument("--disparo", default="manual",
                    help="qué lanzó esta corrida: aviso (de Informado), respaldo (revisión cada 30 min) o manual")
    a = ap.parse_args()
    inf, sal = Path(a.informado).resolve(), Path(a.salida).resolve()
    datos = Path(a.datos).resolve() if a.datos else inf / "datos"
    sal.mkdir(parents=True, exist_ok=True)
    aqui = Path(__file__).resolve().parent

    recoleccion = json.loads((datos / "ultima_recoleccion.json").read_text(encoding="utf-8"))
    fin = recoleccion["fin"]
    if a.anterior and Path(a.anterior).exists() and not a.forzar:
        previo = json.loads(Path(a.anterior).read_text(encoding="utf-8"))
        if previo.get("recoleccion_fin") == fin:
            (sal / "estado").write_text("nada_nuevo\n")
            print(f"La recolección de {fin} ya estaba procesada.")
            return

    extra = []
    if a.actual_anterior and Path(a.actual_anterior).exists():
        sys.path.insert(0, str(aqui))
        from agrupador.continuidad import ids_de
        try:
            ids = ids_de(json.loads(Path(a.actual_anterior).read_text(encoding="utf-8")))
            (sal / "ids_anterior.json").write_text(json.dumps(ids, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            extra = ["--ids-anterior", str(sal / "ids_anterior.json")]
        except (ValueError, KeyError, TypeError) as e:
            print(f"No se pudo leer el actual.json anterior ({e}): esta corrida no hereda ids.")
    # 11/12 (paso 2 de la mudanza): primero el clasificador de este repositorio pone la sección de cada
    # nota; el agrupador usa esa y no la que guardó el recolector. secciones.json se publica con el resto,
    # para que la verificación repita la corrida.
    r = subprocess.run([sys.executable, "-m", "clasificador", "--notas", str(datos / "notas"),
                        "--config", str(inf / "config"), "--recoleccion", str(datos / "ultima_recoleccion.json"),
                        "--salida", str(sal / "secciones.json")], cwd=aqui, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit("Falló el clasificador: no se publica nada.")
    r = subprocess.run([sys.executable, "-m", "agrupador", "--notas", str(datos / "notas"),
                        "--config", str(inf / "config"), "--salida", str(sal), "--ahora", fin,
                        "--secciones", str(sal / "secciones.json"), *extra],
                       cwd=aqui, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit("Falló el agrupador: no se publica nada.")

    actual = json.loads((sal / "actual.json").read_text(encoding="utf-8"))
    problemas = validar(actual)
    if problemas:
        raise SystemExit("El resultado no pasó la validación, no se publica: " + "; ".join(problemas))

    origen = {
        "procesado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "recoleccion_inicio": recoleccion["inicio"],
        "recoleccion_fin": fin,
        "informado_commit": git("rev-parse", "HEAD", cwd=inf),
        "recolector_commit": git("rev-parse", "HEAD", cwd=datos) if a.datos else None,   # 11/12, paso 3
        "procesamiento_commit": git("rev-parse", "HEAD", cwd=aqui),
        "estadisticas": actual.get("estadisticas"),
        "disparo": a.disparo,   # 4/12: para saber si el aviso de Informado llegó o actuó el respaldo
    }
    (sal / "origen.json").write_text(json.dumps(origen, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (sal / "estado").write_text("publicar\n")
    print(r.stdout.strip())
    print(json.dumps(origen, ensure_ascii=False))


if __name__ == "__main__":
    main()
