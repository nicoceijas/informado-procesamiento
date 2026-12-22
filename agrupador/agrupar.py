"""Agrupador de Informado: arma los temas de la semana y de hoy a partir de las notas.

Propuesta C (híbrida), sin IA en la corrida:
  1. Texto de cada nota: título (doble peso) + bajada + palabras clave del sitemap (doble peso).
  2. Limpieza: sin tildes, sin palabras vacías, raíz con Snowball, más pares de palabras.
  3. TF-IDF calculado sobre las últimas 3 semanas: sube lo inusual y baja lo de siempre.
  4. Dos notas se unen si su similitud supera UMBRAL y se publicaron con menos de 72 h de diferencia.
     Los grupos demasiado grandes se vuelven a partir con un umbral más exigente.
  5. Puntaje = 60% convergencia (diarios, días, notas) + 40% jerarquía (home y edición impresa).

Salida: datos/temas/actual.json (lo que lee la app) y datos/temas/notas_semana.json (búsqueda).
Uso: python -m agrupador --notas DIR --config DIR --salida DIR [--ahora ISO]

Mudado el 3/12/2026 a nicoceijas/informado-procesamiento desde nicoceijas/informado (informado/agrupar.py, commit dfee87a) sin cambiar
el comportamiento. Únicos cambios: las carpetas llegan de afuera (config.py y __main__.py) y main()
acepta un «ahora» fijo para poder comparar corridas.
"""
import hashlib
import json
import sys
import os
import math
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import snowballstemmer
import yaml
from sklearn.feature_extraction.text import TfidfVectorizer

from .config import CONFIG
from .continuidad import ids_temas, notas_historias
from .historias import PARAMS_HISTORIAS, armar_historias, propuesta
from .stopwords import CLAVES_GENERICAS, PALABRAS_PRENSA, STOPWORDS
from .fechas import estado_por_fecha, fechas_en
from . import vigencia as _vigencia
from .texto import coincidencias, normalizar, quitar

NOTAS = Path("datos") / "notas"   # lo fija __main__.py
SALIDA = Path("datos") / "temas"  # lo fija __main__.py
ANTERIOR = None                   # ids de la corrida anterior (continuidad.py); lo fija __main__.py
SECCIONES = None                  # secciones.json del clasificador de procesamiento (11/12); lo fija __main__.py
AR = timezone(timedelta(hours=-3))
DIAS_BUSQUEDA = 7                 # 22/12 (D-080): la búsqueda (notas_semana.json) sigue mirando 7 días
DIAS_AVISOS = 7                   # … y los avisos de «Antes de salir»: una nota del martes puede anunciar un corte para el sábado

PARAMS = {
    # 17/12: en producción, la variante 24a: la 21b con lotes de 20 y el juez en Groq (Qwen 3.8 27B). 98,5 % de
    # notas bien, ningún asunto partido en 39 casos (ITERACIONES.md, novena serie).
    "umbral": 0.30,            # similitud mínima para unir dos notas
    "umbral_paso": 0.06,       # cuánto se endurece al partir un grupo grande
    "max_grupo": 35,           # notas máximas antes de partir un grupo
    "ventana_horas": 72,       # diferencia máxima de publicación entre dos notas unidas
    "peso_convergencia": 0.6,
    "peso_jerarquia": 0.4,
    "min_diarios_tema": 2,     # un tema necesita al menos este número de diarios distintos
    "propuestos_por_seccion": 2,
    "total_propuestos": 12,
    # Poda de notas encadenadas (25/11): en grupos chicos, sale la nota que no comparte nada con
    # algún integrante (similitud < poda_cero) y cuyo único lazo es débil (< umbral + poda_margen).
    "poda_max_grupo": 6,
    "poda_cero": 0.01,
    "poda_margen": 0.05,
    # Iteración de los temas (11/12, ARQUITECTURA.md sección 6): unión por promedio en lugar de cadena.
    "metodo": "promedio",          # «cadena» = el de antes
    "umbral_promedio": 0.08,       # similitud promedio mínima entre dos grupos para unirlos
    "peso_comun": 0.7,             # cuánto pesa la similitud sin nombres propios (asunto ≠ protagonista)
    "umbral_centroide": 0.0,       # segunda pasada: une los grupos cuyos centros se parecen (0 = no)
    "centroide_con_nombres": 0,    # 1 = la segunda pasada compara con nombres propios (texto completo)
    "ventana_temas_dias": 3,       # 22/12 (D-080): los temas se arman con las notas de los últimos N días (antes 7)
    "vigencia": 1,                 # 22/12 (D-080): 1 = Hoy se ordena por vigencia (vigencia.py); 0 = por notas del día, como antes
    "hoy_ventana_horas": 24,        # «Hoy» = las últimas N horas (Nico, 11/12: 24); 0 = el día de calendario
    "factor_internacional": 1.0,   # multiplica la similitud entre una nota internacional y una que no lo es
    "centro_nombres": 0.3,         # segunda pasada doble: similitud mínima de nombres propios entre centros
    "centro_comun": 0.15,           # … y de lo que se habla (sin nombres). 0 = no se usa
    "umbral_adjuntar": 0.0,        # una nota suelta (o un grupo de un solo diario) se pega al grupo más parecido
    "incluir_otros": 1,            # 1 = las notas de «otros» pueden sumarse a un tema (no forman tema solas)
    "peso_significado": 0.0,       # cuánto pesa la similitud por significado (embeddings); 0 = no se usa
    "modelo_significado": "sentence-transformers/paraphrase-multilingual-mpnet-base-v2",
    "base_significado": 0.3,       # similitud de significado que se considera «nada en común» (se lleva a 0)
    # Prueba 3 del 18/12 (núcleo): el significado como filtro, no para unir. Apagado por defecto.
    "cohesion_significado": 0.55,   # una nota cuyo parecido de significado con el resto de su grupo es menor, sale
    "cohesion_min_notas": 2,       # grupos de al menos estas notas se revisan (en uno de 2, se separan las dos)
    "reagrupar_sacadas": 0.6,      # 19/12: las sacadas de un mismo grupo que se parecen al menos esto se juntan
    "cohesion_dudosa": 0.0,        # 19/12: entre «cohesion_significado» y esto, la nota es dudosa y decide el juez
    "historias_significado": 0.8,  # dos temas se unen en una historia solo si su significado se parece al menos esto
    # Prueba 4 del 18/12 (núcleo): la sección y la ficha del hecho como freno. Apagado por defecto.
    "partir_seccion": 1,           # un grupo con notas de secciones que no se mezclan se parte en uno por sección
    "partir_pais": 1,              # un grupo con notas de hechos en países distintos (según la ficha) se parte
    "pais_protagonistas": 0,       # con partir_pais: no separar dos países si comparten un protagonista
    "historias_freno": 1,
    "historias_juez": 1,           # prueba 2 del 18/12: el juez decide qué temas se unen en historias          # dos temas de secciones que no se mezclan o de países distintos no se unen en historia
    "editor": 1,                   # 1 = el modelo decide los casos dudosos (agrupador/editor.py)
    "editor_min": 0.15,            # similitud mínima entre centros para preguntar si dos grupos se unen
    "editor_vecinos": 3,           # cuántos grupos parecidos se consultan por grupo
    "editor_max_llamadas": 150,    # tope de preguntas nuevas al modelo por corrida
    "editor_componer": 0,          # 1 = el editor ordena por asunto los grupos mezclados (iteración 12)
    "editor_cohesion": 0.12,       # un grupo de 4 notas o más con similitud promedio menor se revisa
    # Iteración 14 (14/12): versión de las instrucciones del editor y revisión nota por nota.
    "editor_version": "v4",        # «v4»: grupos mezclados, partidos distintos y notas representativas
    "editor_notas": 1,             # 1 = los grupos chicos se revisan nota por nota (cada nota va a su historia)
    "editor_chico": 3,             # notas máximas de un grupo «chico»
    "editor_min_nota": 0.15,       # similitud mínima entre una nota y el centro de un grupo para preguntar
    "editor_vecinos_nota": 2,      # cuántos grupos se consultan por nota
    "editor_min_nota_nombres": 0.0,  # 16/12: también se consultan los grupos grandes con nombres parecidos (0 = no)
    "editor_clave": "descripcion", # «ancla»: una respuesta vale mientras no cambie la nota más vieja de cada grupo
    # Iteración 15 (14/12): preguntas en lotes (un pedido con varios pares). 0 o 1 = de a una, como antes.
    # El proveedor (Cloudflare o GitHub Models) y el modelo van en EDITOR_PROVEEDOR y EDITOR_MODELO.
    "editor_lote": 20,
    "editor_formato": "corto",          # «corto» (15/12): hasta 3 títulos sin bajadas y una letra por par
    # Iteración 17 (15/12): reubicar notas. Después de agrupar, cada nota compara el centro de su grupo
    # (sin ella) con el de los otros grupos; se muda si otro le queda a más de «reubicar_margen» y llega a
    # «reubicar_min». 0 = no se usa.
    "reubicar_min": 0.0,
    "reubicar_margen": 0.05,
    "reubicar_vueltas": 1,
    "reubicar_max_origen": 0,      # solo se mudan notas de grupos de hasta N notas (0 = de cualquier grupo)
    # Iteración 18 (15/12): fichas del hecho (alternativa 2). Con «fichas_partidos», las notas que la ficha
    # marca como partido de los mismos dos equipos, dentro de la ventana, van a un mismo grupo y salen del
    # grupo donde estaban. Las fichas se leen de la variable FICHAS (evaluacion/temas/resultados/fichas.json).
    "fichas_partidos": 1,
    "palabras_prensa": 0,          # 16/12: 1 = los adjetivos de prensa (stopwords.PALABRAS_PRENSA) no cuentan
    "editor_fuera": 1,             # 16/12: 1 = el editor revisa notas fuera de lugar en grupos de cualquier tamaño
    "editor_fuera_min": 0.15,
    "editor_fuera_margen": 0.05,
    "editor_exclusivos": 1,        # 16/12: 1 = también pregunta por el grupo que concentra un nombre de la nota
    "editor_exclusivos_parte": 0.6,
    "editor_exclusivos_texto": 0.1,   # parecido de texto mínimo con ese grupo
    "editor_parecidas": 0,         # 16/12: 1 = en las preguntas por una nota, el grupo se describe con sus notas más parecidas
}
_VECTORES_NOMBRES = None
_VECTORES_COMUN = None
_DIARIOS = None                    # diario de cada nota de la semana (para adjuntar_sueltas)
_NOTAS_SEMANA = None               # las notas de la semana (para el editor)
_SIGNIFICADO = None                # 18/12: vectores de significado de las notas de la semana (prueba 3)
_VECTORES_COMPLETOS = None
_VECTORES = None                   # vectores de las notas de la semana, para la segunda pasada

if os.environ.get("PARAMS_EXTRA"):
    PARAMS.update(json.loads(os.environ["PARAMS_EXTRA"]))

# "Afecta tu día": una palabra de afectación + un servicio o un lugar del AMBA.
AFECTA = ["paro", "paros", "cortes", "corte de", "corte total", "corte parcial", "corte de luz", "corte de agua",
          "marcha", "movilizacion", "desvio", "desvios", "interrupcion", "sin servicio", "piquete", "manifestacion",
          "feriado", "asueto", "medida de fuerza", "huelga", "tormenta", "tormentas", "alerta"]
