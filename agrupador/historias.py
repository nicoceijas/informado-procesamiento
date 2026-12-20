"""Historias de la semana: une los temas que hablan de lo mismo a lo largo de 7 días.

Un tema (agrupar.py) junta notas publicadas con menos de 72 h de diferencia; una historia junta
temas de la misma sección que se parecen entre sí, para seguir un asunto toda la semana.
Aprobado por Nico el 25/11 (maqueta final).

- Unión automática: similitud TF-IDF entre temas de la misma sección por encima de
  PARAMS_HISTORIAS["umbral"]. En fútbol no se une por parecido (se mezclaba todo), pero sí los temas
  del mismo día que tratan el mismo partido (propuesta M, aprobada por Nico el 29/11).
- El usuario puede unir más a mano desde la app (se guarda en su celular).
- Rótulo automático con las palabras más distintivas de los títulos, tal como aparecen escritas.
- Feed: por día (de lo más nuevo a lo más viejo); cada día, un evento por tema con una nota por diario.
"""
import math
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from pathlib import Path

import yaml

from .config import CONFIG
from .continuidad import id_historia
from .stopwords import STOPWORDS
from .texto import normalizar

AR = timezone(timedelta(hours=-3))
PARAMS_HISTORIAS = {
    "umbral": 0.17,                  # similitud mínima entre dos temas para unirlos en una historia
    "secciones_sin_union": ["futbol"],
    "union_partido": ["futbol"],     # secciones donde se unen los temas del mismo partido y día
    "partido_min_notas": 2,          # notas que tienen que nombrar juntos a los dos equipos
    "partido_min_parte": 1 / 3,      # y qué parte de las notas del tema son, como mínimo
    "bono_por_tema": 4,              # puntaje extra por cada tema unido (logarítmico)
    "propuestas": 12,
    "afuera": 12,
    "por_seccion": 2,
}

PARAMS_ROTULO = {"bono_propio": 1.5, "castigo_minuscula": 0.75}

# Prueba 3 del 18/12: vectores de significado por id de nota (los pone agrupar.py). Con
# PARAMS_HISTORIAS["significado_min"] > 0, dos temas se unen por palabras solo si además se parecen en
# significado (el promedio de sus notas). Apagado por defecto.
SIGNIFICADO = None

# Prueba 4 del 18/12: con FRENO (lo pone agrupar.py), dos temas de secciones que no se mezclan, o cuyos
# hechos pasan en países distintos según la mayoría de sus fichas, no se unen en una historia.
FRENO = None

# Prueba 2 del 18/12: el juez de historias. Con JUEZ (lo pone agrupar.py: {"solo": ids o None}), los pares
# de temas que las palabras unirían se le preguntan al juez, en un solo lote; si dice que no, no se unen.
# Si no contesta (sin cupo o fuera de lo que se pregunta), vale la regla de palabras, como antes.
JUEZ = None


def _notas_juez(tema):
    from datetime import datetime as _dt
    out = []
    for n in tema["notas"]:
        try:
            t = _dt.fromisoformat(n["fecha"]).timestamp()
        except Exception:
            t = 0
        out.append({"id": n["id"], "titulo": n["titulo"], "bajada": n.get("bajada") or "", "_t": t})
    return out


def _decidir_pares(temas, pares):
    """{(i, j): True/False/None} del juez para los pares de temas."""
    from agrupador import editor
    solo = JUEZ.get("solo")
    preguntar = []
    for i, j in pares:
        if solo is not None and not any(n["id"] in solo for n in temas[i]["notas"] + temas[j]["notas"]):
            continue
        preguntar.append((i, j))
    if not preguntar:
        return {}
    lote = []
    for i, j in preguntar:
        a, b = _notas_juez(temas[i]), _notas_juez(temas[j])
        # El grupo se describe por su titular (el de la nota que eligió el agrupador) y lo más nuevo.
        ca = [n for n in a if n["titulo"] == temas[i].get("titulo")][:1]
        cb = [n for n in b if n["titulo"] == temas[j].get("titulo")][:1]
        lote.append((a, b, ca, cb))
    respuestas = editor.decidir_lote_corto(lote, int(JUEZ.get("lote", 20)))
    editor.guardar_cache()
    print(f"editor: historias, {len(preguntar)} pares, {editor.nuevas} nuevas en total, {sum(r is False for r in respuestas)} no, "
          f"{sum(r is None for r in respuestas)} sin respuesta", file=__import__("sys").stderr)
    return dict(zip(preguntar, respuestas))


