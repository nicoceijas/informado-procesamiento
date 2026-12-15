"""Similitud aprendida (alternativa 3 de la investigación del 15/12/2026).

En lugar de sumar a mano «0,3 × texto completo + 0,7 × texto sin nombres», un clasificador chico aprende
cuánto vale cada señal para decidir si dos notas son la misma historia. Se entrena con:
  - las fichas de los casos (casos.json): las notas de un caso son la misma historia entre sí, y las
    «no_van» no lo son con ellas;
  - las respuestas guardadas del juez (editor_cache.json): cada respuesta dice si dos grupos de títulos
    son la misma historia; se lleva a pares de notas buscando los títulos en las notas congeladas.

Este módulo arma los rasgos de cada par y los datos de entrenamiento. Lo usan el agrupador (PARAMS
«similitud_aprendida») y el diagnóstico de esta carpeta.
"""
import gzip
import json
import re
from datetime import datetime
from pathlib import Path

import numpy as np

AQUI = Path(__file__).parent
RASGOS = ["completo", "comun", "nombres", "horas", "misma_seccion", "internacional_distinto", "mismo_diario",
          "alguna_otros"]


def normalizar_titulo(t):
    return re.sub(r"\s+", " ", (t or "").strip().lower())


def cargar_notas(carpeta=AQUI / "notas"):
    notas = {}
    for f in sorted(Path(carpeta).glob("*.json*")):
        crudo = gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes()
        notas.update(json.loads(crudo.decode("utf-8")))
    return notas


def pares_de_casos(casos, presentes):
    """[(id_a, id_b, etiqueta, caso)] de las fichas."""
    salida = []
    for c in casos:
        si = [i for i in c["notas"] if i in presentes]
        no = [i for i in c.get("no_van", []) if i in presentes]
        for k, a in enumerate(si):
            for b in si[k + 1:]:
                salida.append((a, b, 1, c["id"]))
            for b in no:
                salida.append((a, b, 0, c["id"]))
    return salida


def pares_del_juez(cache, notas, maximo_por_respuesta=30, rng=None):
    """[(id_a, id_b, etiqueta, clave)] de las respuestas del juez. Cada título se busca en las notas
    congeladas; si no se encuentra, ese título no suma pares."""
    rng = rng or np.random.default_rng(0)
    por_titulo = {}
    for i, n in notas.items():
        por_titulo.setdefault(normalizar_titulo(n["titulo"]), []).append(i)

    def ids(texto):
        salida = []
        for linea in (texto or "").splitlines():
            t = linea[2:] if linea.startswith("- ") else linea
            t = t.split(" — ")[0]
            salida += por_titulo.get(normalizar_titulo(t), [])[:1]
        return salida
    salida, vistos = [], set()
    for k, v in cache.items():
        if k.startswith("_") or v.get("mismo_asunto") is None or "a" not in v:
            continue
        a, b = ids(v["a"]), ids(v["b"])
        pares = [(x, y) for x in a for y in b if x != y]
        if len(pares) > maximo_por_respuesta:
            pares = [pares[j] for j in rng.choice(len(pares), maximo_por_respuesta, replace=False)]
        for x, y in pares:
            clave = tuple(sorted((x, y)))
            if clave in vistos:
                continue
            vistos.add(clave)
            salida.append((x, y, int(v["mismo_asunto"]), k))
    return salida


def matrices(notas_lista, todas_para_idf):
    """Vectores TF-IDF (completo, sin nombres, solo nombres) como en el agrupador."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from agrupador.agrupar import texto_comun, texto_nombres, texto_nota, tokens
    salida = {}
    for nombre, fn, min_df in (("completo", texto_nota, 2), ("comun", texto_comun, 2),
                               ("nombres", lambda n: texto_nombres(n) or "x", 1)):
        vec = TfidfVectorizer(analyzer=tokens, sublinear_tf=True, min_df=min_df, max_df=0.25)
        vec.fit([fn(n) for n in todas_para_idf])
        salida[nombre] = vec.transform([fn(n) for n in notas_lista]).tocsr()
    return salida


def rasgos_pares(A, B, M, notas_lista, pos):
    """Matriz de rasgos para los pares (A[k], B[k]) de posiciones en notas_lista."""
    A, B = np.asarray(A), np.asarray(B)
    cos = {}
    for nombre in ("completo", "comun", "nombres"):
        X = M[nombre]
        cos[nombre] = np.asarray(X[A].multiply(X[B]).sum(axis=1)).ravel()
    t = np.array([datetime.fromisoformat(n["fecha"]).timestamp() for n in notas_lista])
    tema = np.array([n.get("tema", "") for n in notas_lista])
    diario = np.array([n.get("diario", "") for n in notas_lista])
    inter = tema == "internacionales"
    otros = tema == "otros"
    return np.column_stack([
        cos["completo"], cos["comun"], cos["nombres"],
        np.clip(np.abs(t[A] - t[B]) / 3600 / 72, 0, 3),
        (tema[A] == tema[B]).astype(float),
        (inter[A] != inter[B]).astype(float),
        (diario[A] == diario[B]).astype(float),
        (otros[A] | otros[B]).astype(float),
    ])
