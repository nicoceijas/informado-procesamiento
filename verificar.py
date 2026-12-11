"""Verificación: ¿lo que publicó Informado es exactamente lo que da este agrupador?

Desde el 4/12, Informado corre este agrupador en cada recolección. La verificación toma las notas y
la configuración de una copia del repositorio de Informado, vuelve a correr el agrupador con la hora
de la última corrida publicada y compara byte a byte con el actual.json y el notas_semana.json
publicados. Así se comprueba que la app muestra lo que dice el código y que el agrupador da
siempre lo mismo con las mismas notas.

Si el agrupador cambió después de la última corrida de Informado, todavía no hay con qué comparar:
queda «esperando» hasta la corrida siguiente, sin dar error.

(Hasta el 4/12 comparaba el agrupador viejo de Informado con esta copia; dio idéntico desde el 3/12.)

Uso: python verificar.py RUTA_A_INFORMADO [--salida verificacion/ultima.json]
"""
import argparse
import filecmp
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ARCHIVOS = ("actual.json", "notas_semana.json")


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()


def secciones_de_la_corrida(publicado, aqui, tmp):
    """secciones.json de la corrida publicada (11/12): Informado no lo copia, así que se toma de la rama
    `publicado` de este repositorio, solo si es de la misma recolección que lo que muestra la app."""
    if (publicado / "secciones.json").exists():
        return publicado / "secciones.json"
    texto = subprocess.run(["git", "show", "origin/publicado:secciones.json"], cwd=aqui,
                           capture_output=True, text=True).stdout
    try:
        fin = json.loads((publicado / "origen.json").read_text(encoding="utf-8"))["recoleccion_fin"]
        if not texto or json.loads(texto).get("recoleccion_fin") != fin:
            return None
    except (OSError, ValueError, KeyError):
        return None
    ruta = Path(tmp) / "secciones_publicado.json"
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("informado")
    ap.add_argument("--salida", default="verificacion/ultima.json")
    ap.add_argument("--datos", help="carpeta con notas/ y ultima_recoleccion.json (11/12, paso 3: datos/ de "
                    "informado-recolector); por defecto, datos/ de la carpeta de Informado")
    a = ap.parse_args()
    inf = Path(a.informado).resolve()
    aqui = Path(__file__).resolve().parent

    publicado = inf / "datos" / "temas"
    datos = Path(a.datos).resolve() if a.datos else inf / "datos"
    generado = json.loads((publicado / "actual.json").read_text(encoding="utf-8"))["generado"]
    cambio_agrupador = git("log", "-1", "--format=%cI", "--", "agrupador", "requirements.txt", cwd=aqui)
    informe = {
        "verificado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "informado_commit": git("rev-parse", "--short", "HEAD", cwd=inf),
        "procesamiento_commit": git("rev-parse", "--short", "HEAD", cwd=aqui),
        "hora_de_la_corrida": generado,
        "ultimo_cambio_del_agrupador": cambio_agrupador,
    }

    if cambio_agrupador and datetime.fromisoformat(cambio_agrupador) > datetime.fromisoformat(generado):
        informe.update(estado="esperando", identico=None,
                       motivo="El agrupador cambió después de la última corrida de Informado.")
    else:
        with tempfile.TemporaryDirectory() as tmp:
            secciones = secciones_de_la_corrida(publicado, aqui, Path(tmp))
            r = subprocess.run([sys.executable, "-m", "agrupador", "--notas", str(datos / "notas"),
                                "--config", str(inf / "config"), "--salida", tmp, "--ahora", generado,
                                # 4/12: los ids que heredó esa corrida (continuidad.py), si los hay.
                                *(["--ids-anterior", str(publicado / "ids_anterior.json")]
                                  if (publicado / "ids_anterior.json").exists() else []),
                                # 11/12: las secciones que usó esa corrida (paso 2 de la mudanza), si las hay.
                                *(["--secciones", str(secciones)] if secciones else [])],
                               cwd=aqui, capture_output=True, text=True)
            if r.returncode != 0:
                sys.stderr.write(r.stdout + r.stderr)
                raise SystemExit("Falló el agrupador.")
            iguales = {f: filecmp.cmp(publicado / f, Path(tmp, f), shallow=False) for f in ARCHIVOS}
        informe.update(estado="idéntico" if all(iguales.values()) else "distinto",
                       identico=all(iguales.values()), archivos=iguales, salida=r.stdout.strip())

    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.salida).write_text(json.dumps(informe, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(informe, ensure_ascii=False, indent=1))
    if informe["estado"] == "distinto":
        raise SystemExit("Lo publicado por Informado NO coincide con lo que da el agrupador.")


if __name__ == "__main__":
    main()
