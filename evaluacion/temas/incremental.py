"""Historias con identidad fija (alternativa 1 de la investigación del 15/12/2026).

Repite los días de las notas congeladas en vueltas de N minutos, como correría en producción, pero sin
rearmar todo en cada vuelta:
  1. Cada nota nueva se compara una sola vez con las historias activas (las que tienen notas de las
     últimas 72 horas). La medida es la misma de la unión por promedio del agrupador: la similitud
     promedio entre la nota y las notas recientes de la historia (0,3 × texto completo + 0,7 × texto sin
     nombres). Si llega a `alto`, entra; si no llega a `bajo`, abre una historia nueva; en el medio es
     «zona gris»: la decide el juez o, sin juez, el umbral de siempre (0,08).
  2. Después, las historias que cambiaron se comparan con las demás: se unen si su similitud promedio
     llega al umbral o si cumplen la segunda pasada del agrupador (nombres y asunto en común). Los pares
     parecidos que no llegan (centros a más de `editor_min`, los 3 más cercanos) son preguntas del juez,
     una sola vez por par de historias: sus números no cambian.
  3. El IDF se recalcula todas las noches con las últimas 3 semanas. Con `--nocturno`, además, se rearma
     la última semana con el agrupador de siempre y cada grupo nuevo hereda el número de la historia
     vieja con la que comparte más notas.
En cada hora de los casos guarda la foto (nota → historia) en --salida; el agrupador la usa con
PARAMS «metodo»: «fijo» y la variable ASIGNACION_DIR, y se mide con evaluar.py como siempre.

Juez: --juez no | cuenta | modelo. «cuenta» anota las preguntas sin llamar al modelo (para saber cuánto
costaría); «modelo» pregunta a Gemma con el formato corto del editor (CF_CUENTA y CF_CLAVE). Con
--solo IDS.json, el juez solo pregunta por notas o historias que tocan esos ids; las demás se deciden con
el umbral. Cada decisión queda en decisiones.jsonl de --salida.

Uso: python evaluacion/temas/incremental.py --config RUTA_DE_INFORMADO/config --salida DIR
         [--cada 10] [--alto 0.16] [--bajo 0.04] [--juez cuenta] [--nocturno] [--solo IDS.json]
"""
import argparse
import gzip
import json
import os
import sys
import tempfile
import time as _time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import scipy.sparse as sp

RAIZ = Path(__file__).resolve().parents[2]
AQUI = Path(__file__).parent
AR = timezone(timedelta(hours=-3))
VENTANA = 72 * 3600


def preparar(notas_dir, config, tmp):
    """Notas deduplicadas, con sección del clasificador y marca de servicio, ordenadas por hora."""
    os.environ["INFORMADO_CONFIG"] = str(Path(config).resolve())
    sys.path.insert(0, str(RAIZ))
    import subprocess
    import yaml
    carpeta = Path(tmp) / "notas"
    carpeta.mkdir()
    for f in sorted(Path(notas_dir).glob("*.json*")):
        crudo = gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes()
        (carpeta / f.name.replace(".gz", "")).write_bytes(crudo)
    secciones = Path(tmp) / "secciones.json"
    subprocess.run([sys.executable, "-m", "clasificador", "--notas", str(carpeta), "--config", str(config),
                    "--salida", str(secciones)], cwd=RAIZ, check=True, capture_output=True)
    from agrupador import agrupar as A
    todas = A.cargar_notas(carpeta, json.loads(secciones.read_text(encoding="utf-8")))
    cfg = yaml.safe_load((Path(config) / "fuentes.yaml").read_text(encoding="utf-8"))
    todas = A.deduplicar(todas, cfg)
    servicio = cfg.get("servicio_sin_tema", {}) or {}
    for n in todas:
        n["_t"] = datetime.fromisoformat(n["fecha"]).timestamp()
        n["dia"] = datetime.fromisoformat(n["fecha"]).astimezone(AR).date().isoformat()
        n["_servicio"] = A.categoria_servicio(n["titulo"], servicio, n.get("tema"))
    todas.sort(key=lambda n: (n["_t"], n["id"]))
    return A, todas


