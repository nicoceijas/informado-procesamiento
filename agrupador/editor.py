"""El editor (iteración 11, 13/12/2026; ARQUITECTURA.md, sección 6).

Las palabras arman los grupos. En los casos dudosos, un modelo de lenguaje decide como lo haría un
editor si dos grupos de notas cuentan el mismo asunto:
  - unir: dos grupos que se parecen pero quedaron separados (un asunto que evoluciona);
  - separar: una nota internacional dentro de un grupo de notas nacionales (Francia en la recesión).
Usa el mismo modelo que el titulador (Gemma 4 en Cloudflare Workers AI, variables CF_CUENTA y
CF_CLAVE). Cada respuesta se guarda en EDITOR_CACHE, así una pregunta se hace una sola vez. Con un
tope de preguntas por corrida (PARAMS «editor_max_llamadas»); sin clave o pasado el tope, el grupo
queda como lo armaron las palabras.
"""
import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

URL = "https://api.cloudflare.com/client/v4/accounts/{cuenta}/ai/v1/chat/completions"
MODELO = "@cf/google/gemma-4-26b-a4b-it"
SISTEMA = ("Sos editor de un diario argentino. Decidís si dos grupos de notas cuentan el MISMO ASUNTO. "
           "Mismo asunto: el mismo hecho o su desarrollo directo (antecedentes, repercusiones, la "
           "continuación de la misma historia). NO es el mismo asunto si solo comparten un protagonista "
           "(el Papa, Milei), un país, un tema general (la economía, el dólar) o una palabra. "
           "Respondé solo SI o NO.")

_cache = None
llamadas = 0
preguntas = 0


def _ruta_cache():
    return Path(os.environ.get("EDITOR_CACHE", ".cache_editor.json"))


def _cargar_cache():
    global _cache
    if _cache is None:
        r = _ruta_cache()
        _cache = json.loads(r.read_text(encoding="utf-8")) if r.exists() else {}
    return _cache


def guardar_cache():
    if _cache is not None:
        _ruta_cache().write_text(json.dumps(_cache, ensure_ascii=False), encoding="utf-8")


def describir(notas, maximo=4):
    """Hasta `maximo` notas, de diarios distintos y de las más nuevas."""
    vistas, salida = set(), []
    for n in sorted(notas, key=lambda n: -n["_t"]):
        if n["diario"] in vistas and len(vistas) < len({m["diario"] for m in notas}):
            continue
        vistas.add(n["diario"])
        bajada = (n.get("bajada") or "")[:180]
        salida.append(f"- {n['titulo']}" + (f" — {bajada}" if bajada else ""))
        if len(salida) >= maximo:
            break
    return "\n".join(salida)


def _preguntar_modelo(texto):
    cuenta, clave = os.environ.get("CF_CUENTA"), os.environ.get("CF_CLAVE")
    if not cuenta or not clave:
        return None
    cuerpo = {"model": MODELO, "temperature": 0, "max_tokens": 8,
              "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": texto}]}
    req = urllib.request.Request(URL.format(cuenta=cuenta), data=json.dumps(cuerpo).encode(),
                                 headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
        texto = resp["choices"][0]["message"]["content"].strip().upper()
        uso = resp.get("usage") or {}
        cache = _cargar_cache()
        cache["_tokens_entrada"] = cache.get("_tokens_entrada", 0) + uso.get("prompt_tokens", 0)
        cache["_tokens_salida"] = cache.get("_tokens_salida", 0) + uso.get("completion_tokens", 0)
    except Exception as e:
        print(f"editor: error del modelo: {e}", file=sys.stderr)
        return None
    return texto.startswith("SI") or texto.startswith("SÍ")


def mismo_asunto(notas_a, notas_b, maximo_llamadas):
    """True, False o None (sin respuesta: se deja como estaba)."""
    global llamadas, preguntas
    preguntas += 1
    a, b = describir(notas_a), describir(notas_b)
    clave = hashlib.sha1("\n||\n".join(sorted([a, b])).encode()).hexdigest()
    cache = _cargar_cache()
    if clave in cache:
        return cache[clave]
    # El tope vale para la corrida entera, aunque la evaluación lance un proceso por hora (13/12).
    total = cache.get("_llamadas", 0)
    if os.environ.get("EDITOR_SOLO_CONTAR") or total >= int(os.environ.get("EDITOR_TOPE_TOTAL", maximo_llamadas)):
        return None
    llamadas += 1
    cache["_llamadas"] = total + 1
    r = _preguntar_modelo(f"Grupo A:\n{a}\n\nGrupo B:\n{b}\n\n¿Cuentan el mismo asunto?")
    if r is not None:
        cache[clave] = r
    return r
