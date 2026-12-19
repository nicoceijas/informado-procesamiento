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
VERSION = "v3"   # 13/12: «la misma historia» (criterio de Nico: un asunto incluye su desarrollo)
SISTEMA = """Sos editor de un diario argentino. Te paso dos grupos de notas. Decidí si son parte de la MISMA HISTORIA: lo que un lector vería como un solo tema de conversación, que va cambiando con el tiempo.

Son la misma historia (respondé true):
- la previa y el resultado: «Quién arbitra la final» y «Horario de la final» y «River campeón»; «Menem busca la reelección» y «Menem fue reelecto»;
- el hecho y sus repercusiones, críticas, análisis o derivaciones: «Se sancionó la reforma del BCRA» y «Redrado: la reforma del BCRA es la más importante»;
- distintos episodios de un mismo conflicto: «Homenaje a Santucho en la UBA», «La UBA suspendió el homenaje» y «Denuncian a las autoridades de la UBA».

NO son la misma historia (respondé false):
- el mismo protagonista en historias distintas: «El Papa condena ataques en Cisjordania» y «El Papa excomulga a obispos lefebvrianos»;
- el mismo tema general en países o casos distintos: «Francia entró en recesión» y «Argentina entró en recesión»;
- notas que solo comparten un tema amplio (el dólar, la economía, el fútbol) o una palabra.

Respondé solo con un objeto JSON: {"mismo_asunto": true o false, "motivo": "una frase corta"}"""

# 14/12 (iteración 14): los grupos los arma un sistema automático y a veces traen una nota que no
# corresponde; con la v3 el modelo rechazaba la unión por esa nota (el ICE, Santucho). Además, dos
# partidos distintos del mismo torneo no son la misma historia (el grupo de 78 notas de los cuartos).
SISTEMA_V4 = SISTEMA.replace(
    "- notas que solo comparten un tema amplio (el dólar, la economía, el fútbol) o una palabra.",
    "- dos partidos distintos del mismo torneo: «River le ganó a Lanús» y «Central le ganó a Gimnasia»;\n"
    "- notas que solo comparten un tema amplio (el dólar, la economía, el fútbol) o una palabra.").replace(
    "Respondé solo con un objeto JSON:",
    "Los grupos los armó un sistema automático y pueden traer alguna nota que no corresponde: juzgá por la "
    "historia principal de cada grupo, no por una nota suelta. Si un grupo es una sola nota, decidí si esa "
    "nota es parte de la historia del otro grupo.\n\nRespondé solo con un objeto JSON:")
SISTEMAS = {"v3": SISTEMA, "v4": SISTEMA_V4}

_cache = None
llamadas = 0
preguntas = 0
nuevas = 0     # preguntas que no estaban guardadas (14/12)
CLAVE = "descripcion"   # «ancla»: la respuesta se guarda por el par de notas más viejas de cada grupo (14/12)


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


def describir(notas, maximo=4, centrales=None):
    """Hasta `maximo` notas, de diarios distintos y de las más nuevas.

    v4 (14/12): con `centrales`, primero las notas más representativas del grupo (las más parecidas a
    su centro) y después las más nuevas. Con solo las nuevas, el grupo de la Carta Orgánica se veía como
    «el acto de Milei en el BCRA» y el modelo no le juntaba la declaración de Redrado."""
    vistas, salida = set(), []
    if centrales:
        maximo += 1
        for n in centrales:
            vistas.add(n["diario"])
            bajada = (n.get("bajada") or "")[:180]
            salida.append(f"- {n['titulo']}" + (f" — {bajada}" if bajada else ""))
        notas = [n for n in notas if n not in centrales]
    for n in sorted(notas, key=lambda n: -n["_t"]):
        if n["diario"] in vistas and len(vistas) < len({m["diario"] for m in notas}):
            continue
        vistas.add(n["diario"])
        bajada = (n.get("bajada") or "")[:180]
        salida.append(f"- {n['titulo']}" + (f" — {bajada}" if bajada else ""))
        if len(salida) >= maximo:
            break
    return "\n".join(salida)