AMBITO = ["colectivos", "colectivo", "subte", "subtes", "trenes", "tren", "autopista", "avenida", "caba", "amba",
          "conurbano", "gran buenos aires", "ciudad de buenos aires", "porteno", "portenos", "aysa", "edenor",
          "edesur", "transporte", "bancos", "bancarios", "aeroparque", "ezeiza", "vuelos", "clases", "escuelas",
          "plaza de mayo", "obelisco", "panamericana", "general paz", "acceso oeste", "riccheri"]
# Títulos que no sirven para nombrar un tema (servicio, transmisiones en vivo).
TITULOS_SERVICIO = ["en vivo", "minuto a minuto", "a cuanto cotiza", "a cuanto opera", "como ver", "donde ver",
                    "en que canal", "por donde pasan", "dia hora", "dia, hora", "horario y tv", "tv y streaming",
                    "que se sabe", "cuanto cobra", "cuanto gana",
                    # Clickbait (decisión de Nico del 27/11): el título esconde el dato para que entres.
                    "a que hora juega", "a que hora juegan", "a que hora es", "enterate", "lo que tenes que saber",
                    "lo que hay que saber", "todo lo que tenes que saber", "que zonas", "que municipios",
                    "uno por uno", "mira el video", "el video de", "las fotos de", "como ver"]

_stem = snowballstemmer.stemmer("spanish")
_superficie = defaultdict(Counter)  # raíz -> formas originales, para nombrar los términos


def tokens(texto):
    palabras = [w for w in normalizar(texto).split() if len(w) > 2 and not w.isdigit() and w not in STOPWORDS]
    raices = _stem.stemWords(palabras)
    for r, w in zip(raices, palabras):
        _superficie[r][w] += 1
    bigramas = [f"{a}_{b}" for a, b in zip(raices, raices[1:])]
    return raices + bigramas


def texto_nota(n):
    claves = [k for k in n.get("palabras_clave", []) if normalizar(k) not in CLAVES_GENERICAS]
    return " ".join([n["titulo"], n["titulo"], n.get("bajada", ""), " ".join(claves), " ".join(claves)])


_PUNTO = (".", ":", "?", "!", "¿", "¡")


def sin_nombres(texto):
    """El texto sin las palabras con mayúscula que no empiezan una oración: lo que queda es de qué se
    habla, no a quién se nombra («León XIV condenó los ataques…» → «condenó los ataques…»)."""
    out, inicio = [], True
    for w in texto.split():
        limpia = w.lstrip("“\"'«(¿¡-—")
        if inicio or not limpia[:1].isupper():
            if not (limpia[:1].isupper() and not inicio):
                out.append(w)
        inicio = w.endswith(_PUNTO)
    return " ".join(out)


def solo_nombres(texto):
    out, inicio = [], True
    for w in texto.split():
        limpia = w.lstrip("“\"'«(¿¡-—")
        if not inicio and limpia[:1].isupper():
            out.append(limpia)
        inicio = w.endswith(_PUNTO)
    return " ".join(out)


def texto_nombres(n):
    return " ".join([solo_nombres(n["titulo"]), solo_nombres(n.get("bajada", "")), " ".join(n.get("palabras_clave", []))])


def texto_comun(n):
    return " ".join([sin_nombres(n["titulo"]), sin_nombres(n["titulo"]), sin_nombres(n.get("bajada", ""))])


def nombre_termino(t):
    partes = t.split("_")
    return " ".join(_superficie[p].most_common(1)[0][0] if _superficie[p] else p for p in partes)


class UnionFind:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def componentes(indices, sim, tiempos, umbral):
    uf = UnionFind(len(indices))
    pos = {g: i for i, g in enumerate(indices)}
    sub = sim[indices][:, indices]
    filas, cols = np.nonzero(sub >= umbral)
    ventana = PARAMS["ventana_horas"] * 3600
    for a, b in zip(filas, cols):
        if a < b and abs(tiempos[indices[a]] - tiempos[indices[b]]) <= ventana:
            uf.union(a, b)
    grupos = defaultdict(list)
    for g in indices:
        grupos[uf.find(pos[g])].append(g)
    return list(grupos.values())


def grupos_promedio(indices, sim, tiempos, umbral):
    """Une por promedio (UPGMA): dos grupos se unen si la similitud promedio entre todas sus notas
    llega al umbral. Una nota sola no alcanza para unir dos asuntos, como pasaba con la cadena."""
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform
    if len(indices) < 2:
        return [list(indices)]
    sub = sim[np.ix_(indices, indices)].astype(float)
    t = np.array([tiempos[i] for i in indices])
    lejos = np.abs(t[:, None] - t[None, :]) > PARAMS["ventana_horas"] * 3600
    sub[lejos] = 0.0
    dist = 1.0 - np.clip(sub, 0.0, 1.0)
    np.fill_diagonal(dist, 0.0)
    etiquetas = fcluster(linkage(squareform(dist, checks=False), method="average"),
                         t=1.0 - umbral, criterion="distance")
    grupos = defaultdict(list)
    for g, e in zip(indices, etiquetas):
        grupos[e].append(g)
    grupos = list(grupos.values())
    if PARAMS.get("centro_nombres") and _VECTORES_NOMBRES is not None and len(grupos) > 1:
        grupos = unir_por_nombres_y_asunto(grupos, tiempos)
    elif PARAMS.get("umbral_centroide") and _VECTORES is not None and len(grupos) > 1:
        grupos = unir_por_centro(grupos, tiempos, PARAMS["umbral_centroide"])
    if PARAMS.get("fichas_partidos") and len(grupos) > 1:
        grupos = partidos_por_ficha(grupos, tiempos)
    if PARAMS.get("reubicar_min") and _VECTORES is not None and len(grupos) > 1:
        for _ in range(int(PARAMS.get("reubicar_vueltas", 1))):
            grupos = reubicar(grupos, tiempos)
    if PARAMS.get("umbral_adjuntar") and _VECTORES is not None and len(grupos) > 1:
        grupos = adjuntar_sueltas(grupos, tiempos, PARAMS["umbral_adjuntar"])
    if PARAMS.get("editor") and _VECTORES is not None and len(grupos) > 1:
        grupos = editar(grupos, tiempos)
    if PARAMS.get("cohesion_significado") and _SIGNIFICADO is not None:
        grupos = filtrar_por_significado(grupos)
    if PARAMS.get("partir_seccion") or PARAMS.get("partir_pais"):
        grupos = partir_por_seccion_y_pais(grupos)
    return grupos


# ---------------------------------------------------------------------------------------------------
# Prueba 4 del 18/12 (núcleo): las palabras proponen, la sección y la ficha frenan.
# El clasificador ya sabe la sección de cada nota, y la ficha del hecho (una por nota, escrita una sola
# vez) sabe en qué país pasó. Dos notas de secciones que no se mezclan, o de hechos en países distintos,
# no cuentan la misma historia aunque compartan palabras («muertos», «pone fin», «alcanzar»).

# Secciones que no se mezclan con ninguna otra, y pares que no se mezclan entre sí. «otros» va con todas.
SECCION_SOLA = {"futbol"}
SECCIONES_INCOMPATIBLES = {frozenset({"internacionales", "ciudad"}), frozenset({"internacionales", "sindicales"})}

_PAISES_IGUALES = {"ee.uu.": "estados unidos", "eeuu": "estados unidos", "ee. uu.": "estados unidos",
                   "usa": "estados unidos", "estados unidos de america": "estados unidos",
                   "reino unido": "reino unido", "inglaterra": "reino unido"}
_SIN_PAIS = {"", "n/a", "na", "-", "desconocido", "internacional", "mundo", "varios", "global", "ninguno", "europa",
             # Fichas corridas de campo (el modelo salteó uno): el «país» trae el tipo de hecho.
             "partido", "eleccion", "sesion", "ley", "fallo", "causa", "paro", "protesta", "anuncio", "declaracion",
             "dato", "acto", "accidente", "crimen", "acuerdo", "medida", "conflicto", "otro"}


def pais_normal(p):
    if not p:
        return None
    p = unicodedata.normalize("NFKD", str(p)).encode("ascii", "ignore").decode().lower().strip()
    if p in _SIN_PAIS:
        return None
    p = re.split(r"[;,]| y ", p)[0].strip()
    if p in _SIN_PAIS:
        return None
    return _PAISES_IGUALES.get(p, p)


_FICHAS_PAIS = None
_FICHAS_PROT = None


def _nombre(x):
    return unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower().strip()


def fichas_protagonistas():
    global _FICHAS_PROT
    if _FICHAS_PROT is None:
        _FICHAS_PROT = {}
        ruta = os.environ.get("FICHAS")
        if ruta and Path(ruta).exists():
            for i, f in json.loads(Path(ruta).read_text(encoding="utf-8")).get("fichas", {}).items():
                ps = {_nombre(x) for x in (f or {}).get("protagonistas", []) if x and _nombre(x) not in _SIN_PAIS}
                if ps:
                    _FICHAS_PROT[i] = ps
    return _FICHAS_PROT


def fichas_pais():
    """País del hecho por id de nota, según las fichas (variable FICHAS)."""
    global _FICHAS_PAIS
    if _FICHAS_PAIS is None:
        _FICHAS_PAIS = {}
        ruta = os.environ.get("FICHAS")
        if ruta and Path(ruta).exists():
            for i, f in json.loads(Path(ruta).read_text(encoding="utf-8")).get("fichas", {}).items():
                q = pais_normal((f or {}).get("pais"))
                if q:
                    _FICHAS_PAIS[i] = q
    return _FICHAS_PAIS


def secciones_compatibles(a, b):
    if not a or not b or a == "otros" or b == "otros" or a == b:
        return True
    if a in SECCION_SOLA or b in SECCION_SOLA:
        return False
    return frozenset({a, b}) not in SECCIONES_INCOMPATIBLES


def _familia(seccion):
    """Clave para partir: fútbol aparte, internacionales aparte; el resto (política, economía, ciudad,
    sindicales) junto. «otros» no tiene familia: va con la parte más grande."""
    if not seccion or seccion == "otros":
        return None
    if seccion in SECCION_SOLA:
        return seccion
    # 18/12: internacionales no se parte de las nacionales: la repercusión argentina de un hecho de afuera
    # es la misma historia (la condena del Gobierno a Irán, el Papa con García Cuerva).
    return "resto"


def partir_por_seccion_y_pais(grupos):
    notas = _NOTAS_SEMANA
    paises = fichas_pais() if PARAMS.get("partir_pais") else {}
    usar_sec = bool(PARAMS.get("partir_seccion"))
    nuevos, partidos = [], 0
    for g in grupos:
        if len(g) < 2:
            nuevos.append(g)
            continue
        partes, sin_clave = {}, []
        for k in g:
            fam = _familia(notas[k].get("tema")) if usar_sec else None
            pa = paises.get(notas[k]["id"])
            if fam is None and pa is None:
                sin_clave.append(k)
                continue
            partes.setdefault((fam, pa), []).append(k)
        # Una nota sin país o sin sección va con la parte que coincide en lo que sí tiene.
        claves = list(partes)
        if len(claves) <= 1:
            nuevos.append(g)
            continue
        # Juntar partes que no se contradicen: (nacionales, None) con (nacionales, argentina), etc.
        unidas = []
        for c in sorted(claves, key=lambda c: -len(partes[c])):
            for u in unidas:
                ok = all((x is None or y is None or x == y) for x, y in zip(c, u["clave"]))
                if ok:
                    u["notas"] += partes[c]
                    u["clave"] = tuple(y if y is not None else x for x, y in zip(c, u["clave"]))
                    break
            else:
                unidas.append({"clave": c, "notas": list(partes[c])})
        if len(unidas) > 1 and paises and PARAMS.get("pais_protagonistas"):
            # 18/12: dos partes de países distintos que comparten un protagonista son la misma historia
            # (la repercusión de un hecho de afuera). Solo se separan si no comparten ninguno.
            prot = fichas_protagonistas()
            for u in unidas:
                u["prot"] = set().union(*[prot.get(notas[k]["id"], set()) for k in u["notas"]])
            juntas = [unidas[0]]
            for u in unidas[1:]:
                for j in juntas:
                    if u["clave"][0] == j["clave"][0] and u["prot"] & j["prot"]:
                        j["notas"] += u["notas"]
                        j["prot"] |= u["prot"]
                        break
                else:
                    juntas.append(u)
            unidas = juntas
        if len(unidas) == 1:
            nuevos.append(g)
            continue
        unidas[0]["notas"] += sin_clave
        nuevos += [sorted(u["notas"]) for u in unidas]
        partidos += 1
    print(f"freno: {partidos} grupos partidos por sección o país", file=sys.stderr)
    return nuevos


