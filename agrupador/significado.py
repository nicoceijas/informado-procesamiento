"""Similitud por significado (iteración 10, 12/12/2026; ARQUITECTURA.md, sección 6).

Cada nota (título y bajada) se traduce a un vector con un modelo multilingüe chico que corre en la
máquina de GitHub, sin costo ni cupo. Los vectores se guardan en una caché por id de nota
(variable SIGNIFICADO_CACHE), así cada nota se calcula una sola vez.
"""
import os
from pathlib import Path

import numpy as np

_modelo = None


def _cargar(nombre):
    global _modelo
    if _modelo is None:
        from sentence_transformers import SentenceTransformer
        _modelo = SentenceTransformer(nombre, device="cpu")
    return _modelo


def vectores(notas, nombre):
    cache_dir = Path(os.environ.get("SIGNIFICADO_CACHE", ".cache_significado"))
    cache_dir.mkdir(parents=True, exist_ok=True)
    archivo = cache_dir / (nombre.replace("/", "_") + ".npz")
    guardados = dict(np.load(archivo)) if archivo.exists() else {}
    faltan = [n for n in notas if n["id"] not in guardados]
    if faltan:
        prefijo = "query: " if "e5" in nombre else ""
        textos = [prefijo + n["titulo"] + ". " + (n.get("bajada") or "") for n in faltan]
        E = _cargar(nombre).encode(textos, batch_size=64, normalize_embeddings=True, show_progress_bar=False)
        for n, e in zip(faltan, E):
            guardados[n["id"]] = e.astype(np.float32)
        np.savez(archivo, **guardados)
    return np.vstack([guardados[n["id"]] for n in notas])