def _llamar(sistema, texto, max_tokens):
    """El texto de la respuesta del modelo, o None."""
    cuenta, clave = os.environ.get("CF_CUENTA"), os.environ.get("CF_CLAVE")
    if not cuenta or not clave:
        return None
    cuerpo = {"model": MODELO, "temperature": 0, "max_completion_tokens": max_tokens,
              "chat_template_kwargs": {"enable_thinking": False},
              "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": texto}]}
    req = urllib.request.Request(URL.format(cuenta=cuenta), data=json.dumps(cuerpo).encode(),
                                 headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            resp = json.loads(r.read())
        uso = resp.get("usage") or {}
        cache = _cargar_cache()
        cache["_tokens_entrada"] = cache.get("_tokens_entrada", 0) + uso.get("prompt_tokens", 0)
        cache["_tokens_salida"] = cache.get("_tokens_salida", 0) + uso.get("completion_tokens", 0)
        # 15/12: Cloudflare devuelve en cada respuesta las neuronas que gastó (9,09 por 1.000 tokens de
        # entrada, 4,55 si están en caché, y 27,27 por 1.000 de salida). Se guardan para medir sin estimar.
        cache["_neuronas"] = round(cache.get("_neuronas", 0) + float(uso.get("neurons") or 0), 2)
        return (resp["choices"][0]["message"].get("content") or "").strip()
    except Exception as e:
        print(f"editor: error del modelo: {e}", file=sys.stderr)
        return None


def _preguntar_modelo(texto):
    cuenta, clave = os.environ.get("CF_CUENTA"), os.environ.get("CF_CLAVE")
    if not cuenta or not clave:
        return None
    # Como en el titulador (10/12): Gemma 4 razona antes de responder; sin apagarlo, gasta el límite
    # pensando y la respuesta llega vacía.
    cuerpo = {"model": MODELO, "temperature": 0, "max_completion_tokens": 300,
              "chat_template_kwargs": {"enable_thinking": False},
              "messages": [{"role": "system", "content": SISTEMAS[VERSION]}, {"role": "user", "content": texto}]}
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
        # 15/12: Cloudflare devuelve en cada respuesta las neuronas que gastó (9,09 por 1.000 tokens de
        # entrada, 4,55 si están en caché, y 27,27 por 1.000 de salida). Se guardan para medir sin estimar.
        cache["_neuronas"] = round(cache.get("_neuronas", 0) + float(uso.get("neurons") or 0), 2)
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


def mismo_asunto(notas_a, notas_b, maximo_llamadas, centrales_a=None, centrales_b=None):
    """True, False o None (sin respuesta: se deja como estaba)."""
    global llamadas, preguntas
    preguntas += 1
    a, b = describir(notas_a, centrales=centrales_a), describir(notas_b, centrales=centrales_b)
    clave = VERSION + ":" + hashlib.sha1("\n||\n".join(sorted([a, b])).encode()).hexdigest()
    if CLAVE == "ancla":
        # 14/12: la respuesta vale para el par de grupos mientras no cambie su nota más vieja (su
        # «ancla»), aunque sumen notas nuevas. Con la clave por descripción, cada nota nueva de un grupo
        # rehace sus preguntas: casi 6.000 por día en producción.
        anc = sorted(min(g, key=lambda n: (n["_t"], n["id"]))["id"] for g in (notas_a, notas_b))
        clave = VERSION + ":ancla:" + "|".join(anc) + ("|1" if len(notas_a) == 1 or len(notas_b) == 1 else "")
    cache = _cargar_cache()
    if clave in cache:
        return cache[clave]["mismo_asunto"]
    global nuevas
    nuevas += 1
    if os.environ.get("EDITOR_SOLO_CONTAR"):
        # 14/12: para medir las vueltas incrementales, la pregunta queda anotada como hecha (sin
        # respuesta: el grupo queda como lo armaron las palabras) y no se cuenta en la vuelta siguiente.
        # Usar con una copia de EDITOR_CACHE.
        cache[clave] = {"mismo_asunto": None, "contada": True}
        return None
    # El tope vale para la corrida entera, aunque la evaluación lance un proceso por hora (13/12).
    total = cache.get("_llamadas", 0)
    if total >= int(os.environ.get("EDITOR_TOPE_TOTAL", maximo_llamadas)):
        return None
    llamadas += 1
    cache["_llamadas"] = total + 1
    r = _preguntar_modelo(f"Grupo A:\n{a}\n\nGrupo B:\n{b}\n\n¿Cuentan el mismo asunto?")
    if r is None:
        return None
    cache[clave] = {"mismo_asunto": r[0], "motivo": r[1], "a": a[:300], "b": b[:300]}
    return r[0]


SISTEMA_COMPOSICION = """Sos editor de un diario argentino. Un sistema automático juntó estas notas en un mismo tema, pero puede haber mezclado asuntos distintos. Ordenalas por ASUNTO.

Es el mismo asunto cuando hablan del mismo hecho o de su desarrollo directo: la previa y el resultado, el hecho y sus repercusiones, críticas o derivaciones, distintas partes de la misma historia que sigue.
NO es el mismo asunto cuando solo comparten un protagonista con hechos distintos, un país, un tema general (la economía, el dólar) o una palabra.

Respondé solo con un objeto JSON: {"grupos": [[números de las notas del asunto principal], [números de otro asunto], ...]}. Cada número va en un solo grupo."""


def componer(notas, maximo_llamadas, maximo_notas=15):
    """Iteración 12 (13/12): el editor ordena por asunto las notas de un grupo mezclado.
    Devuelve una lista de listas de posiciones (la primera, el asunto principal) o None."""
    global llamadas, preguntas
    preguntas += 1
    elegidas = sorted(notas, key=lambda n: -n["_t"])[:maximo_notas]
    lista = "\n".join(f"{k + 1}. {n['titulo']}" + (f" — {(n.get('bajada') or '')[:150]}" if n.get("bajada") else "")
                      for k, n in enumerate(elegidas))
    clave = VERSION + ":c:" + hashlib.sha1(lista.encode()).hexdigest()
    cache = _cargar_cache()
    if clave in cache:
        r = cache[clave]["grupos"]
    else:
        total = cache.get("_llamadas", 0)
        if os.environ.get("EDITOR_SOLO_CONTAR") or total >= int(os.environ.get("EDITOR_TOPE_TOTAL", maximo_llamadas)):
            return None
        llamadas += 1
        cache["_llamadas"] = total + 1
        texto = _llamar(SISTEMA_COMPOSICION, lista, 400)
        if texto is None:
            return None
        try:
            i, j = texto.find("{"), texto.rfind("}")
            r = [[int(x) for x in g] for g in json.loads(texto[i:j + 1])["grupos"] if g]
        except Exception:
            print(f"editor: composición sin JSON: {texto[:120]!r}", file=sys.stderr)
            return None
        cache[clave] = {"grupos": r, "notas": lista[:1500]}
    ids = {id(n): k for k, n in enumerate(notas)}
    salida, vistos = [], set()
    for g in r:
        pos = [ids[id(elegidas[x - 1])] for x in g if 1 <= x <= len(elegidas) and x not in vistos]
        vistos.update(g)
        if pos:
            salida.append(pos)
    if not salida:
        return None
    # Las notas que no se le mostraron al modelo (más de `maximo_notas`) quedan en el asunto principal.
    mostradas = {p for g in salida for p in g}
    salida[0].extend(k for k in range(len(notas)) if k not in mostradas)
    return salida


# ---------------------------------------------------------------------------------------------------
# Iteración 15 (14/12): el editor en GitHub Models y las preguntas en lotes.
#
# GitHub Models se llama desde GitHub Actions con el token del propio workflow (permiso «models: read»),
# sin claves nuevas. Su cupo gratis se cuenta en pedidos por día (unos 150 por modelo en los modelos de
# nivel bajo), así que cada pedido lleva un lote de pares. Las respuestas se guardan con una clave que
# incluye el proveedor y el modelo, para no mezclarlas con las de Gemma.
URL_GITHUB = "https://models.github.ai/inference/chat/completions"
URL_GOOGLE = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"   # 17/12
MODELO_GOOGLE = "gemma-4-26b-a4b-it"
URL_GROQ = "https://api.groq.com/openai/v1/chat/completions"   # 17/12
# 17/12: la API de Groq rechaza el identificador por defecto de Python («Python-urllib», error 1010).
AGENTE = "informado-agrupador/1.0 (+https://github.com/nicoceijas/informado-procesamiento)"
MODELO_GROQ = "qwen/qwen3.8-27b"


def modelo_groq():
    return os.environ.get("GROQ_MODELO", MODELO_GROQ)
SISTEMA_LOTE = SISTEMA_V4.replace(
    "Te paso dos grupos de notas. Decidí si son parte de la MISMA HISTORIA",
    "Te paso varios pares de grupos de notas, numerados. Para cada par, decidí si los dos grupos son parte "
    "de la MISMA HISTORIA").replace(
    'Respondé solo con un objeto JSON: {"mismo_asunto": true o false, "motivo": "una frase corta"}',
    'Respondé solo con un objeto JSON, con una respuesta por par y en el mismo orden: '
    '{"respuestas": [{"par": 1, "mismo_asunto": true o false, "motivo": "una frase corta"}, ...]}')
pedidos = 0


def proveedor():
    return os.environ.get("EDITOR_PROVEEDOR", "cloudflare")


def _clave_lote(a, b):
    modelo = os.environ.get("EDITOR_MODELO", MODELO) if proveedor() == "github" else MODELO
    if proveedor() == "google":
        modelo = os.environ.get("GEMINI_MODELO", MODELO_GOOGLE)
    if proveedor() == "groq":
        modelo = modelo_groq()
    return f"{proveedor()}:{modelo}:{VERSION}:" + hashlib.sha1("\n||\n".join(sorted([a, b])).encode()).hexdigest()


def _pedir_lote(texto, n):
    """Lista de n respuestas (True/False/None) para un lote, o None si el pedido falló."""
    import time
    global pedidos
    cache = _cargar_cache()
    tope = int(os.environ.get("EDITOR_TOPE_PEDIDOS", "0") or 0)
    if tope and cache.get("_pedidos", 0) >= tope:
        return None
    if proveedor() == "github":
        url, clave = URL_GITHUB, os.environ.get("GITHUB_TOKEN")
        modelo = os.environ.get("EDITOR_MODELO", "openai/gpt-4.1-mini")
        cuerpo = {"model": modelo, "temperature": 0, "max_tokens": 120 + 60 * n}
        headers = {"Authorization": f"Bearer {clave}", "Content-Type": "application/json",
                   "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    else:
        url, clave = URL.format(cuenta=os.environ.get("CF_CUENTA")), os.environ.get("CF_CLAVE")
        cuerpo = {"model": MODELO, "temperature": 0, "max_completion_tokens": 120 + 60 * n,
                  "chat_template_kwargs": {"enable_thinking": False}}
        headers = {"Authorization": f"Bearer {clave}", "Content-Type": "application/json"}
    if not clave:
        return None
    cuerpo["messages"] = [{"role": "system", "content": SISTEMA_LOTE}, {"role": "user", "content": texto}]
    for intento in range(2):
        cache["_pedidos"] = cache.get("_pedidos", 0) + 1
        pedidos += 1
        try:
            req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(), headers=headers)
            with urllib.request.urlopen(req, timeout=120) as r:
                resp = json.loads(r.read())
            uso = resp.get("usage") or {}
            cache["_tokens_entrada"] = cache.get("_tokens_entrada", 0) + uso.get("prompt_tokens", 0)
            cache["_tokens_salida"] = cache.get("_tokens_salida", 0) + uso.get("completion_tokens", 0)
            # 15/12: Cloudflare devuelve en cada respuesta las neuronas que gastó (9,09 por 1.000 tokens de
            # entrada, 4,55 si están en caché, y 27,27 por 1.000 de salida). Se guardan para medir sin estimar.
            cache["_neuronas"] = round(cache.get("_neuronas", 0) + float(uso.get("neurons") or 0), 2)
            salida = (resp["choices"][0]["message"].get("content") or "").strip()
            break
        except urllib.error.HTTPError as e:
            cuerpo_error = e.read().decode(errors="replace")[:300]
            print(f"editor: error del modelo: HTTP {e.code}: {cuerpo_error}", file=sys.stderr)
            # 15 pedidos por minuto: ante un 429 por minuto se espera y se reintenta una vez. Si el
            # cupo del día se agotó, el reintento también falla y se corta.
            if e.code == 429 and intento == 0:
                time.sleep(65)
                continue
            return None
        except Exception as e:
            print(f"editor: error del modelo: {e}", file=sys.stderr)
            return None
    else:
        return None
    # Pausa entre pedidos para no pasar los 15 por minuto de GitHub Models.
    time.sleep(float(os.environ.get("EDITOR_PAUSA", "4.5")))
    i, j = salida.find("{"), salida.rfind("}")
    try:
        lista = json.loads(salida[i:j + 1])["respuestas"]
    except Exception:
        print(f"editor: respuesta sin JSON: {salida[:160]!r}", file=sys.stderr)
        return None
    res = [None] * n
    for k, r in enumerate(lista):
        p = int(r.get("par", k + 1)) - 1
        if 0 <= p < n and isinstance(r.get("mismo_asunto"), bool):
            res[p] = (r["mismo_asunto"], str(r.get("motivo", ""))[:200])
    return res


def decidir_lote(pares, tamano=10):
    """pares: lista de (notas_a, notas_b, centrales_a, centrales_b). Devuelve True/False/None por par.

    Lo que ya está guardado no se pregunta. Lo demás se pregunta de a `tamano` pares por pedido."""
    global preguntas, nuevas
    cache = _cargar_cache()
    textos = [(describir(a, centrales=ca), describir(b, centrales=cb)) for a, b, ca, cb in pares]
    claves = [_clave_lote(a, b) for a, b in textos]
    res = [None] * len(pares)
    faltan = []
    for k, c in enumerate(claves):
        preguntas += 1
        if c in cache:
            res[k] = cache[c]["mismo_asunto"]
        elif k not in faltan and c not in [claves[x] for x in faltan]:
            faltan.append(k)
    nuevas += len(faltan)
    if os.environ.get("EDITOR_SOLO_CONTAR"):
        for k in faltan:
            cache[claves[k]] = {"mismo_asunto": None, "contada": True}
        global pedidos
        pedidos += -(-len(faltan) // tamano)
        return [cache[c]["mismo_asunto"] for c in claves]
    for i in range(0, len(faltan), tamano):
        grupo = faltan[i:i + tamano]
        texto = "\n\n".join(f"PAR {n + 1}\nGrupo A:\n{textos[k][0]}\nGrupo B:\n{textos[k][1]}"
                            for n, k in enumerate(grupo))
        r = _pedir_lote(texto, len(grupo))
        if r is None:
            continue
        for k, x in zip(grupo, r):
            if x is not None:
                cache[claves[k]] = {"mismo_asunto": x[0], "motivo": x[1], "a": textos[k][0][:300], "b": textos[k][1][:300]}
    return [cache[c]["mismo_asunto"] if c in cache else None for c in claves]


# ---------------------------------------------------------------------------------------------------
# Iteración 16 (15/12): pedido corto, para gastar menos neuronas (pedido de Nico).
# En la v4, de las 9,6 neuronas de una pregunta, las instrucciones se llevan el 39 %, las bajadas el 26 %,
# los títulos el 18 % y la respuesta con su motivo el 15 %. La versión corta manda solo hasta 3 títulos
# por grupo, sin repetidos ni bajadas, las instrucciones una vez por lote y una letra por par.
SISTEMA_CORTO = """Sos editor de un diario argentino. Te paso pares de grupos de títulos, numerados. Para cada par decidí si los dos grupos cuentan la MISMA HISTORIA: un solo tema de conversación que va cambiando con el tiempo.
Sí: la previa y el resultado; el hecho y sus repercusiones, críticas o análisis; episodios del mismo conflicto. Ejemplos: «Se sancionó la reforma del BCRA» y «Redrado: la reforma del BCRA es la más importante»; «Quién arbitra la final» y «River campeón».
No: el mismo protagonista en hechos distintos («El Papa condena ataques en Cisjordania» y «El Papa excomulga a los lefebvrianos»); el mismo hecho en otro país («Francia entró en recesión» y «Argentina entró en recesión»); dos partidos distintos; solo un tema amplio o una palabra en común.
Un grupo puede traer un título ajeno: juzgá por lo principal.
Respondé solo una línea con el número de cada par y S o N, así: 1S 2N 3S"""


def _palabras(t):
    import re
    return {w for w in re.findall(r"\w+", t.lower()) if len(w) > 3}


def describir_corto(notas, centrales=None, maximo=3):
    """Hasta 3 títulos: primero los representativos, después los más nuevos; sin bajadas y sin los que
    repiten casi las mismas palabras que otro ya elegido."""
    elegidos = []
    for n in list(centrales or []) + sorted(notas, key=lambda n: -n["_t"]):
        p = _palabras(n["titulo"])
        if any(len(p & q) / max(1, len(p | q)) >= 0.5 for q in (_palabras(t) for t in elegidos)):
            continue
        if n["titulo"] not in elegidos:
            elegidos.append(n["titulo"])
        if len(elegidos) >= maximo:
            break
    return "\n".join(f"- {t}" for t in elegidos)


# ---------------------------------------------------------------------------------------------------
# Prueba 1 del 18/12 (núcleo): memoria del juez por notas. La clave de cada par sale de los títulos que se
# le muestran al juez, y entre ellos están los más nuevos del grupo: con cada nota nueva, la clave cambia y
# se vuelve a preguntar lo mismo (el 18/12, unas 817 de 1.868 respuestas de producción repetían un par).
# Con EDITOR_REUSO=θ (por ejemplo 0.5), cada respuesta guarda los ids de las notas de los dos grupos, y una
# pregunta nueva usa una respuesta guardada si sus dos grupos se parecen a los de esa respuesta en al menos
# θ (Jaccard por ids de notas). Apagado por defecto.
reusadas = 0
_indice = None


def _ids(notas):
    return sorted({n.get("id") for n in notas if n.get("id")})


def _jac(a, b):
    a, b = set(a), set(b)
    return len(a & b) / max(1, len(a | b))


def _buscar_reuso(cache, ia, ib, umbral):
    """La clave de una respuesta guardada para dos grupos casi iguales a ia e ib, o None."""
    global _indice
    if _indice is None:
        _indice = {}
        for k, v in cache.items():
            if isinstance(v, dict) and v.get("ia"):
                for i in v["ia"] + v["ib"]:
                    _indice.setdefault(i, set()).add(k)
    candidatas = set()
    for i in ia:
        candidatas |= _indice.get(i, set())
    mejor, puntaje = None, 0
    for k in candidatas:
        v = cache.get(k) or {}
        for x, y in ((v.get("ia"), v.get("ib")), (v.get("ib"), v.get("ia"))):
            if not x:
                continue
            ja, jb = _jac(ia, x), _jac(ib, y)
            if ja >= umbral and jb >= umbral and ja + jb > puntaje:
                mejor, puntaje = k, ja + jb
    return mejor


def _anotar_ids(cache, clave, ia, ib):
    global _indice
    cache[clave]["ia"], cache[clave]["ib"] = ia, ib
    if _indice is not None:
        for i in ia + ib:
            _indice.setdefault(i, set()).add(clave)



def _medir_reuso(cache, claves, ids):
    """19/12, prueba de la memoria reusada (solo para medir, no cambia respuestas).
    EDITOR_ANOTAR_IDS=1: anota los ids de notas en las respuestas guardadas que no los tienen.
    EDITOR_REUSO_MEDIR=ruta: para cada pregunta que ya tiene respuesta, busca la mejor respuesta guardada de
    OTRA pregunta parecida por notas y anota en la ruta (una línea JSON) los dos parecidos y si coinciden."""
    global _indice
    ruta = os.environ.get("EDITOR_REUSO_MEDIR")
    for c, (ia, ib) in zip(claves, ids):
        v = cache.get(c)
        if not isinstance(v, dict) or v.get("mismo_asunto") is None or v.get("contada"):
            continue
        if os.environ.get("EDITOR_ANOTAR_IDS") and not v.get("ia"):
            v["ia"], v["ib"] = ia, ib
            _indice = None
        if ruta:
            if _indice is None:
                _buscar_reuso(cache, [], [], 2)   # arma el índice
            mejor = None
            for k in set().union(*[_indice.get(i, set()) for i in ia]) if ia else set():
                if k == c:
                    continue
                w = cache.get(k) or {}
                if w.get("mismo_asunto") is None or not w.get("ia"):
                    continue
                for x, y in ((w["ia"], w["ib"]), (w["ib"], w["ia"])):
                    ja, jb = _jac(ia, x), _jac(ib, y)
                    if mejor is None or min(ja, jb) > mejor[0]:
                        mejor = (min(ja, jb), w["mismo_asunto"])
            if mejor and mejor[0] > 0:
                with open(ruta, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"jac": round(mejor[0], 3), "igual": mejor[1] == v["mismo_asunto"],
                                        "nueva": v["mismo_asunto"]}) + "\n")