def filtrar_por_significado(grupos):
    """Prueba 3 del 18/12: saca de cada grupo las notas que no se parecen en significado al resto.

    Para cada nota, el parecido es el coseno entre su vector y el promedio de los vectores de las otras
    notas del grupo. Si es menor que «cohesion_significado», la nota queda sola. En un grupo de 2, si las
    dos no se parecen, se separan. No une nada: el significado de un modelo chico une por tema general
    (iteración 10), pero puede servir para ver que dos notas no cuentan lo mismo («muertos», «pone fin»)."""
    tau = float(PARAMS["cohesion_significado"])
    minimo = int(PARAMS.get("cohesion_min_notas", 2))
    E = _SIGNIFICADO
    nuevos, sacadas = [], 0
    dudosa = float(PARAMS.get("cohesion_dudosa") or 0)
    dudas, notas, solo = [], _NOTAS_SEMANA, (_solo_ids() if PARAMS.get("cohesion_dudosa") else None)
    for g in grupos:
        if len(g) < minimo:
            nuevos.append(g)
            continue
        sub = E[g]
        total = sub.sum(axis=0)
        resto = total[None, :] - sub
        resto /= np.maximum(np.linalg.norm(resto, axis=1, keepdims=True), 1e-9)
        parecido = (sub * resto).sum(axis=1)
        fuera = [g[k] for k in range(len(g)) if parecido[k] < tau]
        if len(fuera) >= len(g) - 1 and len(g) > 2:
            # Si casi todas quedan afuera, el grupo no tiene centro claro: se conserva el núcleo más parecido.
            orden = np.argsort(-parecido, kind="stable")
            fuera = [g[k] for k in orden[2:] if parecido[k] < tau]
        if dudosa > tau and len(g) > 2:
            dudas += [(g, g[k]) for k in range(len(g)) if tau <= parecido[k] < dudosa and g[k] not in fuera
                      and (solo is None or any(notas[i]["id"] in solo for i in g))]
        quedan = [i for i in g if i not in fuera]
        nuevos.append(quedan)
        nuevos += _reagrupar(fuera)
        sacadas += len(fuera)
    if dudas:
        # 19/12, paso 2: el juez decide solo las notas dudosas (nota contra el resto de su grupo).
        from agrupador import editor
        pares = [([notas[k]], [notas[i] for i in g if i != k], None, None) for g, k in dudas]
        resp = editor.decidir_lote_corto(pares, int(PARAMS.get("editor_lote", 20)))
        editor.guardar_cache()
        no = {k for (g, k), r in zip(dudas, resp) if r is False}
        print(f"editor: dudosas, {len(dudas)} notas, {len(no)} sacadas por el juez", file=sys.stderr)
        if no:
            nuevos2 = []
            for q in nuevos:
                sale = [i for i in q if i in no]
                nuevos2.append([i for i in q if i not in no])
                nuevos2 += _reagrupar(sale)
            nuevos = nuevos2
            sacadas += len(no)
    print(f"significado: {sacadas} notas sacadas de sus grupos (umbral {tau})", file=sys.stderr)
    return [g for g in nuevos if g]


def _reagrupar(fuera):
    """19/12: las notas que salen de un mismo grupo y se parecen entre sí («reagrupar_sacadas») forman su
    propio grupo, en lugar de quedar sueltas (Francia salía del grupo de Zelenski y se perdía)."""
    umbral = float(PARAMS.get("reagrupar_sacadas") or 0)
    if not umbral or len(fuera) < 2:
        return [[i] for i in fuera]
    E = _SIGNIFICADO
    padre = {i: i for i in fuera}

    def raiz(i):
        while padre[i] != i:
            i = padre[i]
        return i
    for x, i in enumerate(fuera):
        for j in fuera[x + 1:]:
            if float(E[i] @ E[j]) >= umbral:
                padre[raiz(i)] = raiz(j)
    partes = {}
    for i in fuera:
        partes.setdefault(raiz(i), []).append(i)
    return list(partes.values())


def _solo_ids():
    """En la evaluación, el editor pregunta solo por los grupos con notas de los casos."""
    ruta = os.environ.get("EDITOR_SOLO_IDS")
    return set(json.loads(Path(ruta).read_text(encoding="utf-8"))) if ruta else None