def _pais_mayoria(tema):
    paises = [FRENO["paises"].get(n["id"]) for n in tema["notas"]]
    paises = [p for p in paises if p]
    if not paises:
        return None
    p, c = Counter(paises).most_common(1)[0]
    return p if c / len(paises) >= 0.5 else None


def _frenar(a, b):
    if not FRENO:
        return False
    if not FRENO["compatibles"](a.get("seccion"), b.get("seccion")):
        return True
    pa, pb = _pais_mayoria(a), _pais_mayoria(b)
    return bool(pa and pb and pa != pb)


def _centro_significado(tema):
    if not SIGNIFICADO:
        return None
    v = [SIGNIFICADO[n["id"]] for n in tema["notas"] if n["id"] in SIGNIFICADO]
    if not v:
        return None
    c = np.mean(v, axis=0)
    return c / max(np.linalg.norm(c), 1e-9)

# Palabras que no sirven para el rótulo (además de las palabras vacías).
NO_ROTULO = {normalizar(w) for w in [
    "hoy", "vivo", "dijo", "tras", "como", "que", "cual", "quien", "sobre", "segun", "ahora", "nuevo", "nueva",
    "años", "dia", "dias", "semana", "esta", "este", "todo", "todos", "video", "asi", "donde", "cuando", "gran",
    "puede", "hace", "frente", "contra", "entre", "desde", "hasta", "despues", "antes", "millones", "partido",
    "fue", "son", "era", "ser", "cuanto", "minuto", "vs", "noviembre", "diciembre", "enero", "lunes", "martes",
    "miercoles", "jueves", "viernes", "sabado", "domingo", "gobierno", "milei", "argentina", "argentino",
    "argentinos", "presidente", "dos", "tres", "mas", "menos", "muy", "sus", "les", "ante", "bajo", "cada"]}
PALABRA = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9]+")


VERBO = re.compile(r"(ó|aron|ieron|aba|aban|ía|ían|ará|erá|irá)$")


def _no_sirve(w):
    n = normalizar(w)
    if n in STOPWORDS or n in NO_ROTULO or len(n) < 3 or n.isdigit():
        return True
    # Verbos conjugados («entró», «acordaron», «murió»): ensucian el rótulo. Los nombres propios quedan.
    return w[0].islower() and bool(VERBO.search(w.lower()))


def _candidatos(titulo, propios=None):
    """Palabras y pares útiles del título. Si se pasa `propios`, anota las que aparecen como nombre
    propio (con mayúscula y no al principio del título).

    Devuelve las palabras en el orden del título (un dict usado como conjunto ordenado). Antes era
    un set, cuyo orden depende de la semilla de Python: los empates del rótulo se desempataban al
    azar y el mismo tema cambiaba de nombre de una corrida a otra (arreglo aprobado por Nico el 4/12).
    Ahora un empate lo gana la palabra que aparece primero."""
    ws = PALABRA.findall(titulo)
    out = {}
    for i, w in enumerate(ws):
        if _no_sirve(w):
            continue
        sig = ws[i + 1] if i + 1 < len(ws) else ""
        # Media persona: «Javier» cuando el apellido («Milei») no sirve para el rótulo. Se saltea.
        if w[0].isupper() and sig[:1].isupper() and _no_sirve(sig):
            continue
        # Media ciudad o medio nombre: «Estero» en «Santiago del Estero», «Plata» en «Mar del Plata».
        if w[0].isupper() and i >= 2 and ws[i - 1].lower() in ("de", "del", "la", "las", "los") and ws[i - 2][:1].isupper():
            continue
        out[w] = None
        if propios is not None and i > 0 and w[0].isupper():
            propios.add(normalizar(w))
        if sig and not _no_sirve(sig):
            out[w + " " + sig] = None
            if propios is not None and w[0].isupper() and sig[0].isupper():
                propios.add(normalizar(w + " " + sig))
    return list(out)


