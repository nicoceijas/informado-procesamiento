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
VERSION = "v2"   # 13/12: con razonamiento apagado, respuesta en JSON y ejemplos
SISTEMA = """Sos editor de un diario argentino. Te paso dos grupos de notas y decidís si cuentan el MISMO ASUNTO.

Es el mismo asunto cuando hablan del mismo hecho o de su desarrollo directo:
- la previa y el resultado («Los árbitros de la final» y «River campeón»);
- el hecho y sus repercusiones, críticas o derivaciones («Se sancionó la reforma del BCRA» y «Redrado: la reforma del BCRA es la más importante»);
- distintas partes de la misma historia que sigue («Homenaje a Santucho en la UBA» y «La UBA suspendió el homenaje»).

NO es el mismo asunto cuando solo comparten:
- un protagonista con hechos distintos («El Papa condena ataques en Cisjordania» y «El Papa excomulga a obispos lefebvrianos»);
- un país o un tema general («Francia entró en recesión» y «Argentina entró en recesión»; dos notas distintas sobre el dólar);
- una palabra o un lugar.

Respondé solo con un objeto JSON: {"mismo_asunto": true o false, "motivo": "una frase corta"}"""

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
    # Como en el titulador (10/12): Gemma 4 razona antes de responder; sin apagarlo, gasta el límite
    # pensando y la respuesta llega vacía.
    cuerpo = {"model": MODELO, "temperature": 0, "max_completion_tokens": 300,
              "chat_template_kwargs": {"enable_thinking": False},
              "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": texto}]}
    req = urllib.request.Request(URL.format(cuenta=cuenta), data=json.dumps(cuerpo).encode(),
                                 headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
        texto = (resp["choices"][0]["message"].get("content") or "").strip()
        uso = resp.get("usage") or {}
        cache = _cargar_cache()
        cache["_tokens_entrada"] = cache.get("_tokens_entrada", 0) + uso.get("prompt_tokens", 0)
        cache["_tokens_salida"] = cache.get("_tokens_salida", 0) + uso.get("completion_tokens", 0)
    except Exception as e:
        print(f"editor: error del modelo: {e}", file=sys.stderr)
        return None
    i, j = texto.find("{"), texto.rfind("}")
    try:
        r = json.loads(texto[i:j + 1])
        return bool(r["mismo_asunto"]), str(r.get("motivo", ""))[:200]
    except Exception:
        print(f"editor: respuesta sin JSON: {texto[:120]!r}", file=sys.stderr)
        return None


def mismo_asunto(notas_a, notas_b, maximo_llamadas):
    """True, False o None (sin respuesta: se deja como estaba)."""
    global llamadas, preguntas
    preguntas += 1
    a, b = describir(notas_a), describir(notas_b)
    clave = VERSION + ":" + hashlib.sha1("\n||\n".join(sorted([a, b])).encode()).hexdigest()
    cache = _cargar_cache()
    if clave in cache:
        return cache[clave]["mismo_asunto"]
    # El tope vale para la corrida entera, aunque la evaluación lance un proceso por hora (13/12).
    total = cache.get("_llamadas", 0)
    if os.environ.get("EDITOR_SOLO_CONTAR") or total >= int(os.environ.get("EDITOR_TOPE_TOTAL", maximo_llamadas)):
        return None
    llamadas += 1
    cache["_llamadas"] = total + 1
    r = _preguntar_modelo(f"Grupo A:\n{a}\n\nGrupo B:\n{b}\n\n¿Cuentan el mismo asunto?")
    if r is None:
        return None
    cache[clave] = {"mismo_asunto": r[0], "motivo": r[1], "a": a[:300], "b": b[:300]}
    return r[0]