def editar_en_lotes(grupos, tiempos):
    """Iteración 15 (14/12): lo mismo que editar() (separar y unir, con la v4), pero primero junta todas
    las preguntas y las manda en lotes. Como las uniones se deciden juntas, un par se pregunta aunque
    otra unión ya lo hubiera resuelto. No tiene la revisión nota por nota."""
    from sklearn.preprocessing import normalize
    from agrupador import editor
    solo = _solo_ids()
    notas = _NOTAS_SEMANA
    editor.VERSION = PARAMS.get("editor_version", "v4")
    tam = int(PARAMS["editor_lote"])

    def relevante(g):
        return solo is None or any(notas[i]["id"] in solo for i in g)

    def centrales(g):
        if len(g) <= 4:
            return None
        sub = normalize(_VECTORES[g])
        c = normalize(np.asarray(sub.mean(axis=0)))[0]
        return [notas[g[int(k)]] for k in np.argsort(-(sub @ c), kind="stable")[:2]]

    def describir_para(i, g):
        """16/12: al preguntar por una nota suelta, el grupo se describe con sus 2 notas más parecidas a esa
        nota y su nota más representativa. Si no, un grupo grande se ve como su parte más nueva (el acto de
        Milei en el BCRA) y el juez no le junta la crítica a la reforma de la Carta Orgánica."""
        if not PARAMS.get("editor_parecidas"):
            return centrales(g)
        sub = normalize(_VECTORES[g])
        orden = np.argsort(-(sub @ normalize(_VECTORES[i]).T).toarray().ravel(), kind="stable")[:2]
        return [notas[g[int(k)]] for k in orden] + (centrales(g) or [])[:1]
    # 1. Separar: una nota internacional en un grupo de notas nacionales.
    consultas = []
    for gi, g in enumerate(grupos):
        inter = [i for i in g if notas[i]["tema"] == "internacionales"]
        resto = [i for i in g if notas[i]["tema"] != "internacionales"]
        if inter and len(inter) < len(resto) and len(g) >= 3 and relevante(g):
            mayoria = [notas[j] for j in g if j not in inter]
            consultas += [(gi, i, ([notas[i]], mayoria, None, centrales([j for j in g if j not in inter])))
                          for i in inter]
    fuera = set()
    decidir = editor.decidir_lote_corto if PARAMS.get("editor_formato") == "corto" else editor.decidir_lote
    if consultas:
        r = decidir([c[2] for c in consultas], tam)
        fuera = {i for (gi, i, _), x in zip(consultas, r) if x is False}
    nuevos = []
    for g in grupos:
        quedan = [i for i in g if i not in fuera]
        if quedan:
            nuevos.append(quedan)
    nuevos += [[i] for i in sorted(fuera)]
    grupos = nuevos
    # 2. Unir: pares de grupos parecidos dentro de la ventana. (16/12: centros dispersos; densos no entraban
    # en memoria con todos los grupos de la semana.)
    import scipy.sparse as sp
    _f = np.concatenate([[k] * len(g) for k, g in enumerate(grupos)])
    _c = np.concatenate([g for g in grupos])
    C = normalize(sp.csr_matrix((np.ones(len(_c)), (_f, _c)), shape=(len(grupos), _VECTORES.shape[0])) @ _VECTORES)
    S = (C @ C.T).toarray()
    np.fill_diagonal(S, 0.0)
    ventana = PARAMS["ventana_horas"] * 3600
    ini = [min(tiempos[i] for i in g) for g in grupos]
    fin = [max(tiempos[i] for i in g) for g in grupos]
    pares = []
    for k in range(len(grupos)):
        if not relevante(grupos[k]):
            continue
        for j in np.argsort(-S[k])[:PARAMS["editor_vecinos"]]:
            j = int(j)
            if S[k, j] < PARAMS["editor_min"] or (min(k, j), max(k, j)) in pares:
                continue
            if ini[k] - fin[j] > ventana or ini[j] - fin[k] > ventana:
                continue
            pares.append((min(k, j), max(k, j)))
    padre = list(range(len(grupos)))

    def raiz(k):
        while padre[k] != k:
            padre[k] = padre[padre[k]]
            k = padre[k]
        return k
    if pares:
        r = decidir([([notas[i] for i in grupos[a]], [notas[i] for i in grupos[b]],
                                  centrales(grupos[a]), centrales(grupos[b])) for a, b in pares], tam)
        for (a, b), x in zip(pares, r):
            if x:
                padre[raiz(b)] = raiz(a)
    unidos = defaultdict(list)
    for k, g in enumerate(grupos):
        unidos[raiz(k)].extend(g)
    final = list(unidos.values())
    # 3. Iteración 19 (16/12): nota por nota, en lotes. Las notas de los grupos chicos (hasta
    # «editor_chico» notas, sueltas incluidas) se preguntan contra los grupos grandes más parecidos; cada
    # una se muda al primero en que el juez dice que sí. Es la 14d, que nunca se midió completa.
    if PARAMS.get("editor_notas") and len(final) > 1:
        chico = int(PARAMS.get("editor_chico", 3))
        import scipy.sparse as sp
        filas = np.concatenate([[k] * len(g) for k, g in enumerate(final)])
        cols = np.concatenate([g for g in final])
        M = sp.csr_matrix((np.ones(len(cols)), (filas, cols)), shape=(len(final), _VECTORES.shape[0]))
        C2 = normalize(M @ _VECTORES)          # centros como matriz dispersa (16/12: densa no entraba en memoria)
        # 16/12: los candidatos salen también por nombres propios. Sin nombres, «Quién fue Mario Santucho»
        # se parecía más a un grupo de fútbol que al de Santucho.
        N2 = normalize(M @ _VECTORES_NOMBRES) if _VECTORES_NOMBRES is not None else None
        grande = np.array([len(g) > chico for g in final])
        ini2 = [min(tiempos[i] for i in g) for g in final]
        fin2 = [max(tiempos[i] for i in g) for g in final]
        k_nota = int(PARAMS.get("editor_vecinos_nota", 2))
        consultas, sim_nota = [], {}
        for k, g in enumerate(final):
            if len(g) > chico or not relevante(g):
                continue
            for i in g:
                if i in _PARTIDOS_POR_FICHA:
                    continue
                s = np.where(grande, (C2 @ normalize(_VECTORES[i]).T).toarray().ravel(), -1.0)
                cand = [int(j) for j in np.argsort(-s)[:k_nota] if s[j] >= PARAMS.get("editor_min_nota", 0.15)]
                if N2 is not None and PARAMS.get("editor_min_nota_nombres"):
                    sn = np.where(grande, (N2 @ normalize(_VECTORES_NOMBRES[i]).T).toarray().ravel(), -1.0)
                    cand += [int(j) for j in np.argsort(-sn)[:k_nota]
                             if sn[j] >= PARAMS["editor_min_nota_nombres"] and int(j) not in cand]
                if os.environ.get("EDITOR_DEPURAR"):
                    print(f"  nota {notas[i]['id']} ({len(g)}): candidatos "
                          f"{[(round(float(s[j]), 3), notas[final[j][0]]['titulo'][:40]) for j in cand]} "
                          f"| {notas[i]['titulo'][:60]}", file=sys.stderr)
                for j in cand:
                    if tiempos[i] < ini2[j] - ventana or tiempos[i] > fin2[j] + ventana:
                        continue
                    if s[j] < PARAMS.get("editor_min_nota_texto", 0.0):
                        continue
                    sim_nota[(i, j)] = float(s[j])
                    consultas.append((i, j, ([notas[i]], [notas[x] for x in final[j]], None, describir_para(i, final[j]))))
        movidas = {}
        if consultas:
            r = decidir([c[2] for c in consultas], tam)
            for (i, j, _), x in zip(consultas, r):
                if x and i not in movidas:
                    movidas[i] = j
        if os.environ.get("EDITOR_DEPURAR"):
            for i, j in movidas.items():
                print(f"  mudada ({sim_nota.get((i, j), 0):.3f}): {notas[i]['titulo'][:70]} → grupo de {len(final[j])}: {notas[final[j][0]]['titulo'][:60]}",
                      file=sys.stderr)
        if movidas:
            nuevos = [[i for i in g if i not in movidas] for g in final]
            for i, j in movidas.items():
                nuevos[j].append(i)
            final = [g for g in nuevos if g]
        print(f"editor: nota por nota, {len(consultas)} preguntas, {len(movidas)} notas mudadas", file=sys.stderr)
    # 4. Iteración 20 (16/12): notas fuera de lugar. Una nota que se parece claramente más al centro de otro
    # grupo grande que al de su propio grupo (sin ella) se pregunta contra ese grupo; si el juez dice que sí,
    # se muda. Cubre notas metidas en grupos mezclados de cualquier tamaño («La UBA canceló el homenaje»
    # dentro del grupo de la mesa política) y no toca los grupos coherentes. Las notas de partidos por
    # ficha no se mueven.
    if PARAMS.get("editor_fuera") and len(final) > 1:
        import scipy.sparse as sp
        V = normalize(_VECTORES)
        filas = np.concatenate([[k] * len(g) for k, g in enumerate(final)])
        cols = np.concatenate([g for g in final])
        M = sp.csr_matrix((np.ones(len(cols)), (filas, cols)), shape=(len(final), V.shape[0]))
        S = (M @ V).tocsr()
        norma2 = np.asarray(S.multiply(S).sum(axis=1)).ravel()
        tam_f = np.array([len(g) for g in final])
        grande = tam_f > int(PARAMS.get("editor_chico", 3))
        ini2 = [min(tiempos[i] for i in g) for g in final]
        fin2 = [max(tiempos[i] for i in g) for g in final]
        fijas = set(_PARTIDOS_POR_FICHA)
        consultas, sim_fuera = [], {}
        # 16/12: nombres exclusivos. Si la mayoría de las notas de la semana que nombran a alguien («Santucho»,
        # «Carta Orgánica») está en un grupo grande, una nota con ese nombre que quedó en otro grupo se pregunta
        # contra él. Los nombres repartidos entre muchas historias (el Papa, Messi, Trump) no cuentan.
        exclusivo = {}
        if PARAMS.get("editor_exclusivos") and _VECTORES_NOMBRES is not None:
            B = (_VECTORES_NOMBRES > 0).astype(float).tocsc()
            cuentas = (M @ B).tocsc()                                   # grupos × nombres
            total = np.asarray(B.sum(axis=0)).ravel()
            maximo = np.asarray(cuentas.max(axis=0).todense()).ravel()
            donde = np.asarray(cuentas.argmax(axis=0)).ravel()
            parte_min = PARAMS.get("editor_exclusivos_parte", 0.6)
            for col in np.nonzero((total >= 4) & (maximo >= 3) & (maximo >= parte_min * np.maximum(total, 1)))[0]:
                gk = int(donde[col])
                if grande[gk]:
                    exclusivo[int(col)] = (gk, maximo[col] / total[col])
        for k, g in enumerate(final):
            if not relevante(g):
                continue
            for i in g:
                if i in fijas:
                    continue
                d = (S @ V[i].T).toarray().ravel()                    # v_i · S_k
                propio = d[k]
                if tam_f[k] > 1:
                    cos_propio = (propio - 1.0) / np.sqrt(max(norma2[k] - 2 * propio + 1.0, 1e-12))
                else:
                    cos_propio = 0.0
                c = np.where(grande, d / np.sqrt(np.maximum(norma2, 1e-12)), -1.0)
                c[k] = -1.0
                j = int(c.argmax())
                if c[j] < PARAMS.get("editor_fuera_min", 0.15) or c[j] < cos_propio + PARAMS.get("editor_fuera_margen", 0.05):
                    j = None
                    if exclusivo:
                        for col in _VECTORES_NOMBRES[i].indices:
                            gk = exclusivo.get(int(col), (None,))[0]
                            if gk is not None and gk != k and c[gk] >= PARAMS.get("editor_exclusivos_texto", 0.0):
                                j = gk
                                break
                    if j is None:
                        continue
                if tiempos[i] < ini2[j] - ventana or tiempos[i] > fin2[j] + ventana:
                    continue
                sim_fuera[(i, j)] = (round(float(cos_propio), 3), round(float(max(c[j], 0)), 3))
                consultas.append((i, j, ([notas[i]], [notas[x] for x in final[j]], None, describir_para(i, final[j]))))
        movidas = {}
        if os.environ.get("EDITOR_DEPURAR"):
            for i, j, _ in consultas:
                print(f"  pregunta fuera de lugar {sim_fuera[(i, j)]}: {notas[i]['titulo'][:70]} → "
                      f"{notas[final[j][0]]['titulo'][:50]}", file=sys.stderr)
        if consultas:
            r = decidir([c[2] for c in consultas], tam)
            for (i, j, _), x in zip(consultas, r):
                if x and i not in movidas:
                    movidas[i] = j
        if os.environ.get("EDITOR_DEPURAR"):
            for i, j in movidas.items():
                print(f"  fuera de lugar {sim_fuera[(i, j)]}: {notas[i]['titulo'][:70]} → grupo de {len(final[j])}: "
                      f"{notas[final[j][0]]['titulo'][:50]}", file=sys.stderr)
        if movidas:
            nuevos = [[i for i in g if i not in movidas] for g in final]
            for i, j in movidas.items():
                nuevos[j].append(i)
            final = [g for g in nuevos if g]
        print(f"editor: fuera de lugar, {len(consultas)} preguntas, {len(movidas)} notas mudadas", file=sys.stderr)
    editor.guardar_cache()
    print(f"editor: {editor.preguntas} preguntas, {editor.nuevas} nuevas, {editor.pedidos} pedidos, {editor.reusadas} reusadas", file=sys.stderr)
    return final


def editar(grupos, tiempos):
    """Iteración 11 (13/12): el modelo decide los casos dudosos (agrupador/editor.py)."""
    if int(PARAMS.get("editor_lote") or 0) > 1:
        return editar_en_lotes(grupos, tiempos)
    from sklearn.preprocessing import normalize
    from agrupador import editor
    solo = _solo_ids()
    notas = _NOTAS_SEMANA

    def relevante(g):
        return solo is None or any(notas[i]["id"] in solo for i in g)
    tope = PARAMS["editor_max_llamadas"]
    editor.VERSION = PARAMS.get("editor_version", "v3")
    editor.CLAVE = PARAMS.get("editor_clave", "descripcion")
    v4 = editor.VERSION != "v3"

    def centrales(g):
        """v4: las 2 notas más parecidas al centro del grupo (solo en grupos de más de 4 notas)."""
        if not v4 or len(g) <= 4:
            return None
        sub = normalize(_VECTORES[g])
        c = normalize(np.asarray(sub.mean(axis=0)))[0]
        orden = np.argsort(-(sub @ c), kind="stable")[:2]
        return [notas[g[int(k)]] for k in orden]
    # 1. Separar: una nota internacional en un grupo mayormente nacional (o al revés).
    nuevos = []
    for g in grupos:
        inter = [i for i in g if notas[i]["tema"] == "internacionales"]
        resto = [i for i in g if notas[i]["tema"] != "internacionales"]
        # Solo una nota internacional en un grupo de notas nacionales (Francia en la recesión). Al
        # revés partía temas internacionales que una nota nacional también cuenta (13/12).
        minoria = inter if 0 < len(inter) < len(resto) else []
        if minoria and len(g) >= 3 and relevante(g):
            mayoria = [i for i in g if i not in minoria]
            fuera = [i for i in minoria
                     if editor.mismo_asunto([notas[i]], [notas[j] for j in mayoria], tope) is False]
            if fuera:
                nuevos.append([i for i in g if i not in fuera])
                nuevos.extend([[i] for i in fuera])
                continue
        nuevos.append(g)
    grupos = nuevos
    # 1b. Componer (iteración 12): un grupo mezclado se ordena por asunto.
    if PARAMS.get("editor_componer"):
        nuevos = []
        for g in grupos:
            if len(g) >= 4 and relevante(g):
                sub = _VECTORES[g]
                M = (sub @ sub.T).toarray()
                cohesion = (M.sum() - np.trace(M)) / (len(g) * (len(g) - 1))
                if cohesion < PARAMS["editor_cohesion"]:
                    partes = editor.componer([notas[i] for i in g], tope)
                    if partes and len(partes) > 1:
                        nuevos.extend([[g[k] for k in parte] for parte in partes])
                        continue
            nuevos.append(g)
        grupos = nuevos
    # 2. Unir: pares de grupos parecidos dentro de la ventana. (16/12: centros dispersos; densos no entraban
    # en memoria con todos los grupos de la semana.)
    import scipy.sparse as sp
    _f = np.concatenate([[k] * len(g) for k, g in enumerate(grupos)])
    _c = np.concatenate([g for g in grupos])
    C = normalize(sp.csr_matrix((np.ones(len(_c)), (_f, _c)), shape=(len(grupos), _VECTORES.shape[0])) @ _VECTORES)
    S = (C @ C.T).toarray()
    np.fill_diagonal(S, 0.0)
    ventana = PARAMS["ventana_horas"] * 3600
    ini = [min(tiempos[i] for i in g) for g in grupos]
    fin = [max(tiempos[i] for i in g) for g in grupos]
    padre = list(range(len(grupos)))

    def raiz(k):
        while padre[k] != k:
            padre[k] = padre[padre[k]]
            k = padre[k]
        return k
    por_nota = bool(PARAMS.get("editor_notas"))
    chico = PARAMS.get("editor_chico", 3)

    for k in range(len(grupos)):
        if not relevante(grupos[k]):
            continue
        for j in np.argsort(-S[k])[:PARAMS["editor_vecinos"]]:
            j = int(j)
            if S[k, j] < PARAMS["editor_min"] or raiz(j) == raiz(k):
                continue
            if ini[k] - fin[j] > ventana or ini[j] - fin[k] > ventana:
                continue
            if editor.mismo_asunto([notas[i] for i in grupos[k]], [notas[i] for i in grupos[j]], tope,
                                   centrales(grupos[k]), centrales(grupos[j])):
                padre[raiz(j)] = raiz(k)
    # 2b. Iteración 14: los grupos chicos que quedaron solos se revisan nota por nota contra los grupos
    # grandes más parecidos. Así una nota de un asunto grande que quedó pegada a otra por una palabra
    # («duras críticas», «conducción») se va a su historia, y la otra queda sola. Solo hacia grupos
    # grandes: entre grupos chicos, las notas se cruzaban y quedaban grupos de un solo diario (14c).
    movidas = {}
    if por_nota:
        miembros = Counter(raiz(k) for k in range(len(grupos)))
        grande = np.array([len(g) > chico for g in grupos])
        for k in range(len(grupos)):
            if len(grupos[k]) > chico or miembros[raiz(k)] > 1 or not relevante(grupos[k]):
                continue
            for i in grupos[k]:
                s = np.where(grande, C @ normalize(_VECTORES[i]).toarray().ravel(), 0.0)
                for j in np.argsort(-s)[:PARAMS["editor_vecinos_nota"]]:
                    j = int(j)
                    if s[j] < PARAMS["editor_min_nota"]:
                        break
                    if tiempos[i] < ini[j] - ventana or tiempos[i] > fin[j] + ventana:
                        continue
                    if editor.mismo_asunto([notas[i]], [notas[x] for x in grupos[j]], tope,
                                           None, centrales(grupos[j])):
                        movidas[i] = j
                        break
    unidos = defaultdict(list)
    for k, g in enumerate(grupos):
        unidos[raiz(k)].extend(i for i in g if i not in movidas)
    for i, j in movidas.items():
        unidos[raiz(j)].append(i)
    editor.guardar_cache()
    print(f"editor: {editor.preguntas} preguntas, {editor.nuevas} nuevas, {editor.llamadas} al modelo", file=sys.stderr)
    return list(unidos.values())



