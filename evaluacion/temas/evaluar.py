"""Evaluación de los temas: composición y vigencia (ARQUITECTURA.md, sección 6; aprobado por Nico el 11/12).

Cada caso de casos.json describe un asunto real con notas guardadas y una hora («ahora»):
  - "notas": ids que tienen que quedar en un mismo tema (si quedan repartidas, el asunto está partido);
  - "no_van": ids que no tienen que estar en ese tema (notas ajenas);
  - "vigente": si a esa hora el tema tiene que estar vigente.
Para cada hora distinta se corren el clasificador y el agrupador con las notas publicadas hasta esa hora,
como en producción. Mientras el agrupador no marque la vigencia, «vigente» se mide como «el tema está
entre los temas de Hoy» (`hoy.temas` de actual.json), que es lo más parecido que hay hoy.

Objetivo (Nico, 11/12): 95 % de notas bien ubicadas, ningún asunto partido entre los 12 y ningún tema
vigente oculto; 95 % de temas bien clasificados en vigencia.

Uso: python evaluacion/temas/evaluar.py --config RUTA_DE_INFORMADO/config
         [--casos evaluacion/temas/casos.json] [--salida evaluacion/temas/resultados/AAAA-MM-DD.json]
"""
import argparse
import gzip
import json
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
GUARDAR = None


def correr(notas, config, ahora, tmp):
    """actual.json del agrupador con las notas publicadas hasta `ahora`, y los ids de esas notas."""
    hasta = datetime.fromisoformat(ahora)
    carpeta = Path(tmp) / "notas"
    carpeta.mkdir()
    # 13/12: las notas de la evaluación están congeladas en evaluacion/temas/notas/ (.json.gz), porque el
    # recolector borra las viejas y los casos se quedaban sin sus notas.
    for f in sorted(Path(notas).glob("*.json*")):
        crudo = gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes()
        dia = {k: n for k, n in json.loads(crudo.decode("utf-8")).items()
               if datetime.fromisoformat(n["fecha"]) <= hasta}
        if dia:
            (carpeta / f.name.replace(".gz", "")).write_text(json.dumps(dia, ensure_ascii=False), encoding="utf-8")
    secciones, salida = Path(tmp) / "secciones.json", Path(tmp) / "salida"
    for args in (["-m", "clasificador", "--notas", str(carpeta), "--config", str(config), "--salida", str(secciones)],
                 ["-m", "agrupador", "--notas", str(carpeta), "--config", str(config), "--salida", str(salida),
                  "--ahora", ahora, "--secciones", str(secciones)]):
        r = subprocess.run([sys.executable, *args], cwd=RAIZ, capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"Falló {args[1]} con ahora={ahora}:\n{r.stderr[-2000:]}")
        for linea in r.stderr.splitlines():
            if linea.startswith("editor:"):
                print(f"[{ahora[:16]}] {linea}", file=sys.stderr)
    publicadas, gemela = set(), {}
    for f in carpeta.glob("*.json"):
        for k, n in json.loads(f.read_text(encoding="utf-8")).items():
            publicadas.add(k)
            gemela.setdefault((n["diario"], n["titulo"].strip().lower()), []).append(k)
    actual = json.loads((salida / "actual.json").read_text(encoding="utf-8"))
    if GUARDAR:
        # 15/12: guarda los temas de cada hora (para elegir notas vecinas y diagnosticar sin volver a correr).
        Path(GUARDAR).mkdir(parents=True, exist_ok=True)
        (Path(GUARDAR) / (ahora[:16].replace(":", "") + ".json")).write_text(
            json.dumps({"temas": [{"id": t["id"], "notas": [n["id"] for n in t["notas"]]} for t in actual["temas"]],
                        "hoy": actual["hoy"]}, ensure_ascii=False), encoding="utf-8")
    # 12/12: el agrupador descarta las copias de una misma nota (mismo diario y título). Si una copia
    # quedó en un tema, las otras cuentan como ubicadas ahí.
    tema_de = {n["id"]: t["id"] for t in actual["temas"] for n in t["notas"]}
    copias = {}
    for ids in gemela.values():
        dentro = [i for i in ids if i in tema_de]
        for i in ids:
            if dentro and i not in tema_de:
                copias[i] = tema_de[dentro[0]]
    actual["_copias"] = copias
    return actual, publicadas