def decidir_lote_corto(pares, tamano=10):
    """Como decidir_lote, con el pedido corto y una letra por par."""
    import re, time
    global preguntas, nuevas, pedidos
    cache = _cargar_cache()
    global reusadas
    textos = [(describir_corto(a, ca), describir_corto(b, cb)) for a, b, ca, cb in pares]
    claves = ["corto:" + _clave_lote(a, b) for a, b in textos]
    umbral = float(os.environ.get("EDITOR_REUSO", "0") or 0)
    ids = [(_ids(a), _ids(b)) for a, b, _, _ in pares] if umbral else None
    if os.environ.get("EDITOR_ANOTAR_IDS") or os.environ.get("EDITOR_REUSO_MEDIR"):
        _medir_reuso(cache, claves, [(_ids(a), _ids(b)) for a, b, _, _ in pares])
    if umbral and os.environ.get("EDITOR_REUSO_FORZAR"):
        # 19/12, solo para medir: usa la respuesta de OTRA pregunta parecida aunque esta ya tenga la suya,
        # para ver qué pasaría en los casos si el juez no la hubiera contestado.
        forzadas = {}
        for k, c in enumerate(claves):
            v = cache.get(c)
            if isinstance(v, dict) and v.get("ia"):
                guardada = cache.pop(c)
                previa = _buscar_reuso(cache, ids[k][0], ids[k][1], umbral)
                cache[c] = guardada
                if previa and previa != c:
                    forzadas[c] = cache[previa]["mismo_asunto"]
        reusadas += len(forzadas)
        return [forzadas.get(c, (cache.get(c) or {}).get("mismo_asunto")) for c in claves]
    faltan = []
    for k, c in enumerate(claves):
        preguntas += 1
        if c not in cache and umbral:
            previa = _buscar_reuso(cache, ids[k][0], ids[k][1], umbral)
            if previa:
                cache[c] = {"mismo_asunto": cache[previa]["mismo_asunto"], "reusada": previa}
                if cache[previa].get("contada"):
                    cache[c]["contada"] = True
                reusadas += 1
                continue
        if c not in cache and c not in [claves[x] for x in faltan]:
            faltan.append(k)
    nuevas += len(faltan)
    if os.environ.get("EDITOR_SOLO_CONTAR"):
        for k in faltan:
            cache[claves[k]] = {"mismo_asunto": None, "contada": True}
            if umbral:
                _anotar_ids(cache, claves[k], *ids[k])
        pedidos += -(-len(faltan) // tamano)
        return [cache[c]["mismo_asunto"] for c in claves]
    google = proveedor() == "google"
    groq = proveedor() == "groq"
    if groq:
        # 17/12: Groq (cupo gratis: 100 pedidos y 200.000 tokens por día por modelo, 8.000 tokens por minuto).
        url, clave, cuenta = URL_GROQ, os.environ.get("GROQ_API_KEY"), "groq"
    elif google:
        # 17/12: el mismo Gemma 4 26B en la API de Gemini (Google AI Studio, cupo gratis aparte del de
        # Cloudflare). Usa los nombres estándar de la API y no acepta los de la plantilla.
        url, clave = URL_GOOGLE, os.environ.get("GEMINI_API_KEY")
        cuenta = "google"
    else:
        cuenta, clave = os.environ.get("CF_CUENTA"), os.environ.get("CF_CLAVE")
        url = URL.format(cuenta=cuenta)
    tope = int(os.environ.get("EDITOR_TOPE_PEDIDOS", "0") or 0)
    for i in range(0, len(faltan), tamano):
        if not cuenta or not clave or (tope and cache.get("_pedidos", 0) >= tope):
            break
        grupo = faltan[i:i + tamano]
        texto = "\n\n".join(f"{n + 1}.\nA:\n{textos[k][0]}\nB:\n{textos[k][1]}" for n, k in enumerate(grupo))
        cuerpo = {"model": MODELO, "temperature": 0, "max_completion_tokens": 8 * len(grupo) + 20,
                  "chat_template_kwargs": {"enable_thinking": False},
                  "messages": [{"role": "system", "content": SISTEMA_CORTO}, {"role": "user", "content": texto}]}
        if google:
            cuerpo["model"] = os.environ.get("GEMINI_MODELO", MODELO_GOOGLE)
            cuerpo.pop("chat_template_kwargs")
            cuerpo["max_tokens"] = cuerpo.pop("max_completion_tokens")
        if groq:
            cuerpo["model"] = modelo_groq()
            cuerpo.pop("chat_template_kwargs")
            if "gpt-oss" in cuerpo["model"]:
                # gpt-oss no se puede apagar: razona poco y no devuelve el razonamiento (los tokens igual cuentan)
                cuerpo.update({"reasoning_effort": "low", "include_reasoning": False, "max_completion_tokens": 1500})
            else:
                cuerpo["reasoning_effort"] = "none"
        cache["_pedidos"] = cache.get("_pedidos", 0) + 1
        pedidos += 1
        resp = None
        for intento in range(5 if (google or groq) else 1):
            try:
                req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(),
                                             headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json",
                                                      "User-Agent": AGENTE})
                with urllib.request.urlopen(req, timeout=120) as r:
                    resp = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                print(f"editor: error del modelo: HTTP {e.code}: {e.read().decode(errors='replace')[:200]}", file=sys.stderr)
                if (google or groq) and e.code in (429, 500, 503):   # límite por minuto o servicio ocupado
                    espera = e.headers.get("retry-after") if e.headers else None
                    try:
                        espera = float(espera)
                    except (TypeError, ValueError):
                        espera = 20 * (intento + 1)
                    if espera > 600:      # límite diario: no tiene sentido esperar
                        break
                    time.sleep(espera + 1)
                    continue
                break
            except Exception as e:
                print(f"editor: error del modelo: {e}", file=sys.stderr)
                break
        if (resp is None and (google or groq) and os.environ.get("CF_CUENTA") and os.environ.get("CF_CLAVE")
                and not os.environ.get("EDITOR_SIN_RESPALDO")):
            # 17/12: respaldo. Si Google o Groq fallan (o se agotó su cupo), este lote se pregunta a Cloudflare.
            # Para medir un modelo, EDITOR_SIN_RESPALDO=1 lo apaga.
            cuerpo_cf = {"model": MODELO, "temperature": 0, "max_completion_tokens": 8 * len(grupo) + 20,
                         "chat_template_kwargs": {"enable_thinking": False}, "messages": cuerpo["messages"]}
            try:
                req = urllib.request.Request(URL.format(cuenta=os.environ["CF_CUENTA"]), data=json.dumps(cuerpo_cf).encode(),
                                             headers={"Authorization": f"Bearer {os.environ['CF_CLAVE']}",
                                                      "Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    resp = json.loads(r.read())
                cache["_respaldo_cloudflare"] = cache.get("_respaldo_cloudflare", 0) + 1
            except Exception as e:
                print(f"editor: el respaldo en Cloudflare también falló: {e}", file=sys.stderr)
        if resp is None:
            continue
        uso = resp.get("usage") or {}
        cache["_tokens_entrada"] = cache.get("_tokens_entrada", 0) + uso.get("prompt_tokens", 0)
        cache["_tokens_salida"] = cache.get("_tokens_salida", 0) + uso.get("completion_tokens", 0)
        cache["_neuronas"] = round(cache.get("_neuronas", 0) + float(uso.get("neurons") or 0), 2)
        salida = (resp["choices"][0]["message"].get("content") or "").strip()
        vistos = {int(n): l.upper() == "S" for n, l in re.findall(r"(\d+)\s*[:.)-]?\s*([SsNn])\b", salida)}
        if not vistos:
            print(f"editor: respuesta sin formato: {salida[:120]!r}", file=sys.stderr)
        for n, k in enumerate(grupo):
            if n + 1 in vistos:
                cache[claves[k]] = {"mismo_asunto": vistos[n + 1], "a": textos[k][0][:300], "b": textos[k][1][:300]}
                if umbral:
                    _anotar_ids(cache, claves[k], *ids[k])
        time.sleep(float(os.environ.get("EDITOR_PAUSA", "1")))
    return [cache[c]["mismo_asunto"] if c in cache else None for c in claves]