_PARTIDOS_POR_FICHA = set()   # notas que la regla de partidos por ficha juntó (el editor no las mueve)

_GENERICAS_EQUIPO = {"club", "atletico", "deportivo", "sportivo", "ca", "cd", "racing club", "de", "la", "el", "los",
                     "seleccion", "real", "fc", "sc"}


def clave_equipo(nombre):
    """«Gimnasia de Mendoza» y «Gimnasia (M)» → «gimnasia»; «Rosario Central» → «rosario»."""
    for w in normalizar(nombre).replace("(", " ").split():
        if w not in _GENERICAS_EQUIPO and len(w) > 2:
            return w
    return normalizar(nombre)


def partidos_por_ficha(grupos, tiempos):
    """Iteración 18 (15/12): dos partidos distintos del mismo torneo no son la misma historia, y la previa
    y el resultado de un partido sí. Las notas que la ficha marca como partido de los mismos dos equipos
    se juntan (dentro de la ventana) en un grupo propio."""
    ruta = os.environ.get("FICHAS")
    if not ruta or not Path(ruta).exists():
        return grupos
    fichas = json.loads(Path(ruta).read_text(encoding="utf-8")).get("fichas", {})
    notas = _NOTAS_SEMANA
    pareja = {}
    for k, n in enumerate(notas):
        f = fichas.get(n["id"])
        if f and f.get("tipo") == "partido" and len(f.get("protagonistas", [])) >= 2:
            pareja[k] = tuple(sorted({clave_equipo(x) for x in f["protagonistas"][:2]}))
    por_pareja = defaultdict(list)
    for k, p in pareja.items():
        if len(p) == 2:
            por_pareja[p].append(k)
    ventana = PARAMS["ventana_horas"] * 3600
    mover = {}
    nuevos_grupos = []
    for p, ks in por_pareja.items():
        ks.sort(key=lambda k: tiempos[k])
        tramo = [ks[0]]
        for k in ks[1:] + [None]:
            if k is not None and tiempos[k] - tiempos[tramo[0]] <= ventana:
                tramo.append(k)
                continue
            if len(tramo) >= 2:
                nuevos_grupos.append(tramo)
                for x in tramo:
                    mover[x] = len(nuevos_grupos) - 1
            tramo = [k] if k is not None else []
    _PARTIDOS_POR_FICHA.clear()
    if not mover:
        return grupos
    _PARTIDOS_POR_FICHA.update(mover)
    salida = [[i for i in g if i not in mover] for g in grupos]
    # El grupo nuevo se queda con el resto de su grupo de origen si ahí son mayoría (la previa sin ficha).
    print(f"partidos por ficha: {len(nuevos_grupos)} grupos, {len(mover)} notas", file=sys.stderr)
    return [g for g in salida if g] + nuevos_grupos


def reubicar(grupos, tiempos):
    """Iteración 17 (15/12): una nota que quedó en un grupo armado por una palabra en común («duras
    críticas», «conducción») o en un grupo grande mezclado se muda al grupo cuyo centro más se le parece,
    si le queda claramente más cerca que el centro de su propio grupo sin ella. Solo hacia grupos de 2 o
    más notas y dentro de la ventana."""
    import scipy.sparse as sp
    V = _VECTORES
    n, G = V.shape[0], len(grupos)
    grupo_de = np.empty(n, dtype=int)
    for k, g in enumerate(grupos):
        grupo_de[g] = k
    M = sp.csr_matrix((np.ones(n), (grupo_de, np.arange(n))), shape=(G, n))
    S = (M @ V).tocsr()
    norma2 = np.asarray(S.multiply(S).sum(axis=1)).ravel()
    norma = np.sqrt(norma2)
    D = np.asarray((V @ S.T).todense())                      # v_i · S_k
    tam = np.array([len(g) for g in grupos])
    t = np.asarray(tiempos)
    ini = np.array([min(tiempos[i] for i in g) for g in grupos])
    fin = np.array([max(tiempos[i] for i in g) for g in grupos])
    ventana = PARAMS["ventana_horas"] * 3600
    filas = np.arange(n)
    propio = D[filas, grupo_de]
    resto2 = np.maximum(norma2[grupo_de] - 2 * propio + 1.0, 1e-12)
    cos_propio = np.where(tam[grupo_de] > 1, (propio - 1.0) / np.sqrt(resto2), 0.0)
    C = D / np.maximum(norma, 1e-12)[None, :]
    C[filas, grupo_de] = -1.0
    C[:, tam < 2] = -1.0
    lejos = (t[:, None] < ini[None, :] - ventana) | (t[:, None] > fin[None, :] + ventana)
    C[lejos] = -1.0
    mejor = C.argmax(axis=1)
    cos_mejor = C[filas, mejor]
    mover = (cos_mejor >= PARAMS["reubicar_min"]) & (cos_mejor >= cos_propio + PARAMS["reubicar_margen"])
    if PARAMS.get("reubicar_max_origen"):
        mover &= tam[grupo_de] <= PARAMS["reubicar_max_origen"]
    nuevos = [list(g) for g in grupos]
    for i in np.nonzero(mover)[0]:
        nuevos[grupo_de[i]].remove(int(i))
        nuevos[mejor[i]].append(int(i))
    print(f"reubicar: {int(mover.sum())} notas", file=sys.stderr)
    return [g for g in nuevos if g]


def adjuntar_sueltas(grupos, tiempos, umbral):
    """Iteración 8 (12/12): un grupo de un solo diario no llega a ser tema y sus notas se pierden (las de
    contexto de Santucho, las sueltas de la Carta Orgánica). Se pega al grupo de dos diarios o más cuyo
    centro más se le parezca, si llega al umbral y está dentro de la ventana."""
    from sklearn.preprocessing import normalize
    diarios = [len({_DIARIOS[i] for i in g}) for g in grupos]
    grandes = [k for k, d in enumerate(diarios) if d >= 2]
    if not grandes:
        return grupos
    C = normalize(np.vstack([np.asarray(_VECTORES[grupos[k]].mean(axis=0)) for k in range(len(grupos))]))
    ventana = PARAMS["ventana_horas"] * 3600
    destino = {}
    for k, d in enumerate(diarios):
        if d >= 2:
            continue
        mejor, sim_mejor = None, umbral
        t0, t1 = min(tiempos[i] for i in grupos[k]), max(tiempos[i] for i in grupos[k])
        for j in grandes:
            u0, u1 = min(tiempos[i] for i in grupos[j]), max(tiempos[i] for i in grupos[j])
            if t0 - u1 > ventana or u0 - t1 > ventana:
                continue
            v = float(C[k] @ C[j])
            if v >= sim_mejor:
                mejor, sim_mejor = j, v
        if mejor is not None:
            destino[k] = mejor
    salida = {j: list(grupos[j]) for j in range(len(grupos)) if j not in destino}
    for k, j in destino.items():
        salida[j].extend(grupos[k])
    return list(salida.values())


def unir_por_nombres_y_asunto(grupos, tiempos):
    """Segunda pasada doble (11/12): une dos grupos solo si sus centros comparten los nombres propios Y
    lo que cuentan. Así un asunto que evoluciona se junta (Santucho, la Carta Orgánica con Redrado), pero
    un mismo protagonista con asuntos distintos no (el Papa)."""
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform
    from sklearn.preprocessing import normalize
    def centros(V):
        return normalize(np.vstack([np.asarray(V[g].mean(axis=0)) for g in grupos]))
    Cn, Cc = centros(_VECTORES_NOMBRES), centros(_VECTORES_COMUN)
    s = np.minimum((Cn @ Cn.T) / PARAMS["centro_nombres"], (Cc @ Cc.T) / PARAMS["centro_comun"])
    ini = np.array([min(tiempos[i] for i in g) for g in grupos])
    fin = np.array([max(tiempos[i] for i in g) for g in grupos])
    ventana = PARAMS["ventana_horas"] * 3600
    s[(ini[:, None] - fin[None, :] > ventana) | (ini[None, :] - fin[:, None] > ventana)] = 0.0
    dist = 1.0 - np.clip(s, 0.0, 1.0)
    np.fill_diagonal(dist, 0.0)
    etiquetas = fcluster(linkage(squareform(dist, checks=False), method="complete"), t=1e-9, criterion="distance")
    unidos = defaultdict(list)
    for g, e in zip(grupos, etiquetas):
        unidos[e].extend(g)
    return list(unidos.values())


def unir_por_centro(grupos, tiempos, umbral):
    """Segunda pasada (11/12): un asunto que evoluciona se parte en pedazos parecidos entre sí. Se unen
    los grupos cuyos centros (promedio de sus notas) se parecen, por promedio y dentro de la ventana."""
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform
    from sklearn.preprocessing import normalize
    V = _VECTORES_COMPLETOS if PARAMS.get("centroide_con_nombres") else _VECTORES
    C = normalize(np.vstack([np.asarray(V[g].mean(axis=0)) for g in grupos]))
    sim_c = C @ C.T
    ini = np.array([min(tiempos[i] for i in g) for g in grupos])
    fin = np.array([max(tiempos[i] for i in g) for g in grupos])
    ventana = PARAMS["ventana_horas"] * 3600
    separados = (ini[:, None] - fin[None, :] > ventana) | (ini[None, :] - fin[:, None] > ventana)
    sim_c[separados] = 0.0
    dist = 1.0 - np.clip(sim_c, 0.0, 1.0)
    np.fill_diagonal(dist, 0.0)
    etiquetas = fcluster(linkage(squareform(dist, checks=False), method="average"), t=1.0 - umbral, criterion="distance")
    unidos = defaultdict(list)
    for g, e in zip(grupos, etiquetas):
        unidos[e].extend(g)
    return list(unidos.values())


