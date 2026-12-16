"""Diagnóstico de un caso (14/12): en qué pedazos quedó, qué tan parecidos son y qué dijo el editor.

Corre el agrupador en el mismo proceso, a la hora del caso, con las respuestas guardadas del editor
(sin llamar al modelo: lo que no está guardado queda como lo armaron las palabras).

Uso: PARAMS_EXTRA='{"editor":1,...}' EDITOR_CACHE=COPIA.json \
     python evaluacion/temas/diagnostico.py --config RUTA/config CASO_ID [CASO_ID ...]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(AQUI))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--notas", default=str(AQUI / "notas"))
    ap.add_argument("casos", nargs="+")
    a = ap.parse_args()
    os.environ["INFORMADO_CONFIG"] = str(Path(a.config).resolve())
    os.environ.pop("CF_CLAVE", None)
    casos = {c["id"]: c for c in json.loads((AQUI / "casos.json").read_text(encoding="utf-8"))["casos"]}
    from datetime import datetime
    import numpy as np
    from sklearn.preprocessing import normalize
    from agrupador import agrupar, editor
    import evaluar
    for cid in a.casos:
        caso = casos[cid]
        with tempfile.TemporaryDirectory() as tmp:
            actual, publicadas = evaluar.correr(a.notas, a.config, caso["ahora"], tmp)
            # Repetir en este proceso para tener los vectores.
            carpeta = Path(tmp) / "notas"
            agrupar.NOTAS, agrupar.SALIDA = carpeta, Path(tmp) / "s2"
            agrupar.SECCIONES = json.loads((Path(tmp) / "secciones.json").read_text(encoding="utf-8"))
            agrupar.main(datetime.fromisoformat(caso["ahora"]))
        notas = agrupar._NOTAS_SEMANA
        pos = {n["id"]: i for i, n in enumerate(notas)}
        tema_de = {n["id"]: t["id"] for t in actual["temas"] for n in t["notas"]}
        tema_de.update(actual.get("_copias", {}))
        titulos = {t["id"]: t for t in actual["temas"]}
        piezas = defaultdict(list)
        for i in caso["notas"]:
            if i in publicadas:
                piezas[tema_de.get(i, "—sin tema—")].append(i)
        print(f"\n######## {cid} ({caso['ahora']}): {len(piezas)} pedazos")
        cent = {}
        for tid, ids in sorted(piezas.items(), key=lambda x: -len(x[1])):
            t = titulos.get(tid)
            extra = f" · el tema tiene {t['n_notas']} notas, {len(t['diarios'])} diarios" if t else ""
            print(f"\n== {tid}: {len(ids)} notas del caso{extra}")
            for i in ids:
                n = notas[pos[i]] if i in pos else None
                print(f"   [{n['tema'] if n else '?'}|{n['diario'] if n else '?'}] {n['titulo'] if n else i}")
            if t:
                otras = [n for n in t["notas"] if n["id"] not in caso["notas"]]
                for n in otras[:4]:
                    print(f"   (+ ajena al caso) {n['titulo']}")
            if tid != "—sin tema—" and t:
                idx = [pos[n["id"]] for n in t["notas"] if n["id"] in pos]
                cent[tid] = normalize(np.asarray(agrupar._VECTORES[idx].mean(axis=0)))[0]
        ks = list(cent)
        if len(ks) > 1:
            print("\nSimilitud entre centros de los pedazos:")
            for x in range(len(ks)):
                for y in range(x + 1, len(ks)):
                    print(f"   {ks[x]} ~ {ks[y]}: {float(cent[ks[x]] @ cent[ks[y]]):.3f}")
        # Respuestas del editor que tocan notas del caso.
        tits = {notas[pos[i]]["titulo"] for i in caso["notas"] if i in pos}
        cache = editor._cargar_cache()
        print("\nRespuestas del editor que nombran notas del caso:")
        for k, v in cache.items():
            if k.startswith("_") or not isinstance(v, dict) or "a" not in v:
                continue
            ea = any(tt in v["a"] for tt in tits)
            eb = any(tt in v["b"] for tt in tits)
            if ea and eb:
                print(f"   {v['mismo_asunto']}: {v.get('motivo', '')}\n      A: {v['a'][:150]!r}\n      B: {v['b'][:150]!r}")


if __name__ == "__main__":
    main()