def frecuencias_semana(titulos):
    """En cuántos títulos de la semana aparece cada palabra o par (para saber qué es habitual)."""
    df = Counter()
    for t in titulos:
        df.update({normalizar(c) for c in _candidatos(t)})
    return df, max(1, len(titulos))


def rotulo(titulos, df_semana, n_semana, k=3):
    """«Mario Santucho, UBA y homenaje»: las palabras más distintivas de la historia."""
    formas, df, propios = {}, Counter(), set()
    for t in titulos:
        vistos = set()
        for c in _candidatos(t, propios):
            clave = normalizar(c)
            if clave in vistos:
                continue
            vistos.add(clave)
            df[clave] += 1
            formas.setdefault(clave, Counter())[c] += 1
    total = max(1, len(titulos))
    minimo = max(2, total * 0.12) if total > 2 else 1
    # Preferir nombres propios y sustantivos (prueba aprobada por Nico el 27/11): los nombres propios
    # pesan más y las palabras sueltas en minúscula (muchas veces verbos, «viaja») pesan menos.
    def forma(c):
        if c in propios:
            return PARAMS_ROTULO["bono_propio"]
        return 1.25 if " " in c else PARAMS_ROTULO["castigo_minuscula"]
    puntaje = {c: (v / total) * math.log(n_semana / (1 + df_semana.get(c, 0))) * forma(c)
               for c, v in df.items() if v >= minimo}
    elegidos, usadas = [], set()
    for c in sorted(puntaje, key=lambda x: -puntaje[x]):
        if " " not in c:  # si hay un par que contiene la palabra y pesa parecido, va el par
            pares = [p for p in puntaje if " " in p and c in p.split() and puntaje[p] >= 0.5 * puntaje[c]]
            if pares:
                c = max(pares, key=lambda p: puntaje[p])
        ws = set(c.split())
        if ws & usadas:
            continue
        elegidos.append(c)
        usadas |= ws
        if len(elegidos) == k:
            break
    if not elegidos:
        return ""

    def escrita(c):  # la forma más usada; en minúscula si alguna vez aparece así (no es nombre propio)
        f = formas[c]
        minus = [x for x in f if x == x.lower()]
        return max(minus, key=f.get) if minus else max(f, key=f.get)

    palabras = [escrita(c) for c in elegidos]
    texto = palabras[0] if len(palabras) == 1 else ", ".join(palabras[:-1]) + f" {conjuncion(palabras[-1])} " + palabras[-1]
    return texto[0].upper() + texto[1:]


def conjuncion(siguiente):
    """«y», o «e» delante de palabras que empiezan con sonido i («e informe», «e INDEC», «e hijos»),
    salvo «hie-»/«hia-»/«hio-»/«hiu-», que suenan a consonante («y hielo»)."""
    n = normalizar(siguiente)
    if (n.startswith("i") or n.startswith("hi")) and not re.match(r"hi[aeou]", n):
        return "e"
    return "y"


def _dia(iso):
    return datetime.fromisoformat(iso).astimezone(AR).date().isoformat()


def _cargar_equipos():
    ruta = CONFIG / "temas.yaml"
    cfg = yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}
    return cfg.get("futbol_equipos") or {}


EQUIPOS = _cargar_equipos()