def podar(g, sim):
    """Saca las notas que entraron a un grupo chico por un solo lazo débil (encadenamiento).
    Ej.: «La política argentina ante la inteligencia artificial» se unía a «Tether invierte en Lemon…
    y la apuesta por la inteligencia artificial» y, por esa nota, a las demás de Lemon."""
    g, fuera = list(g), []
    while 3 <= len(g) <= PARAMS["poda_max_grupo"]:
        sub = sim[np.ix_(g, g)]
        otros = [np.delete(sub[k], k) for k in range(len(g))]
        cand = [k for k in range(len(g)) if (otros[k] < PARAMS["poda_cero"]).any()]
        if not cand:
            break
        k = min(cand, key=lambda k: otros[k].max())
        if otros[k].max() >= PARAMS["umbral"] + PARAMS["poda_margen"]:
            break
        fuera.append(g.pop(k))
    return g, fuera


def agrupar(indices, sim, tiempos, umbral):
    if PARAMS.get("metodo") == "promedio":
        return grupos_promedio(indices, sim, tiempos, PARAMS["umbral_promedio"])
    salida = []
    for g in componentes(indices, sim, tiempos, umbral):
        if len(g) > PARAMS["max_grupo"] and umbral < 0.9:
            salida.extend(agrupar(g, sim, tiempos, umbral + PARAMS["umbral_paso"]))
        else:
            queda, fuera = podar(g, sim)
            salida.append(queda)
            salida.extend([i] for i in fuera)
    return salida


def peso_jerarquia(n):
    p = n.get("home_mejor_pos")
    w = 0.0
    if p:
        w = 1.0 if p <= 3 else 0.7 if p <= 10 else 0.4 if p <= 25 else 0.15
    if n.get("edicion_impresa"):
        w = max(w, 0.8)
    return w


def puntuar(notas):
    diarios = {n["diario"] for n in notas}
    dias = {n["dia"] for n in notas}
    conv = (0.55 * min(len(diarios) / 6, 1) + 0.25 * min(len(dias) / 4, 1)
            + 0.20 * min(math.log1p(len(notas)) / math.log1p(15), 1))
    por_diario = defaultdict(float)
    for n in notas:
        por_diario[n["diario"]] = max(por_diario[n["diario"]], peso_jerarquia(n))
    jer = min(sum(por_diario.values()) / 4, 1)
    total = PARAMS["peso_convergencia"] * conv + PARAMS["peso_jerarquia"] * jer
    return round(100 * total), round(100 * conv), round(100 * jer)


def resumen_nota(n):
    return {k: n.get(k) for k in ("id", "diario", "titulo", "bajada", "url", "fecha", "edicion_impresa", "home_mejor_pos")}


_CFG_FUENTES = yaml.safe_load((CONFIG / "fuentes.yaml").read_text(encoding="utf-8")) or {}
CLIMA_PRINCIPAL = _CFG_FUENTES.get("clima_tema_principal", [])
CLIMA_EXTERIOR = _CFG_FUENTES.get("clima_exterior", [])
CLIMA_ARGENTINA = _CFG_FUENTES.get("clima_argentina", [])


def clima_de_afuera(titulo, tema=None):
    """Si una nota de clima habla del clima de otro país (2/12: «Alerta extrema en Australia…»)."""
    t = normalizar(titulo)
    return bool((tema == "internacionales" or coincidencias(t, CLIMA_EXTERIOR))
                and not coincidencias(t, CLIMA_ARGENTINA))


def categoria_servicio(titulo, categorias, tema=None):
    """Categoría de servicio de una nota (dolar, clima, cotizaciones, pagos…) o None."""
    t = normalizar(titulo)
    for cat, patrones in categorias.items():
        if coincidencias(t, patrones):
            if cat == "clima" and ":" in titulo:
                antes = normalizar(titulo.split(":", 1)[0])
                if not (coincidencias(antes, CLIMA_PRINCIPAL) or coincidencias(antes, patrones)):
                    continue  # «Llega la Noche de los Templos: cómo estará el clima» trata de otra cosa
            if cat == "clima" and clima_de_afuera(titulo, tema):
                continue  # el clima de otro país es una noticia más, no una nota de servicio
            return cat
    return None


# «Tu día»: paros y transporte agrupados por asunto, con un estado.
GREMIOS = {"uta": "UTA", "ate": "ATE", "la fraternidad": "La Fraternidad", "cgt": "CGT", "cta": "CTA",
           "uom": "UOM", "camioneros": "Camioneros", "bancarios": "Bancarios", "la bancaria": "La Bancaria",
           "aeronavegantes": "Aeronavegantes", "apla": "APLA", "ctera": "CTERA", "suteba": "SUTEBA", "ute": "UTE",
           "metrodelegados": "Metrodelegados", "conadu": "CONADU", "fedun": "FEDUN", "utedyc": "UTEDYC",
           "gremios universitarios": "Gremios universitarios", "docentes universitarios": "Docentes universitarios",
           "docentes": "Docentes", "medicos": "Médicos", "residentes": "Residentes", "enfermeros": "Enfermeros"}
# «Antes de salir» (decisión de Nico del 27/11): solo lo que afecta el tránsito o el transporte de
# pasajeros. Un paro entra si toca el transporte (p. ej. ATE en los aeropuertos); los demás no.
SERVICIOS = {"colectivos": "colectivos", "colectivo": "colectivos", "trenes": "trenes", "tren": "trenes",
             "subte": "subte", "subtes": "subte", "premetro": "subte", "vuelos": "vuelos", "aeroparque": "vuelos",
             "ezeiza": "vuelos", "aeropuerto": "vuelos", "aeropuertos": "vuelos", "aerolineas": "vuelos",
             "controladores aereos": "vuelos", "autopista": "tránsito", "autopistas": "tránsito", "panamericana": "tránsito",
             "general paz": "tránsito", "riccheri": "tránsito", "accesos": "tránsito", "acceso oeste": "tránsito",
             "puente": "tránsito", "peajes": "tránsito", "transito": "tránsito", "calles": "tránsito",
             "avenida": "tránsito", "9 de julio": "tránsito", "taxis": "taxis", "transporte": "transporte"}
AFECTA_TRANSITO = ["paro", "paros", "huelga", "medida de fuerza", "asamblea", "cortes", "corte", "corte total",
                   "corte parcial", "cortaran", "cerraran", "cierre", "cierres", "desvio", "desvios",
                   "interrupcion", "sin servicio", "servicio reducido", "piquete", "demoras",
                   "cancelaciones", "cancelados", "funcionan con normalidad", "funciona con normalidad"]
# Los cortes de calles y rutas cuentan solo en el AMBA; los paros de colectivos, trenes, subte o vuelos, siempre.
TRANSITO_LOCAL = {"autopista", "autopistas", "puente", "peajes", "transito", "calles", "avenida", "accesos"}
MARCAS_AMBA = ["caba", "amba", "conurbano", "ciudad de buenos aires", "porteno", "portenos", "gran buenos aires",
               "lugones", "dellepiane", "25 de mayo", "perito moreno", "illia", "riccheri", "general paz",
               "panamericana", "acceso oeste", "acceso norte", "acceso sur", "buen ayre", "9 de julio",
               "puente pueyrredon", "la plata", "constitucion", "retiro", "once"]
# Una marcha corta el tránsito si dice adónde va.
MARCHA = ["marcha", "movilizacion", "manifestacion", "protesta"]
LUGARES_MARCHA = ["congreso", "plaza de mayo", "obelisco", "puente pueyrredon", "9 de julio", "casa rosada"]
NO_AFECTA = ["marcha atras", "puesta en marcha", "en marcha", "pone en marcha", "poner en marcha",
             "convenio colectivo", "convenios colectivos", "capacidad de movilizacion"]
# «Corte» también es el tribunal, el de pelo o el de carne (2/12: una nota sobre YPF y Aerolíneas en la
# Corte de los Estados Unidos entró como aviso de vuelos). Estas frases se borran antes de buscar «corte».
OTRA_CORTE = ["la corte", "las cortes", "una corte", "corte suprema", "cortes supremas", "corte de apelaciones",
              "corte de casacion", "corte de justicia", "corte federal", "corte interamericana", "corte internacional",
              "corte penal", "corte de distrito", "corte de nueva york", "corte de los estados unidos",
              "corte de estados unidos", "corte de ee uu", "corte de eeuu", "corte estadounidense",
              "corte norteamericana", "corte bonaerense", "corte provincial", "corte electoral", "corte de cuentas",
              "corte de pelo", "corte de carne", "cortes de carne", "punto de corte", "fecha de corte",
              "corte y confeccion"]
SIN_PARO = ["acuerdo salarial", "cerro un acuerdo", "hubo acuerdo", "acordo", "acordaron", "se levanto",
            "levantaron", "levanto el paro", "se diluyo", "suspendio el paro", "suspendieron el paro",
            "suspenden el paro", "desactivo", "desactivaron", "no habra paro", "conciliacion obligatoria",
            "funciona con normalidad", "funcionan con normalidad"]
SIGUE_PARO = ["sin acuerdo", "no hubo acuerdo", "fracaso", "fracaso la negociacion", "rechazo", "rechazaron"]
CLIMA = ["tormenta", "tormentas", "lluvia", "lluvias", "calor", "temperatura", "temperaturas", "alerta amarilla",
         "alerta naranja", "alerta roja", "vientos", "granizo", "clima", "tiempo"]
DIAS_SEMANA = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]


def _sin_falsos(texto_normalizado):
    for x in NO_AFECTA:
        texto_normalizado = texto_normalizado.replace(x, " ")
    return quitar(texto_normalizado, OTRA_CORTE)


def afecta_transporte(n):
    """Si la nota anuncia algo que afecta el tránsito o el transporte (decisión de Nico del 27/11)."""
    txt_sin = _sin_falsos(normalizar(n["titulo"] + " " + n.get("bajada", "")))
    servs = set(coincidencias(txt_sin, list(SERVICIOS)))
    if servs and servs <= TRANSITO_LOCAL and n["tema"] != "ciudad" and not coincidencias(txt_sin, MARCAS_AMBA):
        servs = set()
    # Al menos una de las dos señales tiene que estar en el título (la bajada sola da falsos positivos).
    tit = _sin_falsos(normalizar(n["titulo"]))
    return bool(servs and coincidencias(txt_sin, AFECTA_TRANSITO) and (
        coincidencias(tit, list(servs)) or coincidencias(tit, AFECTA_TRANSITO)))


def es_marcha(n):
    """Una marcha corta el tránsito si el título dice adónde va."""
    tit = _sin_falsos(normalizar(n["titulo"]))
    return bool(coincidencias(tit, MARCHA) and coincidencias(tit, LUGARES_MARCHA))


