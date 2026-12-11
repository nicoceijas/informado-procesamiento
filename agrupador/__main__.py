"""Corre el agrupador: notas con sección → temas, historias y avisos.

Uso:
  python -m agrupador --notas RUTA/datos/notas --config RUTA/config --salida RUTA/datos/temas [--ahora ISO] [--ids-anterior RUTA]

--ids-anterior RUTA/ids_anterior.json hace que los temas y las historias que siguen siendo los
mismos conserven el id de la corrida anterior (continuidad.py).

--ahora fija la hora de la corrida (por ejemplo, la de un actual.json ya publicado) para poder
repetir una corrida y compararla. Sin --ahora usa la hora actual, como en producción.
"""
import argparse
import os
from datetime import datetime
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(prog="python -m agrupador")
    ap.add_argument("--notas", required=True, help="carpeta con los archivos diarios de notas (datos/notas)")
    ap.add_argument("--config", required=True, help="carpeta con fuentes.yaml y temas.yaml")
    ap.add_argument("--salida", required=True, help="carpeta donde escribir actual.json y notas_semana.json")
    ap.add_argument("--ahora", help="hora fija de la corrida, en formato ISO con zona horaria")
    ap.add_argument("--ids-anterior", help="ids_anterior.json: ids de la corrida anterior, para que no cambien (continuidad.py)")
    ap.add_argument("--secciones", help="secciones.json del clasificador: reemplaza la sección guardada en cada nota (11/12)")
    a = ap.parse_args()

    # La configuración se lee al importar los módulos: hay que fijarla antes.
    os.environ["INFORMADO_CONFIG"] = str(Path(a.config).resolve())
    from agrupador import agrupar

    agrupar.NOTAS = Path(a.notas).resolve()
    agrupar.SALIDA = Path(a.salida).resolve()
    if a.ids_anterior and Path(a.ids_anterior).exists():
        import json
        agrupar.ANTERIOR = json.loads(Path(a.ids_anterior).read_text(encoding="utf-8"))
    if a.secciones:
        import json
        agrupar.SECCIONES = json.loads(Path(a.secciones).read_text(encoding="utf-8"))
    agrupar.main(datetime.fromisoformat(a.ahora) if a.ahora else None)


if __name__ == "__main__":
    main()
