"""Reglas para rehacer títulos, medidas sobre el volcado del control general (15/12/2026).

El control general (`control_general.py --volcar`) guarda, en cada vuelta, las notas de cada historia
visible. Este script reproduce sobre ese volcado cualquier regla de cuándo rehacer un título y cuenta:
  - los títulos por día (la primera vuelta no cuenta: titula todo desde cero);
  - los títulos vencidos, con los «cambios de hecho» marcados a mano en una muestra (--marcas): un
    momento está vencido si, entre la última vez que se tituló la historia y ese momento, apareció un
    hecho nuevo que el título no cuenta.

Reglas:
  cualquiera       con cualquier cambio de notas (la de producción hasta el 15/12)
  proporcion:X     cuando las notas nuevas son al menos X de las que tenía al titular
  hecho:U          la propuesta de la investigación: rehacer cuando entran al menos 2 notas «novedosas»
                   de 2 diarios distintos que se parecen entre sí. Una nota es novedosa si su parecido sin
                   nombres con las notas que se usaron para titular es menor que U, o si trae un nombre
                   propio nuevo, o un verbo de desenlace que no estaba. Con freno de 45 minutos por historia.

Uso: python evaluacion/temas/reglas_titulos.py VOLCADO.jsonl.gz --config RUTA/config
         [--reglas cualquiera proporcion:0.3 hecho:0.25] [--marcas MARCAS.json] [--muestra 100 --salida-muestra M.json]
"""
import argparse
import gzip
import json
import os
import random
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]

DESENLACE = ["murio", "murieron", "fallecio", "renuncio", "renunciaron", "aprobo", "aprobaron", "aprobada",
             "aprobado", "sanciono", "sancionaron", "promulgo", "gano", "ganaron", "perdio", "perdieron",
             "empataron", "empato", "condeno", "condenaron", "condenado", "condenada", "detuvieron", "detenido",
             "detenida", "suspendio", "suspendieron", "suspendido", "se cayo", "rechazo", "rechazaron", "veto",
             "vetaron", "fue reelecto", "fue reelegido", "reeligio", "eligio", "asumio", "juro", "dicto",
             "fallo", "absolvio", "liberaron", "levantaron", "acordaron", "firmaron", "cerro", "clasifico",
             "elimino", "eliminado", "campeon", "renuncia", "dimision", "dimitio", "anuncio", "confirmo",
             # 15/12, de la muestra del 11/12: resultados de licitaciones y trámites legislativos
             "logro", "renovo", "adjudico", "obtuvo", "dictamino", "dictamen", "se realizo", "realizaron",
             "expulso", "deporto", "inauguro"]


def cargar(volcado):
    vueltas = defaultdict(list)
    with gzip.open(volcado, "rt", encoding="utf-8") as f:
        for linea in f:
            x = json.loads(linea)
            vueltas[x["ahora"]].append(x)
    return [(a, vueltas[a]) for a in sorted(vueltas)]


class Novedad:
    """Decide si una nota trae algo nuevo frente a las notas con que se tituló."""

    def __init__(self, notas):
        from sklearn.feature_extraction.text import TfidfVectorizer
        sys.path.insert(0, str(RAIZ))
        from agrupador.agrupar import solo_nombres, texto_comun, tokens
        from agrupador.texto import normalizar
        self.notas, self.norm, self.solo_nombres = notas, normalizar, solo_nombres
        lista = list(notas.values())
        self.vec = TfidfVectorizer(analyzer=tokens, sublinear_tf=True, min_df=2, max_df=0.25)
        X = self.vec.fit_transform([texto_comun(n) for n in lista]).tocsr()
        self.fila = {n["id"]: X[k] for k, n in enumerate(lista)}

    def nombres(self, i):
        n = self.notas[i]
        return {self.norm(w) for w in self.solo_nombres(n["titulo"]).split() if len(w) > 3}

    def desenlaces(self, i):
        t = " " + self.norm(self.notas[i]["titulo"]) + " "
        return {d for d in DESENLACE if f" {d} " in t}

    def parecido(self, i, otras):
        if not otras:
            return 0.0
        import scipy.sparse as sp
        M = sp.vstack([self.fila[j] for j in otras if j in self.fila]) if any(j in self.fila for j in otras) else None
        if M is None or i not in self.fila:
            return 0.0
        return float((M @ self.fila[i].T).max())

    def novedosas(self, nuevas, base, umbral):
        nom = set().union(*(self.nombres(j) for j in base)) if base else set()
        des = set().union(*(self.desenlaces(j) for j in base)) if base else set()
        salida = []
        for i in nuevas:
            if i not in self.notas:
                continue
            if (self.parecido(i, base) < umbral or (self.nombres(i) - nom) or (self.desenlaces(i) - des)):
                salida.append(i)
        return salida