def estado_aviso(notas, ahora, hoy):
    """(estado, fecha) de un aviso de «Antes de salir», o (None, None) si no sirve (decisión de Nico del
    27/11): solo vale si el hecho es hoy o próximamente. `notas` va de la más nueva a la más vieja."""
    reciente = notas[0]["_t"] >= (ahora - timedelta(hours=36)).timestamp()
    ult = normalizar(notas[0]["titulo"] + " " + notas[0].get("bajada", ""))
    if coincidencias(ult, SIN_PARO) and not coincidencias(ult, SIGUE_PARO):
        return ("Sin paro", hoy) if reciente else (None, None)
    rangos = []
    for n in notas:
        publicada = datetime.fromisoformat(n["fecha"]).astimezone(AR).date()
        rangos += fechas_en(normalizar(n["titulo"] + " " + n.get("bajada", "")), publicada)
    if rangos:
        return estado_por_fecha(rangos, hoy)
    return ("Sin fecha", None) if reciente else (None, None)


def armar_tu_dia(todas, ahora, hoy, id_tema, temas_por_id=None):
    """Bloque «Tu día»: clima y dólar del día (notas de servicio) y paros/transporte por asunto."""
    recientes = sorted((n for n in todas if n["_t"] >= (ahora - timedelta(hours=36)).timestamp()), key=lambda n: -n["_t"])
    # Los avisos miran 7 días: una nota del martes puede anunciar un corte para el sábado. La fecha decide.
    semana_avisos = sorted((n for n in todas if n["_t"] >= (ahora - timedelta(days=DIAS_AVISOS)).timestamp()), key=lambda n: -n["_t"])

    def una_por_diario(notas, maximo):
        vistos, out = set(), []
        for n in notas:
            if n["diario"] not in vistos:
                vistos.add(n["diario"])
                out.append(resumen_nota(n))
            if len(out) >= maximo:
                break
        return out

    corte_dia = (ahora - timedelta(hours=20)).timestamp()
    clima = una_por_diario([n for n in recientes if n["_servicio"] == "clima" and n["_t"] >= corte_dia], 5)
    alerta_amba = any(coincidencias(normalizar(n["titulo"]), ["alerta", "alertas"]) and
                      coincidencias(normalizar(n["titulo"]), ["amba", "caba", "ciudad de buenos aires", "conurbano", "buenos aires"])
                      and not coincidencias(normalizar(n["titulo"]), ["resto del pais"])
                      for n in clima)
    dolar = una_por_diario([n for n in recientes if n["_servicio"] == "dolar" and n["_t"] >= corte_dia], 4)

    grupos = {}
    for n in semana_avisos:
        if n["_servicio"]:
            continue
        txt = normalizar(n["titulo"] + " " + n.get("bajada", ""))
        if coincidencias(normalizar(n["titulo"]), CLIMA):
            continue
        marcha = es_marcha(n)
        if not (afecta_transporte(n) or marcha):
            continue
        if n["tema"] in ("internacionales", "otros") and not coincidencias(txt, ["amba", "caba", "conurbano", "subte", "colectivos", "trenes"]):
            continue
        gremio = next((GREMIOS[g] for g in GREMIOS if coincidencias(txt, [g])), None)
        servicio = next((SERVICIOS[x] for x in SERVICIOS if coincidencias(txt, [x])), None) or ("tránsito" if marcha else None)
        clave = id_tema.get(n["id"]) or f"{gremio}|{servicio}"
        g = grupos.setdefault(clave, {"gremio": gremio, "servicio": servicio, "notas": []})
        g["gremio"] = g["gremio"] or gremio
        g["servicio"] = g["servicio"] or servicio
        g["notas"].append(n)
    paros = []
    for g in grupos.values():
        ult = g["notas"][0]
        quien = " · ".join(x for x in (g["gremio"], g["servicio"]) if x) or "Servicios"
        tid = next((id_tema[n["id"]] for n in g["notas"] if n["id"] in id_tema), None)
        notas = g["notas"]
        if tid and temas_por_id and tid in temas_por_id:  # si el asunto es un tema, sus notas completas
            notas = sorted(temas_por_id[tid]["notas"], key=lambda n: n["fecha"], reverse=True)
        estado, cuando = estado_aviso(g["notas"], ahora, hoy)
        if not estado:
            continue
        paros.append({"quien": quien, "estado": estado, "fecha": cuando.isoformat() if cuando else None,
                      "tema_id": tid, "notas": una_por_diario(notas, 6)})
    orden = {"Hoy": 0, "Mañana": 1, "Sin paro": 2, "Sin fecha": 4}
    paros.sort(key=lambda p: (orden.get(p["estado"], 3), p["fecha"] or "", -len(p["notas"])))
    return {"clima": {"alerta_amba": alerta_amba, "notas": clima},
            "dolar": {"notas": dolar},
            "paros": paros[:6]}


def clave_nota(n, patrones_id):
    """Identifica la nota más allá de la URL exacta: sin «www», sin barra final y, si el diario
    pone un id propio en la URL (config: id_en_url), por ese id aunque cambie el resto."""
    p = urlparse(n["url"])
    patron = patrones_id.get(n["diario"])
    if patron:
        m = re.search(patron, p.path)
        if m:
            return n["diario"], "id:" + m.group(1)
    return n["diario"], p.netloc.lower().removeprefix("www.") + p.path.rstrip("/")


def deduplicar(notas, cfg_fuentes):
    """Una sola versión de cada nota: la que se vio por última vez (título vigente).
    Los archivos de datos no se tocan; esto rige para los temas y la búsqueda."""
    patrones = {k: d["id_en_url"] for k, d in cfg_fuentes["diarios"].items() if d.get("id_en_url")}
    elegidas = {}
    for n in notas:
        k = clave_nota(n, patrones)
        actual = elegidas.get(k)
        if actual is None or (n.get("visto_ultimo", ""), n["fecha"]) > (actual.get("visto_ultimo", ""), actual["fecha"]):
            elegidas[k] = n
    return list(elegidas.values())


def cargar_notas(carpeta, secciones=None):
    """Las notas de los archivos diarios. Con `secciones` (secciones.json del clasificador de este
    repositorio, paso 2 de la mudanza, 11/12), la sección de cada nota es la del clasificador y no la
    que guardó el recolector, y las descartadas no entran. Una nota que no está en secciones.json
    conserva la sección guardada."""
    todas = []
    for f in sorted(Path(carpeta).glob("*.json")):
        del_dia = json.loads(f.read_text(encoding="utf-8"))
        if secciones is None:
            todas.extend(del_dia.values())
            continue
        clasificadas = secciones.get("notas", {}).get(f.stem, {})
        descartadas = secciones.get("descartadas", {}).get(f.stem, {})
        for nid, n in del_dia.items():
            if nid in descartadas:
                continue
            if nid in clasificadas:
                n["tema"] = clasificadas[nid]["tema"]
            todas.append(n)
    return todas


