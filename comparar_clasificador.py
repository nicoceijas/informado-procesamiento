"""Sombra del clasificador: ¿da lo mismo que lo que guardó el recolector de Informado?

El recolector reclasifica en cada corrida las notas de los últimos 8 días (hoy y los 7 anteriores,
hora argentina) y guarda en cada una `seccion`, `tema` y `motivo`, y borra las que se excluyen. El
clasificador hace lo mismo por su cuenta. Esta comparación toma esa misma ventana y compara nota por
nota. Como el recolector ya borró las excluidas, ninguna nota guardada debería salir «descartada».

Las notas más viejas que la ventana no se comparan para el resultado (el recolector no las vuelve a
clasificar y pueden tener reglas viejas); se informan aparte.

Si la configuración de Informado cambió después de la recolección, todavía no hay con qué comparar:
queda «esperando».

Uso: python comparar_clasificador.py RUTA_A_INFORMADO secciones.json [--salida verificacion/clasificador.json]
"""
import argparse
import json
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

AR = timezone(timedelta(hours=-3))
VENTANA_DIAS = 7


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True).stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("informado")
    ap.add_argument("secciones")
    ap.add_argument("--salida", default="verificacion/clasificador.json")
    ap.add_argument("--datos", help="carpeta con notas/ y ultima_recoleccion.json (11/12, paso 3: datos/ de "
                    "informado-recolector); por defecto, datos/ de la carpeta de Informado")
    a = ap.parse_args()
    inf = Path(a.informado).resolve()
    sec = json.loads(Path(a.secciones).read_text(encoding="utf-8"))
    datos = Path(a.datos).resolve() if a.datos else inf / "datos"
    rec = json.loads((datos / "ultima_recoleccion.json").read_text(encoding="utf-8"))
    fin = datetime.fromisoformat(rec["fin"])
    hoy = fin.astimezone(AR).date()
    ventana = {(hoy - timedelta(days=i)).isoformat() for i in range(VENTANA_DIAS + 1)}

    resultado = {"verificado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "recoleccion_fin": rec["fin"], "informado_commit": git("rev-parse", "--short", "HEAD", cwd=inf),
                 "procesamiento_commit": git("rev-parse", "--short", "HEAD", cwd=Path(__file__).parent)}
    cambio_config = git("log", "-1", "--format=%cI", "--", "config", cwd=inf)
    if cambio_config and datetime.fromisoformat(cambio_config) > fin:
        resultado.update(estado="esperando", motivo="La configuración de Informado cambió después de la recolección.")
    else:
        iguales, distintas, descartadas, ejemplos = 0, 0, 0, []
        fuera_total = fuera_distintas = 0
        for f in sorted((datos / "notas").glob("*.json")):
            en_ventana = f.stem in ventana
            for nid, n in json.loads(f.read_text(encoding="utf-8")).items():
                guardado = {"seccion": n.get("seccion"), "tema": n.get("tema"), "motivo": n.get("motivo")}
                nuevo = (sec["notas"].get(f.stem, {}).get(nid)
                         or {"descartada": sec["descartadas"].get(f.stem, {}).get(nid, "no aparece")})
                igual = nuevo == guardado
                if not en_ventana:
                    fuera_total += 1
                    fuera_distintas += not igual
                    continue
                if igual:
                    iguales += 1
                    continue
                distintas += 1
                descartadas += "descartada" in nuevo
                if len(ejemplos) < 20:
                    ejemplos.append({"id": nid, "dia": f.stem, "diario": n.get("diario"), "titulo": n.get("titulo", "")[:120],
                                     "guardado": guardado, "clasificador": nuevo})
        resultado.update(estado="identico" if distintas == 0 else "distinto",
                         ventana={"desde": min(ventana), "hasta": max(ventana), "notas": iguales + distintas,
                                  "iguales": iguales, "distintas": distintas, "descartadas": descartadas},
                         fuera_de_ventana={"notas": fuera_total, "distintas": fuera_distintas},
                         ejemplos=ejemplos)
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    Path(a.salida).write_text(json.dumps(resultado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in resultado.items() if k != "ejemplos"}, ensure_ascii=False))
    if resultado["estado"] == "distinto":
        for e in resultado["ejemplos"][:5]:
            print(f"::warning::{e['diario']} {e['id']}: guardado {e['guardado']} / clasificador {e['clasificador']}")
        sys.exit(1)


if __name__ == "__main__":
    main()
