"""Medida 5: los casos con nombre. Cada caso es la historia con más notas que cumplen el patrón (todas sus notas)."""
import json, re, sys
from datetime import datetime
from lib import AR, cargar, orden, VARIANTES, normalizar
from momentos import corrida_en

def P(*ps):
    return lambda t: all(re.search(p, t) for p in ps)
CASOS = {
    "conciliacion_vuelos": P(r"conciliacion"),
    "acuerdo_eeuu": P(r"acuerdo", r"(estados unidos|ee ?uu)"),
    "rosatti": P(r"rosatti"),
    "cgt": P(r"\bcgt\b|paro general"),
    "sin_luz": P(r"sin luz|cortes? de luz|sin servicio electrico"),
    "maradona": P(r"maradona", r"veredicto|juicio|sentencia|condena|absuel|culpable"),
}
SERVICIO = re.compile(r"\banses\b|quienes cobran|cuando cobro|cuando cobran|cronograma de pago|calendario de pago|"
                      r"el tiempo en|clima en|pronostico|horoscopo|loteria|quiniela|dolar hoy|dolar blue hoy|cotizacion")

def buscar(c, pat):
    mejor, cuantas = None, 0
    for h in c["hs"]:
        k = sum(1 for n in h["notas"] if pat(normalizar(n["titulo"])))
        if k > cuantas:
            mejor, cuantas = h, k
    return mejor, cuantas

def es_servicio(h):
    ns = h["notas"]
    return sum(1 for n in ns if SERVICIO.search(normalizar(n["titulo"]))) * 2 >= len(ns)

MOMENTOS = [("2026-12-21T19:00", ["conciliacion_vuelos"]), ("2026-12-22T00:12", ["acuerdo_eeuu", "cgt"]),
            ("2026-12-22T10:54", ["rosatti"]), ("2026-12-22T13:18", ["cgt", "sin_luz", "maradona"])]

def correr(variantes):
    out = []
    for t, casos in MOMENTOS:
        tt = datetime.fromisoformat(t).replace(tzinfo=AR)
        f, d = corrida_en(tt)
        c = cargar(str(d))
        fila = {"momento": t, "corrida": c["ahora"].astimezone(AR).strftime("%d/%m %H:%M"), "casos": {}}
        for caso in casos:
            h, k = buscar(c, CASOS[caso])
            fila["casos"][caso] = {"historia": h and h["titulo"][:80], "notas_patron": k, "puesto": {}}
            for v in variantes:
                ids = [x["id"] for x in orden(c, v)]
                fila["casos"][caso]["puesto"][v] = ids.index(h["id"]) + 1 if h and h["id"] in ids else None
        fila["n_hoy"] = {v: len(orden(c, v)) for v in variantes}
        out.append(fila)
    return out

def servicio_top5(momentos_runs, variantes):
    """Cuántas historias de servicio quedan entre las 5 primeras, sumando todos los momentos."""
    tot = {v: 0 for v in variantes}; ej = {v: set() for v in variantes}
    for c in momentos_runs:
        for v in variantes:
            for h in orden(c, v)[:5]:
                if es_servicio(h):
                    tot[v] += 1; ej[v].add(h["titulo"][:60])
    return tot, {v: sorted(x)[:6] for v, x in ej.items()}

if __name__ == "__main__":
    vs = sys.argv[1:] or list(VARIANTES)
    json.dump(correr(vs), sys.stdout, ensure_ascii=False, indent=1)