def rehacer(regla, foto, notas_ahora, t, ultima_vez, nov):
    if regla == "cualquiera":
        return set(notas_ahora) != set(foto)
    nombre, _, arg = regla.partition(":")
    nuevas = [i for i in notas_ahora if i not in set(foto)]
    if not nuevas:
        return False
    if nombre == "proporcion":
        return len(nuevas) >= max(1, float(arg) * len(foto))
    if nombre == "hecho":
        arg, _, minimo = arg.partition(":")
        minimo = int(minimo or 2)
        if ultima_vez is not None and (t - ultima_vez).total_seconds() < 45 * 60:
            return False
        nuevas_ok = nov.novedosas(nuevas, foto, float(arg))
        diarios = {nov.notas[i]["diario"] for i in nuevas_ok}
        if len(diarios) < minimo:
            return False
        if minimo == 1:
            return True
        # que al menos dos novedosas de diarios distintos cuenten lo mismo
        for k, a in enumerate(nuevas_ok):
            for b in nuevas_ok[k + 1:]:
                if nov.notas[a]["diario"] != nov.notas[b]["diario"] and nov.parecido(a, [b]) >= float(arg):
                    return True
        return False
    raise SystemExit(f"regla desconocida: {regla}")


def simular(vueltas, regla, nov):
    """Devuelve (títulos por vuelta, {(ahora, historia): hora en que se tituló por última vez})."""
    fotos, ultima, cuenta, tituladas = {}, {}, [], {}
    for ahora, hs in vueltas:
        t = datetime.fromisoformat(ahora)
        n = 0
        for h in hs:
            hid, notas = h["historia"], h["notas"]
            if hid not in fotos or rehacer(regla, fotos[hid], notas, t, ultima.get(hid), nov):
                fotos[hid], ultima[hid] = list(notas), t
                n += 1
            tituladas[(ahora, hid)] = ultima[hid]
        cuenta.append(n)
    return cuenta, tituladas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("volcado")
    ap.add_argument("--config", required=True)
    ap.add_argument("--notas", default=str(AQUI / "notas"))
    ap.add_argument("--reglas", nargs="+", default=["cualquiera", "proporcion:0.3", "hecho:0.25"])
    ap.add_argument("--marcas", help="JSON {historia: [horas ISO de cada hecho nuevo]}")
    ap.add_argument("--momentos", help="JSON con los momentos de la muestra ([[ahora, historia], ...])")
    ap.add_argument("--muestra", type=int, default=0)
    ap.add_argument("--salida-muestra")
    ap.add_argument("--salida")
    a = ap.parse_args()
    os.environ["INFORMADO_CONFIG"] = str(Path(a.config).resolve())
    notas = {}
    for f in sorted(Path(a.notas).glob("*.json*")):
        crudo = gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes()
        notas.update(json.loads(crudo.decode("utf-8")))
    vueltas = cargar(a.volcado)
    if a.muestra:
        # Momentos al azar de historias visibles, después de la primera vuelta.
        random.seed(15)
        todos = [(ahora, h["historia"]) for ahora, hs in vueltas[1:] for h in hs]
        elegidos = random.sample(todos, a.muestra)
        historias = sorted({h for _, h in elegidos})
        lineas = {}
        for ahora, hs in vueltas:
            for h in hs:
                if h["historia"] in historias:
                    lineas.setdefault(h["historia"], {})[ahora] = h["notas"]
        salida = {"momentos": elegidos, "historias": {}}
        for hid, por_vuelta in lineas.items():
            todas = sorted({i for lst in por_vuelta.values() for i in lst}, key=lambda i: notas[i]["fecha"])
            salida["historias"][hid] = [{"fecha": notas[i]["fecha"], "diario": notas[i]["diario"],
                                         "titulo": notas[i]["titulo"], "id": i} for i in todas]
        Path(a.salida_muestra).write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(elegidos)} momentos de {len(historias)} historias → {a.salida_muestra}")
        return
    nov = Novedad(notas)
    marcas = json.loads(Path(a.marcas).read_text(encoding="utf-8")) if a.marcas else None
    momentos = json.loads(Path(a.momentos).read_text(encoding="utf-8"))["momentos"] if a.momentos else None
    resultados = {}
    for regla in a.reglas:
        cuenta, tituladas = simular(vueltas, regla, nov)
        r = {"titulos_dia": sum(cuenta[1:]), "primera_vuelta": cuenta[0]}
        if marcas and momentos:
            vencidos = 0
            for ahora, hid in momentos:
                t, t0 = datetime.fromisoformat(ahora), tituladas[(ahora, hid)]
                if any(t0 < datetime.fromisoformat(e) <= t for e in marcas.get(hid, [])):
                    vencidos += 1
            r["vencidos_pct"] = round(100 * vencidos / len(momentos), 1)
            r["vencidos"] = [[a[11:16], h] for a, h in momentos
                             if any(tituladas[(a, h)] < datetime.fromisoformat(e) <= datetime.fromisoformat(a)
                                    for e in marcas.get(h, []))]
        resultados[regla] = r
        print(regla, json.dumps(r, ensure_ascii=False), flush=True)
    if a.salida:
        Path(a.salida).write_text(json.dumps(resultados, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