def equipos_en(texto, equipos=None):
    """Equipos nombrados en un texto. Se busca primero la forma más larga y se tapa lo encontrado,
    así «Barracas Central» no cuenta también como «Central»."""
    equipos = EQUIPOS if equipos is None else equipos
    t = " " + normalizar(texto) + " "
    formas = sorted(((normalizar(f), e) for e, fs in equipos.items() for f in fs), key=lambda x: -len(x[0]))
    vistos = set()
    for f, e in formas:
        patron = re.compile(r"(?<!\w)" + re.escape(f) + r"(?!\w)")
        if patron.search(t):
            vistos.add(e)
            t = patron.sub(" # ", t)
    return vistos


def partido(tema, equipos=None, params=PARAMS_HISTORIAS):
    """Los dos equipos que más notas del tema nombran juntos, o None si no hay un partido claro."""
    pares = Counter()
    for n in tema["notas"]:
        es = sorted(equipos_en(n["titulo"] + " " + (n.get("bajada") or ""), equipos))
        pares.update((a, b) for i, a in enumerate(es) for b in es[i + 1:])
    if not pares:
        return None
    (par, v), *resto = pares.most_common()
    if resto and resto[0][1] == v:  # empate: no está claro de qué partido se trata
        return None
    if v < params["partido_min_notas"] or v < params["partido_min_parte"] * len(tema["notas"]):
        return None
    return par


def _dias_tema(tema):
    return {_dia(n["fecha"]) for n in tema["notas"]}


def unir_temas(temas, analizador, params=PARAMS_HISTORIAS, equipos=None):
    """Grupos de índices de temas que forman una misma historia."""
    if not temas:
        return []
    docs = [" ".join(n["titulo"] + " " + (n.get("bajada") or "") for n in t["notas"]) for t in temas]
    X = TfidfVectorizer(analyzer=analizador, sublinear_tf=True, max_df=0.2).fit_transform(docs)
    S = (X @ X.T).toarray()
    padre = list(range(len(temas)))
    minimo = float(params.get("significado_min") or 0)
    centros = [_centro_significado(t) for t in temas] if minimo and SIGNIFICADO else None
    candidatos = []

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    for i in range(len(temas)):
        for j in range(i + 1, len(temas)):
            if (temas[i]["seccion"] == temas[j]["seccion"] and temas[i]["seccion"] not in params["secciones_sin_union"]
                    and S[i, j] > params["umbral"]):
                if centros and centros[i] is not None and centros[j] is not None and float(centros[i] @ centros[j]) < minimo:
                    continue
                if FRENO and _frenar(temas[i], temas[j]):
                    continue
                if JUEZ is not None:
                    candidatos.append((i, j))
                    continue
                padre[raiz(i)] = raiz(j)
    if JUEZ is not None and candidatos:
        decision = _decidir_pares(temas, candidatos)
        for i, j in candidatos:
            if decision.get((i, j)) is not False:
                padre[raiz(i)] = raiz(j)
    # Mismo partido (propuesta M): temas de fútbol que comparten un día y nombran a los mismos dos equipos.
    secs = params.get("union_partido", [])
    cand = [i for i, t in enumerate(temas) if t["seccion"] in secs]
    info = {i: (partido(temas[i], equipos, params), _dias_tema(temas[i])) for i in cand}
    for x, i in enumerate(cand):
        for j in cand[x + 1:]:
            (pi, di), (pj, dj) = info[i], info[j]
            if pi and pi == pj and temas[i]["seccion"] == temas[j]["seccion"] and di & dj:
                padre[raiz(i)] = raiz(j)
    grupos = {}
    for i in range(len(temas)):
        grupos.setdefault(raiz(i), []).append(i)
    return list(grupos.values())