class Simulador:
    def __init__(self, A, todas, args):
        self.A, self.todas, self.a = A, todas, args
        self.P = A.PARAMS
        self.peso = self.P["peso_comun"]
        self.historia = {}            # id de nota → id de historia
        self.padre = {}               # uniones de historias (id → id canónico)
        self.preguntadas = set()      # pares de historias ya preguntados al juez
        self.M, self.pos = None, {}       # id de nota → (fila combinada, fila de nombres, fila sin nombres)
        self.siguiente = 0
        self.decisiones = []
        self.cuenta = Counter()
        self.solo = set(json.loads(Path(args.solo).read_text())) if args.solo else None
        self.pendientes_juez = []

    # --- historias -------------------------------------------------------------------------------
    def raiz(self, h):
        while self.padre.get(h, h) != h:
            self.padre[h] = self.padre.get(self.padre[h], self.padre[h])
            h = self.padre[h]
        return h

    def nueva(self):
        self.siguiente += 1
        return f"h{self.siguiente:05d}"

    def de(self, i):
        return self.raiz(self.historia[i])

    # --- vectores ---------------------------------------------------------------------------------
    def reajustar(self, t):
        """IDF con las últimas 3 semanas hasta t. Con ese IDF se vectorizan juntas las notas de los
        últimos 8 días y las del día que viene (el IDF solo mira el pasado)."""
        from sklearn.feature_extraction.text import TfidfVectorizer
        A = self.A
        base = [n for n in self.todas if t - 21 * 86400 <= n["_t"] <= t]
        if len(base) < 50:
            base = [n for n in self.todas if n["_t"] <= t + 86400]
        mk = lambda md: TfidfVectorizer(analyzer=A.tokens, sublinear_tf=True, min_df=md, max_df=0.25)
        vx = mk(2).fit([A.texto_nota(n) for n in base])
        vc = mk(2).fit([A.texto_comun(n) for n in base])
        vn = mk(1).fit([A.texto_nombres(n) or "x" for n in base])
        notas = [n for n in self.todas if t - 8 * 86400 <= n["_t"] <= t + 50 * 3600]
        X = vx.transform([A.texto_nota(n) for n in notas])
        Xc = vc.transform([A.texto_comun(n) for n in notas])
        Xn = vn.transform([A.texto_nombres(n) or "x" for n in notas])
        self.M = [sp.hstack([X * np.sqrt(1 - self.peso), Xc * np.sqrt(self.peso)]).tocsr(), Xn.tocsr(), Xc.tocsr()]
        self.pos = {n["id"]: k for k, n in enumerate(notas)}

    def fila(self, i, cual=0):
        return self.M[cual][self.pos[i]]

    def activas(self, t):
        """Notas ya ubicadas de las últimas 72 horas, agrupadas por historia."""
        por = defaultdict(list)
        for n in self.recientes:
            if n["_t"] >= t - VENTANA and n["id"] in self.historia:
                por[self.de(n["id"])].append(n)
        return por

    def sumas(self, por, cual=0):
        ids = list(por)
        if not ids:
            return ids, None, np.array([])
        filas, cols = [], []
        orden = []
        for k, h in enumerate(ids):
            for n in por[h]:
                filas.append(k)
                cols.append(len(orden))
                orden.append(n["id"])
        M = sp.csr_matrix((np.ones(len(filas)), (filas, cols)), shape=(len(ids), len(orden)))
        V = self.M[cual][[self.pos[i] for i in orden]]
        return ids, (M @ V).tocsr(), np.array([len(por[h]) for h in ids], dtype=float)

    # --- juez -------------------------------------------------------------------------------------
    def relevante(self, notas_a, notas_b):
        if self.solo is None:
            return True
        return any(n["id"] in self.solo for n in notas_a + notas_b)

    def centrales(self, notas):
        if len(notas) <= 4:
            return None
        from sklearn.preprocessing import normalize
        V = normalize(self.M[0][[self.pos[n["id"]] for n in notas]])
        c = normalize(np.asarray(V.mean(axis=0)))[0]
        return [notas[int(k)] for k in np.argsort(-(V @ c), kind="stable")[:2]]

    def juzgar(self, preguntas):
        """preguntas: [(notas_a, notas_b)]. Devuelve True/False/None por pregunta."""
        if not preguntas:
            return []
        if self.a.juez in ("no", "cuenta"):
            return [None] * len(preguntas)
        from agrupador import editor
        editor.VERSION = "v4"
        pares = [(a, b, self.centrales(a), self.centrales(b)) for a, b in preguntas]
        r = editor.decidir_lote_corto(pares, 10)
        return r

    # --- una vuelta -------------------------------------------------------------------------------
    def vuelta_transitorias(self, t, nuevas):
        """Variante con notas transitorias (patente de Yahoo): las notas de las últimas `transitorias` horas se
        vuelven a agrupar entre sí en cada vuelta (unión por promedio), y cada grupo entra en bloque a la
        historia fija más parecida (promedio ≥ umbral) o abre una. Pasado ese plazo, la nota queda fija."""
        from scipy.cluster.hierarchy import fcluster, linkage
        from scipy.spatial.distance import squareform
        P, a = self.P, self.a
        limite = t - a.transitorias * 3600
        trans = [n for n in self.recientes if n["_t"] >= limite]
        previa = {n["id"]: self.de(n["id"]) for n in trans if n["id"] in self.historia}
        for n in trans:
            self.historia.pop(n["id"], None)
        por = self.activas(t)
        ids, C, tam = self.sumas(por)
        idx = {h: k for k, h in enumerate(ids)}
        V = self.M[0][[self.pos[n["id"]] for n in trans]]
        if len(trans) >= 2:
            sim = (V @ V.T).toarray()
            dist = 1.0 - np.clip(sim, 0.0, 1.0)
            np.fill_diagonal(dist, 0.0)
            et = fcluster(linkage(squareform(dist, checks=False), method="average"),
                          t=1.0 - P["umbral_promedio"], criterion="distance")
        else:
            et = np.ones(len(trans), dtype=int)
        grupos = defaultdict(list)
        for k, e in enumerate(et):
            grupos[e].append(k)
        tocadas = set()
        for g in grupos.values():
            Sg = V[g].sum(axis=0)
            mejor, s = None, 0.0
            if C is not None and len(ids):
                raw = np.asarray(C @ np.asarray(Sg).ravel()).ravel() / (tam * len(g))
                k = int(raw.argmax())
                mejor, s = ids[k], float(raw[k])
            decision = "entra" if mejor is not None and s >= a.alto else ("nueva" if mejor is None or s < a.bajo else "gris")
            self.cuenta["grupos_" + decision] += 1
            if decision == "gris":
                decision = "entra" if s >= P["umbral_promedio"] else "nueva"
            if decision == "entra":
                h = mejor
            else:
                # el grupo conserva el número que ya tenía la mayoría de sus notas (si era transitorio)
                viejos = Counter(previa.get(trans[k]["id"]) for k in g if previa.get(trans[k]["id"]))
                h = next((x for x, _ in viejos.most_common() if x not in idx and x not in tocadas), None) or self.nueva()
            for k in g:
                self.historia[trans[k]["id"]] = h
            tocadas.add(h)
            for k in g:
                if trans[k] in nuevas:
                    self.cuenta["notas"] += 1
                    self.decisiones.append({"t": int(t), "nota": trans[k]["id"], "historia": mejor,
                                            "sim": round(s, 4), "decision": decision, "grupo": len(g)})
        if tocadas:
            self.unir(t, tocadas)

    def vuelta(self, t, nuevas):
        a = self.a
        if a.transitorias:
            return self.vuelta_transitorias(t, nuevas)
        por = self.activas(t)
        ids, C, tam = self.sumas(por)
        idx = {h: k for k, h in enumerate(ids)}
        tocadas = set()
        grises = []
        locales = defaultdict(list)   # historias que recibieron notas en esta vuelta (sumas parciales)
        for n in nuevas:
            v = self.fila(n["id"])
            sims = {}
            if C is not None and len(ids):
                raw = np.asarray((C @ v.T).todense()).ravel()
                for h, k in idx.items():
                    if raw[k] > 0:
                        sims[h] = raw[k]
            # notas de esta misma vuelta
            for h, lst in locales.items():
                extra = float((self.M[0][[self.pos[m["id"]] for m in lst]] @ v.T).sum())
                sims[h] = sims.get(h, 0.0) + extra
            prom = {h: (sims[h] / ((tam[idx[h]] if h in idx else 0) + len(locales.get(h, [])))) for h in sims}
            orden = sorted(prom.items(), key=lambda x: -x[1])
            mejor, s = orden[0] if orden else (None, 0.0)
            segundo = orden[1][1] if len(orden) > 1 else 0.0
            if mejor is not None and s >= a.alto:
                decision = "entra"
            elif mejor is None or s < a.bajo:
                decision = "nueva"
            else:
                decision = "gris"
            self.cuenta["notas"] += 1
            self.cuenta[decision] += 1
            reg = {"t": int(t), "nota": n["id"], "historia": mejor, "sim": round(float(s), 4),
                   "segunda": round(float(segundo), 4), "decision": decision}
            if decision == "gris":
                notas_h = por.get(mejor, []) + locales.get(mejor, [])
                rel = self.relevante(notas_h, [n])
                reg["relevante"] = rel
                if rel and a.juez == "modelo":
                    grises.append((n, mejor, notas_h, reg))
                    self.decisiones.append(reg)
                    continue
                decision = "entra" if s >= self.P["umbral_promedio"] else "nueva"
                reg["sin_juez"] = decision
            self.decisiones.append(reg)
            h = mejor if decision == "entra" else self.nueva()
            self.historia[n["id"]] = h
            locales[h].append(n)
            tocadas.add(h)
        # zona gris con el juez: una pregunta por nota, en lote
        if grises:
            r = self.juzgar([(notas_h, [n]) for n, _, notas_h, _ in grises])
            for (n, mejor, _, reg), x in zip(grises, r):
                reg["juez"] = x
                if x is None:
                    x = reg["sim"] >= self.P["umbral_promedio"]
                h = mejor if x else self.nueva()
                self.historia[n["id"]] = h
                tocadas.add(h)
        if tocadas:
            self.unir(t, tocadas)

    def unir(self, t, tocadas):
        """Une historias: promedio ≥ umbral, o la segunda pasada (nombres y asunto), o el juez."""
        from sklearn.preprocessing import normalize
        P, a = self.P, self.a
        por = self.activas(t)
        ids, C, tam = self.sumas(por, 0)
        if len(ids) < 2:
            return
        _, Cn, _ = self.sumas(por, 1)
        _, Cc, _ = self.sumas(por, 2)
        idx = {h: k for k, h in enumerate(ids)}
        T = [idx[self.raiz(h)] for h in tocadas if self.raiz(h) in idx]
        T = sorted(set(T))
        if not T:
            return
        prom = np.asarray((C[T] @ C.T).todense()) / (tam[T][:, None] * tam[None, :])
        cen = normalize(C)
        cos = np.asarray((cen[T] @ cen.T).todense())
        nn, cc = normalize(Cn), normalize(Cc)
        s_n = np.asarray((nn[T] @ nn.T).todense())
        s_c = np.asarray((cc[T] @ cc.T).todense())
        uniones, preguntas = [], []
        for r, k in enumerate(T):
            prom[r, k] = cos[r, k] = s_n[r, k] = s_c[r, k] = -1
            for j in np.nonzero(prom[r] >= P["umbral_promedio"])[0]:
                uniones.append((ids[k], ids[j], "promedio"))
            if P.get("centro_nombres") and not a.sin_nombres:
                for j in np.nonzero((s_n[r] >= P["centro_nombres"]) & (s_c[r] >= P["centro_comun"]))[0]:
                    uniones.append((ids[k], ids[j], "nombres"))
            if a.juez != "no":
                for j in np.argsort(-cos[r])[:P["editor_vecinos"]]:
                    j = int(j)
                    if cos[r, j] < P["editor_min"] or prom[r, j] >= P["umbral_promedio"]:
                        continue
                    par = tuple(sorted((ids[k], ids[j])))
                    if par in self.preguntadas:
                        continue
                    self.preguntadas.add(par)
                    na, nb = por[ids[k]], por[ids[j]]
                    rel = self.relevante(na, nb)
                    reg = {"t": int(t), "union": list(par), "cos": round(float(cos[r, j]), 4),
                           "prom": round(float(prom[r, j]), 4), "relevante": rel}
                    self.cuenta["preguntas_union"] += 1
                    self.decisiones.append(reg)
                    if rel and a.juez == "modelo":
                        preguntas.append((na, nb, par, reg))
        if preguntas:
            r = self.juzgar([(na, nb) for na, nb, _, _ in preguntas])
            for (_, _, par, reg), x in zip(preguntas, r):
                reg["juez"] = x
                if x:
                    uniones.append((par[0], par[1], "juez"))
        for x, y, motivo in uniones:
            rx, ry = self.raiz(x), self.raiz(y)
            if rx != ry:
                viejo, nuevo = sorted([rx, ry])   # queda el número más viejo
                self.padre[nuevo] = viejo
                self.cuenta["union_" + motivo] += 1

    def nocturno(self, t):
        """Rearma la última semana con el agrupador de siempre y hereda los números por mayor coincidencia."""
        A = self.A
        semana = [n for n in self.recientes if t - 7 * 86400 <= n["_t"] <= t and n["id"] in self.historia]
        if len(semana) < 3:
            return
        filas = [self.pos[n["id"]] for n in semana]
        V, Vn, Vc = (m[filas] for m in self.M)
        sim = (V @ V.T).toarray()
        A._VECTORES, A._VECTORES_NOMBRES, A._VECTORES_COMUN = V, Vn, Vc
        A._NOTAS_SEMANA, A._DIARIOS = semana, [n["diario"] for n in semana]
        editor = A.PARAMS.get("editor")
        A.PARAMS["editor"] = 0
        grupos = A.grupos_promedio(list(range(len(semana))), sim, [n["_t"] for n in semana],
                                   A.PARAMS["umbral_promedio"])
        A.PARAMS["editor"] = editor
        usados = set()
        for g in sorted(grupos, key=len, reverse=True):
            cuenta = Counter(self.de(semana[i]["id"]) for i in g)
            h = next((h for h, _ in cuenta.most_common() if h not in usados), None) or self.nueva()
            usados.add(h)
            for i in g:
                self.historia[semana[i]["id"]] = h
        self.cuenta["nocturnos"] += 1

    # --- foto para la evaluación ------------------------------------------------------------------
    def foto(self, ahora, salida):
        t = ahora.timestamp()
        mapa = {n["id"]: self.de(n["id"]) for n in self.todas
                if t - 8 * 86400 <= n["_t"] <= t and n["id"] in self.historia}
        nombre = ahora.astimezone(AR).strftime("%Y-%m-%dT%H%M") + ".json"
        (Path(salida) / nombre).write_text(json.dumps(mapa), encoding="utf-8")

    def correr(self, horas_foto, salida):
        a = self.a
        paso = a.cada * 60
        candidatas = [n for n in self.todas if not n["_servicio"]]
        inicio = candidatas[0]["_t"] - candidatas[0]["_t"] % paso + paso
        fin = max(h.timestamp() for h in horas_foto)
        fotos = sorted(horas_foto)
        k = 0
        t = inicio
        ultimo_ajuste = None
        self.recientes = []
        dia_ajuste = None
        reloj = _time.time()
        while t <= fin + 1:
            dia = datetime.fromtimestamp(t, AR)
            if dia_ajuste is None or (dia.hour == 3 and dia.minute < a.cada and dia.date() != dia_ajuste):
                self.reajustar(t)
                dia_ajuste = dia.date()
                if a.nocturno and self.historia:
                    self.nocturno(t)
            nuevas = []
            while k < len(candidatas) and candidatas[k]["_t"] <= t:
                nuevas.append(candidatas[k])
                k += 1
            if nuevas:
                self.recientes.extend(nuevas)
                self.recientes = [n for n in self.recientes if n["_t"] >= t - 8 * 86400]
                self.vuelta(t, nuevas)
            while fotos and fotos[0].timestamp() <= t:
                self.foto(fotos.pop(0), salida)
            t += paso
        print(f"simulación: {_time.time() - reloj:.0f} s", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--notas", default=str(AQUI / "notas"))
    ap.add_argument("--config", required=True)
    ap.add_argument("--casos", default=str(AQUI / "casos.json"))
    ap.add_argument("--salida", required=True)
    ap.add_argument("--cada", type=int, default=10)
    ap.add_argument("--alto", type=float, default=0.16)
    ap.add_argument("--bajo", type=float, default=0.04)
    ap.add_argument("--juez", default="cuenta", choices=["no", "cuenta", "modelo"])
    ap.add_argument("--nocturno", action="store_true")
    ap.add_argument("--solo")
    ap.add_argument("--transitorias", type=float, default=0, help="horas en que una nota se sigue reagrupando")
    ap.add_argument("--sin-nombres", action="store_true", help="sin la unión por nombres y asunto entre historias")
    a = ap.parse_args()
    Path(a.salida).mkdir(parents=True, exist_ok=True)
    casos = json.loads(Path(a.casos).read_text(encoding="utf-8"))["casos"]
    horas = sorted({datetime.fromisoformat(c["ahora"]) for c in casos})
    with tempfile.TemporaryDirectory() as tmp:
        A, todas = preparar(a.notas, a.config, tmp)
    sim = Simulador(A, todas, a)
    sim.correr(horas, a.salida)
    with open(Path(a.salida) / "decisiones.jsonl", "w", encoding="utf-8") as f:
        for d in sim.decisiones:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    dias = (max(h.timestamp() for h in horas) - todas[0]["_t"]) / 86400
    resumen = {**sim.cuenta, "dias": round(dias, 1), "parametros": vars(a)}
    if a.juez == "modelo":
        from agrupador import editor
        editor.guardar_cache()
        c = editor._cargar_cache()
        resumen["neuronas"] = c.get("_neuronas")
        resumen["pedidos"] = editor.pedidos
    (Path(a.salida) / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(resumen, ensure_ascii=False))


if __name__ == "__main__":
    main()
