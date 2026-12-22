"""Vuelta 005: variantes del orden de Hoy y medidas, sobre las corridas reconstruidas sin IA."""
import os
import gzip, json, math, re, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
sys.path.insert(0, "/home/user/informado-procesamiento")
from agrupador.fechas import fechas_en
from agrupador.texto import normalizar
from agrupador import vigencia as VIG

AR = timezone(timedelta(hours=-3))
M = Path(os.environ.get("VUELTA005_DIR", "/tmp/vuelta005"))

def peso_jerarquia(n):
    p = n.get("home_mejor_pos"); w = 0.0
    if p: w = 1.0 if p <= 3 else 0.7 if p <= 10 else 0.4 if p <= 25 else 0.15
    if n.get("edicion_impresa"): w = max(w, 0.8)
    return w

def corridas(cadena):
    out = []
    for d in sorted((M / "out" / cadena).glob("*")):
        if (d / "actual.json.gz").exists():
            out.append((datetime.strptime(d.name, "%Y-%m-%dT%H%M%SZ").replace(tzinfo=timezone.utc), d))
    return out

@lru_cache(maxsize=64)
def cargar(d):
    d = Path(d)
    a = json.loads(gzip.open(d / "actual.json.gz").read())
    temas = {t["id"]: t for t in a["temas"]}
    hs = []
    for h in a["historias"]:
        ns = list({n["id"]: n for tid in h["temas"] for n in temas[tid]["notas"]}.values())
        for n in ns:
            n["_t"] = datetime.fromisoformat(n["fecha"]).timestamp()
        hs.append({"id": h["id"], "puesto": h["puesto"], "titulo": h["titulo"], "notas": ns,
                   "estado": h.get("estado_hecho"), "seccion": h.get("seccion")})
    commit = (d / "commit").read_text().strip()
    t = json.loads((M / "tapa" / f"{commit}.json").read_text())
    return {"ahora": datetime.fromisoformat(a["generado"]), "hs": hs, "hoy": a["hoy"]["historias"], "raw_dir": d,
            "commit": commit, "top10": set(t["top10"]), "pos": t["pos"]}

# ---------- puntajes ----------
def d080(h, ahora, vida=24, factor=0.5):
    mejor = {}
    for n in h["notas"]:
        f = datetime.fromisoformat(n["fecha"])
        horas = max((ahora - f).total_seconds() / 3600, 0)
        w = (0.25 + peso_jerarquia(n)) * 0.5 ** (horas / vida)
        k = (n["diario"], f.astimezone(AR).date())
        mejor[k] = max(mejor.get(k, 0), w)
    return sum(mejor.values()) * (factor if h["estado"] == "acontecido" else 1)

def partes_ahora(h, ahora, en_tapa, vida=6, sat_diarios=6, sat_tapa=3, campo="titulo"):
    hoy = ahora.astimezone(AR).date()
    diarios, fechas = {}, {}
    for n in h["notas"]:
        f = datetime.fromisoformat(n["fecha"])
        horas = (ahora - f).total_seconds() / 3600
        if not 0 <= horas <= 24:
            continue
        diarios[n["diario"]] = max(diarios.get(n["diario"], 0), 0.5 ** (horas / vida))
        txt = n["titulo"] if campo == "titulo" else n["titulo"] + " " + (n.get("bajada") or "")
        for a, b in fechas_en(normalizar(txt), f.astimezone(AR).date()):
            if a == b and 0 <= (a - hoy).days <= 2:
                fechas.setdefault((a - hoy).days, set()).add(n["diario"])
    minimo = max(2, math.ceil(len(diarios) / 3))
    firmes = [k for k, q in fechas.items() if len(q) >= minimo]
    habla = min(sum(diarios.values()) / sat_diarios, 1)
    tapa = min(len({n["diario"] for n in h["notas"] if n["id"] in en_tapa}) / sat_tapa, 1)
    inm = {0: 1, 1: 0.7, 2: 0.5}[min(firmes)] if firmes else 0
    return habla, tapa, inm

def propuesta(h, c, w=(50, 25, 25), vida=6, descuento=None, **kw):
    habla, tapa, inm = partes_ahora(h, c["ahora"], c["top10"], vida=vida, **kw)
    s = w[0] * habla + w[1] * tapa + w[2] * inm
    if descuento and h["estado"] == "acontecido":
        s *= descuento
    return s

VARIANTES = {
    "V0": lambda h, c: d080(h, c["ahora"]),
    "V1": lambda h, c: propuesta(h, c),
    "V2": lambda h, c: propuesta(h, c, w=(50, 25, 0)),
    "V3": lambda h, c: d080(h, c["ahora"], vida=6),
    "V4": lambda h, c: propuesta(h, c, descuento=0.5),
}