def armar_historias(temas, hoy, analizador, titulos_semana, params=PARAMS_HISTORIAS, previas=None):
    """Lista de historias ordenadas por puntaje, con su puesto (1 = la que más pesó en la semana)."""
    df_semana, n_semana = frecuencias_semana(titulos_semana)
    hoy_iso = hoy.isoformat()
    historias = []
    for grupo in unir_temas(temas, analizador, params):
        miembros = [temas[i] for i in grupo]
        # El ancla es el tema que empezó primero (da la sección y, en la primera corrida, el id).
        ancla = min(miembros, key=lambda t: (min(n["fecha"] for n in t["notas"]), t["id"]))
        notas = {}
        for t in miembros:
            for n in t["notas"]:
                notas.setdefault(n["id"], (n, t["id"]))
        por_dia = {}
        for n, tid in notas.values():
            por_dia.setdefault(_dia(n["fecha"]), {}).setdefault(tid, []).append(n)
        feed = []
        for dia in sorted(por_dia, reverse=True):
            eventos = []
            for tid, ns in por_dia[dia].items():
                ns.sort(key=lambda n: n["fecha"], reverse=True)
                cabeza = min(ns, key=lambda n: (n.get("home_mejor_pos") or 99, -datetime.fromisoformat(n["fecha"]).timestamp()))
                vistos, una = set(), []
                for n in ns:
                    if n["diario"] not in vistos:
                        vistos.add(n["diario"])
                        una.append(n["id"])
                eventos.append({"tema": tid, "titulo": cabeza["titulo"], "fecha": ns[0]["fecha"], "notas": una})
            eventos.sort(key=lambda e: e["fecha"], reverse=True)
            feed.append({"dia": dia, "eventos": eventos})
        dias = Counter(_dia(n["fecha"]) for n, _ in notas.values())
        diarios = {n["diario"] for n, _ in notas.values()}
        historias.append({
            # 4/12: si es la misma historia que en la corrida anterior, conserva su id (continuidad.py).
            "id": id_historia(miembros, ancla["id"], previas),
            "temas": [t["id"] for t in sorted(miembros, key=lambda t: -t["puntaje"])],
            "seccion": ancla["seccion"],
            "seccion_nombre": ancla["seccion_nombre"],
            "titulo": rotulo([n["titulo"] for n, _ in notas.values()], df_semana, n_semana) or ancla["titulo"],
            "ultimo": feed[0]["eventos"][0]["titulo"],
            "n_diarios": len(diarios),
            "n_notas": len(notas),
            "n_dias": len(dias),
            "desde": min(dias),
            "dias": [dias.get((hoy - timedelta(days=k)).isoformat(), 0) for k in range(6, -1, -1)],
            "hoy": dias.get(hoy_iso, 0),
            "convergencia": max(t["convergencia"] for t in miembros),
            "jerarquia": max(t["jerarquia"] for t in miembros),
            "tapas": max(t.get("n_tapas_home", 0) for t in miembros),
            "puntaje": round(max(t["puntaje"] for t in miembros) + params["bono_por_tema"] * math.log(len(miembros)), 1),
            "feed": feed,
        })
    historias.sort(key=lambda h: (-h["puntaje"], -h["n_notas"]))
    for k, h in enumerate(historias, 1):
        h["puesto"] = k
    return historias


def propuesta(historias, params=PARAMS_HISTORIAS, cuota=False):
    """Tu semana y las que quedaron afuera.

    Por defecto, los 12 de mayor puntaje (orden por impacto, decisión de Nico del 27/11). Con
    `cuota=True`, hasta 2 por sección y se completa hasta 12 por puntaje (la regla anterior, que el
    usuario puede elegir en la app como «Variedad de secciones»)."""
    propuestas, por_sec = [], Counter()
    if cuota:
        for h in historias:
            if por_sec[h["seccion"]] < params["por_seccion"]:
                propuestas.append(h["id"])
                por_sec[h["seccion"]] += 1
    for h in historias:
        if len(propuestas) >= params["propuestas"]:
            break
        if h["id"] not in propuestas:
            propuestas.append(h["id"])
    propuestas = propuestas[:params["propuestas"]]
    afuera = [h["id"] for h in historias if h["id"] not in propuestas][:params["afuera"]]
    return propuestas, afuera