def main(ahora=None):
    global _VECTORES
    if PARAMS.get("palabras_prensa"):
        STOPWORDS.update(PALABRAS_PRENSA)
    ahora = ahora or datetime.now(timezone.utc)
    hoy = ahora.astimezone(AR).date()
    todas = cargar_notas(NOTAS, SECCIONES)
    cfg_fuentes = yaml.safe_load((CONFIG / "fuentes.yaml").read_text(encoding="utf-8"))
    todas = deduplicar(todas, cfg_fuentes)
    for n in todas:
        n["_t"] = datetime.fromisoformat(n["fecha"]).timestamp()
        n["dia"] = datetime.fromisoformat(n["fecha"]).astimezone(AR).date().isoformat()
    servicio = cfg_fuentes.get("servicio_sin_tema", {}) or {}
    for n in todas:
        n["_servicio"] = categoria_servicio(n["titulo"], servicio, n.get("tema"))

    # IDF sobre todo lo retenido (3 semanas): define qué es "habitual".
    vec = TfidfVectorizer(analyzer=tokens, sublinear_tf=True, min_df=2, max_df=0.25)
    vec.fit([texto_nota(n) for n in todas])

    # 22/12 (D-080): los temas se arman con los últimos «ventana_temas_dias» días (antes 7, por la vista de la
    # semana); la búsqueda sigue con 7 días (DIAS_BUSQUEDA).
    desde = ahora - timedelta(days=PARAMS["ventana_temas_dias"])
    semana_todas = [n for n in todas if n["tema"] != "otros" and n["_t"] >= desde.timestamp()]
    desde_busqueda = ahora - timedelta(days=DIAS_BUSQUEDA)
    para_buscar = [n for n in todas if n["tema"] != "otros" and n["_t"] >= desde_busqueda.timestamp()]
    # Las notas de servicio (cotización del día, pronóstico) no forman temas; siguen en la búsqueda
    # y en «Afecta tu día».
    semana = [n for n in semana_todas if not n["_servicio"]]
    if PARAMS.get("incluir_otros"):
        # Iteración 9 (12/12): una nota que el clasificador manda a «otros» (columnas, notas de contexto,
        # secciones que no son de Informado) puede ser parte de un asunto. Entra al agrupamiento, pero
        # un grupo solo cuenta como tema por sus notas de las seis secciones.
        semana = semana + [n for n in todas if n["tema"] == "otros" and n["_t"] >= desde.timestamp()
                           and not n["_servicio"]]
    X = vec.transform([texto_nota(n) for n in semana])
    sim = (X @ X.T).toarray()
    if PARAMS.get("peso_comun"):
        # 11/12: la similitud sin nombres propios mide si dos notas hablan de lo mismo (el asunto).
        vec_c = TfidfVectorizer(analyzer=tokens, sublinear_tf=True, min_df=2, max_df=0.25)
        vec_c.fit([texto_comun(n) for n in todas])
        Xc = vec_c.transform([texto_comun(n) for n in semana])
        a = PARAMS["peso_comun"]
        sim = (1 - a) * sim + a * (Xc @ Xc.T).toarray()
        from scipy.sparse import hstack
        global _VECTORES_COMPLETOS
        _VECTORES = hstack([X * np.sqrt(1 - a), Xc * np.sqrt(a)]).tocsr()
        _VECTORES_COMPLETOS = X.tocsr()
        global _DIARIOS, _NOTAS_SEMANA
        _DIARIOS = [n["diario"] for n in semana]
        _NOTAS_SEMANA = semana
        global _VECTORES_NOMBRES, _VECTORES_COMUN
        _VECTORES_COMUN = Xc.tocsr()
        vec_n = TfidfVectorizer(analyzer=tokens, sublinear_tf=True, min_df=1, max_df=0.25)
        vec_n.fit([texto_nombres(n) or "x" for n in todas])
        _VECTORES_NOMBRES = vec_n.transform([texto_nombres(n) or "x" for n in semana]).tocsr()
    global _SIGNIFICADO
    _SIGNIFICADO = None
    if PARAMS.get("historias_juez"):
        from agrupador import historias as _hj
        _hj.JUEZ = {"solo": _solo_ids(), "lote": int(PARAMS.get("editor_lote", 20))}
    if PARAMS.get("historias_freno"):
        from agrupador import historias as _hf
        _hf.FRENO = {"paises": fichas_pais(), "compatibles": secciones_compatibles}
    if PARAMS.get("cohesion_significado") or PARAMS.get("historias_significado"):
        from agrupador.significado import vectores
        from agrupador import historias as _h
        _SIGNIFICADO = vectores(semana, PARAMS["modelo_significado"])
        _h.SIGNIFICADO = {n["id"]: _SIGNIFICADO[k] for k, n in enumerate(semana)}
        _h.PARAMS_HISTORIAS["significado_min"] = float(PARAMS.get("historias_significado") or 0)
    if PARAMS.get("peso_significado"):
        # Iteración 10 (12/12): similitud por significado, con un modelo chico que corre en la máquina
        # de GitHub (ARQUITECTURA.md, sección 6). Se mezcla con la de palabras.
        from agrupador.significado import vectores
        E = vectores(semana, PARAMS["modelo_significado"])
        b = PARAMS["peso_significado"]
        base = PARAMS["base_significado"]
        sim = (1 - b) * sim + b * np.clip((E @ E.T - base) / (1 - base), 0.0, 1.0)
        if _VECTORES is not None:
            from scipy.sparse import csr_matrix, hstack
            _VECTORES = hstack([_VECTORES * np.sqrt(1 - b), csr_matrix(E) * np.sqrt(b)]).tocsr()
    if PARAMS.get("factor_internacional", 1.0) != 1.0:
        inter = np.array([n["tema"] == "internacionales" for n in semana])
        sim = np.where(inter[:, None] != inter[None, :], sim * PARAMS["factor_internacional"], sim)
    tiempos = [n["_t"] for n in semana]
    if PARAMS.get("metodo") == "fijo":
        # 15/12 (alternativa 1, en prueba): las historias vienen armadas de afuera, con identidad fija
        # (evaluacion/temas/incremental.py). Una nota que no está en la foto queda sola.
        foto = json.loads((Path(os.environ["ASIGNACION_DIR"]) /
                           (ahora.astimezone(AR).strftime("%Y-%m-%dT%H%M") + ".json")).read_text(encoding="utf-8"))
        por = defaultdict(list)
        for k, n in enumerate(semana):
            por[foto.get(n["id"], "suelta:" + n["id"])].append(k)
        grupos = list(por.values())
    else:
        grupos = agrupar(list(range(len(semana))), sim, tiempos, PARAMS["umbral"])
    terminos = np.array(vec.get_feature_names_out())

    cfg_temas = yaml.safe_load((CONFIG / "temas.yaml").read_text(encoding="utf-8"))
    nombres_seccion = {k: t["nombre"] for k, t in cfg_temas["temas"].items()}

    temas = []
    for g in grupos:
        notas = [semana[i] for i in g]
        diarios = {n["diario"] for n in notas if n["tema"] != "otros"}
        if len(diarios) < PARAMS["min_diarios_tema"]:
            continue
        sub = sim[np.ix_(g, g)]
        def ajuste(n):
            # Pesa la nota de tapa (decisión de Nico del 27/11); la repercusión entre diarios ya la mide
            # la centralidad (cuánto se parece a la última nota de los demás diarios).
            a = (0.05 if n.get("bajada") else 0) + 0.15 * peso_jerarquia(n)
            if coincidencias(normalizar(n["titulo"]), TITULOS_SERVICIO):
                a -= 1.0
            return a
        # Nombre del tema: la última nota de cada diario, y de esas la que más se parece a las demás.
        # Así el título sigue lo que cuenta ahora la mayoría (p. ej. «entró en recesión» después del
        # dato, no la nota previa «confirmará si…»). Aprobado por Nico el 25/11.
        ultima = {}
        for k in range(len(g)):
            d = semana[g[k]]["diario"]
            if d not in ultima or semana[g[k]]["_t"] > semana[g[ultima[d]]]["_t"]:
                ultima[d] = k
        cand = list(ultima.values())
        centralidad = sub[np.ix_(cand, cand)].mean(axis=1) + np.array([ajuste(semana[g[k]]) for k in cand])
        rep = notas[cand[int(np.argmax(centralidad))]]
        centroide = np.asarray(X[g].mean(axis=0)).ravel()
        # Orden estable (4/12): con el orden por defecto de numpy, los empates salían distintos según
        # el procesador de la máquina, y la misma corrida daba otros términos en otra máquina.
        top = [nombre_termino(t) for t in terminos[np.argsort(-centroide, kind="stable")[:8]] if centroide[vec.vocabulary_[t]] > 0]
        vistos, claves = set(), []
        for t in top:
            if not any(p in vistos for p in t.split()):
                claves.append(t)
                vistos.update(t.split())
            if len(claves) == 4:
                break
        seccion = Counter(n["tema"] for n in notas).most_common(1)[0][0]
        puntaje, conv, jer = puntuar(notas)
        dias = Counter(n["dia"] for n in notas)
        if PARAMS.get("hoy_ventana_horas"):
            corte_hoy = (ahora - timedelta(hours=PARAMS["hoy_ventana_horas"])).timestamp()
            hoy_n = [n for n in notas if n["_t"] >= corte_hoy]
        else:
            hoy_n = [n for n in notas if n["dia"] == hoy.isoformat()]
        notas.sort(key=lambda n: (-(peso_jerarquia(n)), n["_t"]))
        temas.append({
            "id": hashlib.sha1(min(n["id"] for n in notas).encode()).hexdigest()[:10],
            "titulo": rep["titulo"],
            "terminos": claves,
            "seccion": seccion,
            "seccion_nombre": nombres_seccion.get(seccion, seccion),
            "puntaje": puntaje, "convergencia": conv, "jerarquia": jer,
            "diarios": sorted(diarios),
            "n_notas": len(notas),
            "n_tapas_home": sum(1 for d in diarios if any(peso_jerarquia(n) >= 0.7 for n in notas if n["diario"] == d)),
            "dias": dict(sorted(dias.items())),
            "en_seguimiento": len(dias) >= 3 and bool(hoy_n),
            "activo_hoy": bool(hoy_n),
            "puntaje_hoy": puntuar(hoy_n)[0] if len({n["diario"] for n in hoy_n}) >= 2 else 0,
            "ultima": max(n["fecha"] for n in notas),
            "notas": [resumen_nota(n) for n in notas],
        })
    temas.sort(key=lambda t: -t["puntaje"])
    # Ids estables (4/12): el mismo tema conserva el id de la corrida anterior (continuidad.py).
    ids_temas(temas, ANTERIOR)

    # Propuesta de la semana: hasta 2 por sección, completando hasta 12 con los de mayor puntaje.
    propuestos, por_sec = [], Counter()
    for t in temas:
        if por_sec[t["seccion"]] < PARAMS["propuestos_por_seccion"]:
            propuestos.append(t["id"])
            por_sec[t["seccion"]] += 1
    for t in temas:
        if len(propuestos) >= PARAMS["total_propuestos"]:
            break
        if t["id"] not in propuestos:
            propuestos.append(t["id"])
    propuestos = propuestos[:PARAMS["total_propuestos"]]

    hoy_ids = [t["id"] for t in sorted((t for t in temas if t["puntaje_hoy"]), key=lambda t: -t["puntaje_hoy"])]

    # Afecta tu día: últimas 36 h, palabra de afectación + ámbito AMBA/servicio.
    limite = ahora - timedelta(hours=36)
    afecta, vistos_t = [], set()
    id_tema = {n["id"]: t["id"] for t in temas for n in t["notas"]}
    for n in sorted(todas, key=lambda n: -n["_t"]):
        if n["_t"] < limite.timestamp():
            break
        txt = normalizar(n["titulo"] + " " + n.get("bajada", ""))
        a, b = coincidencias(txt, AFECTA), coincidencias(txt, AMBITO)
        if not (a and b):
            continue
        if n["tema"] in ("internacionales", "otros") and not coincidencias(txt, ["amba", "caba", "conurbano", "subte", "colectivos", "trenes"]):
            continue
        tid = id_tema.get(n["id"])
        if tid and tid in vistos_t:
            continue
        if tid:
            vistos_t.add(tid)
        manana = bool(coincidencias(txt, ["manana", "este " + ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"][(hoy.weekday() + 1) % 7]]))
        afecta.append({"nota": resumen_nota(n), "tema_id": tid, "cuando": "mañana" if manana else "hoy",
                       "motivo": sorted(set(a))[:2] + sorted(set(b))[:2]})
        if len(afecta) >= 8:
            break

    tu_dia = armar_tu_dia(todas, ahora, hoy, id_tema, {t["id"]: t for t in temas})

    # Historias de 7 días (pantalla «Temas»): temas de la misma sección que hablan de lo mismo.
    historias = armar_historias(temas, hoy, tokens, [n["titulo"] for n in semana_todas],
                                previas=notas_historias(ANTERIOR))
    propuestas, afuera = propuesta(historias)                      # por impacto (por defecto)
    propuestas_cuota, afuera_cuota = propuesta(historias, cuota=True)  # variedad: hasta 2 por sección
    # 22/12 (D-080): la vigencia de cada historia, con todas sus notas (vigencia.py). Con «vigencia», Hoy se
    # ordena por vigencia (desempate por puesto) y entran las historias con alguna nota en las últimas 48 horas;
    # con 0, por cantidad de notas del día de calendario, como antes.
    notas_tema = {t["id"]: t["notas"] for t in temas}
    peso_hoy, entra = {}, {}
    for h in historias:
        ns = list({n["id"]: n for tid in h["temas"] for n in notas_tema[tid]}.values())
        peso_hoy[h["id"]], h["estado_hecho"] = _vigencia.vigencia(ns, ahora, peso_jerarquia)
        h["vigencia"] = round(peso_hoy[h["id"]], 2)
        entra[h["id"]] = _vigencia.entra_en_hoy(ns, ahora)
    if PARAMS.get("vigencia"):
        hoy_historias = [h["id"] for h in sorted((h for h in historias if entra[h["id"]]),
                                                 key=lambda h: (-peso_hoy[h["id"]], h["puesto"]))]
    else:
        hoy_historias = [h["id"] for h in sorted((h for h in historias if h["hoy"]), key=lambda h: (-h["hoy"], h["puesto"]))]

    diarios = {k: {"nombre": d["nombre"], "home": d["home"], "impreso": d.get("impreso", False),
                   "activo": d.get("activo", True)} for k, d in cfg_fuentes["diarios"].items()}
    resultado = {
        "generado": ahora.isoformat(timespec="seconds"),
        # 22/12 (D-080): «desde» es el primer día de la ventana de los temas; «dias» sigue con 7 lugares.
        "semana": {"desde": max(desde.astimezone(AR).date(), hoy - timedelta(days=6)).isoformat(), "hasta": hoy.isoformat(),
                   "propuestos": propuestas, "afuera": afuera, "propuestos_temas": propuestos,
                   "propuestos_cuota": propuestas_cuota, "afuera_cuota": afuera_cuota,
                   "criterio": "C · 60% convergencia + 40% jerarquía"},
        "hoy": {"fecha": hoy.isoformat(), "temas": hoy_ids, "historias": hoy_historias},
        "afecta": afecta,
        "tu_dia": tu_dia,
        "historias": historias,
        "temas": temas,
        "secciones": nombres_seccion,
        "diarios": diarios,
        "parametros": {**PARAMS, "historias": PARAMS_HISTORIAS},
        "estadisticas": {"notas_semana": len(semana), "grupos": len(grupos), "temas": len(temas), "historias": len(historias)},
    }
    SALIDA.mkdir(parents=True, exist_ok=True)
    (SALIDA / "actual.json").write_text(json.dumps(resultado, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    busqueda = [{"i": n["id"], "d": n["diario"], "t": n["titulo"], "u": n["url"], "f": n["fecha"][:16], "s": n["tema"]}
                for n in sorted(para_buscar, key=lambda n: -n["_t"])]
    (SALIDA / "notas_semana.json").write_text(json.dumps(busqueda, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps(resultado["estadisticas"], ensure_ascii=False), "propuestos:", len(propuestos), "hoy:", len(hoy_ids), "afecta:", len(afecta))


if __name__ == "__main__":
    main()