def evaluar_caso(caso, actual, publicadas):
    # Las notas de la ficha que todavía no se habían publicado a esa hora no cuentan (11/12).
    caso = {**caso, "notas": [i for i in caso["notas"] if i in publicadas],
            "no_van": [i for i in caso.get("no_van", []) if i in publicadas]}
    tema_de = {n["id"]: t["id"] for t in actual["temas"] for n in t["notas"]}
    tema_de.update(actual.get("_copias", {}))
    hoy = set(actual["hoy"]["temas"])
    if caso.get("nivel") == "historia":
        # 18/12: casos de historias (la unión de temas que muestra la app), no de temas.
        hist = {t: h["id"] for h in actual.get("historias", []) for t in h["temas"]}
        tema_de = {i: hist.get(t, t) for i, t in tema_de.items()}
        hoy = set(actual["hoy"].get("historias", []))
    presentes = [i for i in caso["notas"] if i in tema_de]
    cuenta = Counter(tema_de[i] for i in presentes)
    principal = cuenta.most_common(1)[0][0] if cuenta else None
    en_principal = [i for i in caso["notas"] if tema_de.get(i) == principal] if principal else []
    ajenas = [i for i in caso.get("no_van", []) if principal and tema_de.get(i) == principal]
    vigente = principal in hoy if principal else False
    esperado = caso.get("vigente")   # None: la vigencia de este caso no se evalúa
    total = len(caso["notas"]) + len(caso.get("no_van", []))
    bien = len(en_principal) + len(caso.get("no_van", [])) - len(ajenas)
    titulo = next((t["titulo"] for t in actual["temas"] if t["id"] == principal), None)
    return {
        "id": caso["id"], "ahora": caso["ahora"], "tema": principal, "titulo_del_tema": titulo,
        "partido_en": len(cuenta), "sin_tema": [i for i in caso["notas"] if i not in tema_de],
        "ajenas": ajenas, "notas_bien": bien, "notas_total": total,
        "composicion_ok": bool(principal) and len(cuenta) == 1 and not ajenas,
        "vigente_esperado": esperado, "vigente_obtenido": vigente,
        "vigencia_ok": None if esperado is None else vigente == esperado,
        "vigente_oculto": bool(esperado) and not vigente,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--notas", default=str(Path(__file__).parent / "notas"),
                    help="notas congeladas de la evaluación (por defecto, evaluacion/temas/notas)")
    ap.add_argument("--config", required=True)
    ap.add_argument("--casos", default=str(Path(__file__).parent / "casos.json"))
    ap.add_argument("--salida")
    ap.add_argument("--guardar", help="carpeta donde guardar los temas de cada hora")
    a = ap.parse_args()
    global GUARDAR
    GUARDAR = a.guardar
    casos = json.loads(Path(a.casos).read_text(encoding="utf-8"))["casos"]
    resultados = []
    for ahora in sorted({c["ahora"] for c in casos}):
        with tempfile.TemporaryDirectory() as tmp:
            actual, publicadas = correr(a.notas, a.config, ahora, tmp)
        resultados += [evaluar_caso(c, actual, publicadas) for c in casos if c["ahora"] == ahora]
    n = len(resultados)
    resumen = {
        "casos": n,
        "notas_bien_ubicadas_pct": round(100 * sum(r["notas_bien"] for r in resultados) / max(1, sum(r["notas_total"] for r in resultados)), 1),
        "composicion_ok_pct": round(100 * sum(r["composicion_ok"] for r in resultados) / max(1, n), 1),
        "asuntos_partidos": sum(r["partido_en"] > 1 for r in resultados),
        "vigencia_ok_pct": round(100 * sum(bool(r["vigencia_ok"]) for r in resultados if r["vigencia_ok"] is not None)
                                 / max(1, sum(r["vigencia_ok"] is not None for r in resultados)), 1),
        "vigentes_ocultos": sum(r["vigente_oculto"] for r in resultados),
    }
    salida = {"medido": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "procesamiento_commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ,
                                                     capture_output=True, text=True).stdout.strip(),
              "resumen": resumen, "resultados": resultados}
    texto = json.dumps(salida, ensure_ascii=False, indent=1) + "\n"
    if a.salida:
        Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
        Path(a.salida).write_text(texto, encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False, indent=1))
    for r in resultados:
        marcas = ("C✓" if r["composicion_ok"] else "C✗") + " " + ("V·" if r["vigencia_ok"] is None else "V✓" if r["vigencia_ok"] else "V✗")
        print(f"{marcas} {r['id']}: partido en {r['partido_en']}, ajenas {len(r['ajenas'])}, "
              f"sin tema {len(r['sin_tema'])}, vigente {r['vigente_obtenido']} (esperado {r['vigente_esperado']}) · {r['titulo_del_tema']}")


if __name__ == "__main__":
    main()