def orden(c, var):
    f = VARIANTES[var] if isinstance(var, str) else var
    ahora = c["ahora"]
    entra = [h for h in c["hs"] if VIG.entra_en_hoy(h["notas"], ahora)]
    return sorted(entra, key=lambda h: (-f(h, c), h["puesto"]))

# ---------- medidas ----------
def diarios_entre(notas, t0, t1):
    return {n["diario"] for n in notas if t0 < n["_t"] <= t1}

def apagados(top, c, horas=6):
    t1 = c["ahora"].timestamp(); t0 = t1 - horas * 3600
    return sum(1 for h in top if len(diarios_entre(h["notas"], t0, t1)) <= 1)

def tapa_medida(top, c):
    """notas entre las 3 primeras de una portada (la mejor posición hasta esa hora), publicadas en las 24 h previas, sin Olé."""
    t1 = c["ahora"]; t0 = t1 - timedelta(hours=24)
    tapa = {i for i, (dia, fecha, pos, tema) in c["pos"].items()
            if pos <= 3 and dia != "ole" and t0 <= datetime.fromisoformat(fecha) <= t1}
    en = {n["id"] for h in top for n in h["notas"]}
    return len(tapa & en), len(tapa)

def mapa_futuro(c, c2, parte=0.3):
    """historia de c (id) -> diarios con notas nuevas (publicadas entre c y c2) en las historias de c2 que le
    corresponden. Una historia de c2 le corresponde a una de c si es la que más notas comparte con ella, o si
    se lleva al menos `parte` de las notas de la de c que siguen en la ventana (fusiones y particiones)."""
    dueño = {}
    for h in c["hs"]:
        for n in h["notas"]:
            dueño[n["id"]] = h["id"]
    en_c2 = {n["id"] for h2 in c2["hs"] for n in h2["notas"]}
    vivas = defaultdict(int)
    for nid, hid in dueño.items():
        if nid in en_c2:
            vivas[hid] += 1
    t0, t1 = c["ahora"].timestamp(), c2["ahora"].timestamp()
    out = defaultdict(set)
    for h2 in c2["hs"]:
        cuenta = defaultdict(int)
        for n in h2["notas"]:
            if n["id"] in dueño:
                cuenta[dueño[n["id"]]] += 1
        if not cuenta:
            continue
        nuevos = diarios_entre(h2["notas"], t0, t1)
        principal = max(cuenta, key=lambda k: (cuenta[k], k))
        for hid, k in cuenta.items():
            if hid == principal or (k >= 2 and k >= parte * vivas[hid]):
                out[hid] |= nuevos
    return out

# ---------- variantes extra (exploración, días de ajuste) ----------
def _tapa_frac(h, c, sat=3):
    return min(len({n["diario"] for n in h["notas"] if n["id"] in c["top10"]}) / sat, 1)
def _diarios6(h, c):
    t1 = c["ahora"].timestamp()
    return len(diarios_entre(h["notas"], t1 - 6 * 3600, t1))
VARIANTES.update({
    "V5": lambda h, c: d080(h, c["ahora"], vida=12),                       # D-080 con vida media de 12 h
    "V6": lambda h, c: propuesta(h, c, vida=12),                           # propuesta con 12 h
    "V7": lambda h, c: propuesta(h, c, w=(50, 25, 0), vida=12),            # propuesta sin inminente, 12 h
    "V8": lambda h, c: d080(h, c["ahora"]) * (1 + _tapa_frac(h, c)),       # D-080 con premio por tapa actual (hasta x2)
    "V9": lambda h, c: d080(h, c["ahora"]) * (1 + 0.5 * partes_ahora(h, c["ahora"], c["top10"])[2]),  # D-080 con premio inminente (hasta x1,5)
    "V10": lambda h, c: propuesta(h, c, w=(50, 0, 0), vida=6),             # solo «se habla ahora»
    "V11": lambda h, c: propuesta(h, c, w=(0, 25, 0), vida=6) + 0.01 * d080(h, c["ahora"]),  # solo «tapa ahora», desempata D-080
})
VARIANTES.update({
    "V12": lambda h, c: d080(h, c["ahora"], vida=12) * (1 + _tapa_frac(h, c)),        # V5 con premio por tapa actual
    "V13": lambda h, c: d080(h, c["ahora"], vida=6) * (1 + _tapa_frac(h, c)),         # V3 con premio por tapa actual
    "V14": lambda h, c: d080(h, c["ahora"]) * (1 + 0.5 * _tapa_frac(h, c)),           # V8 con la mitad de premio
    "V15": lambda h, c: d080(h, c["ahora"], factor=1.0) * (1 + _tapa_frac(h, c)),     # V8 sin descuento de acontecido
})
