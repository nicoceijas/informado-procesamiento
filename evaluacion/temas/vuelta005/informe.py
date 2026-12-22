"""Tablas de la vuelta 005 a partir de resultados.json (medir.py) y titulos_*.json (titulos.py)."""
import os
import glob, json, sys
from collections import defaultdict
M = os.environ.get("VUELTA005_DIR", "/tmp/vuelta005") + "/"
res = json.load(open(sys.argv[1] if len(sys.argv) > 1 else M + "resultados.json"))
vs = list(res[0]["v"])
tit = defaultdict(dict)
for f in sorted(glob.glob(M + "titulos_c*.json")):
    for v, d in json.load(open(f)).items():
        tit[v][d["dia"]] = d

def agg(filtro):
    out = {}
    for v in vs:
        s = [r["v"][v]["siguen"] for r in res if filtro(r) and "siguen" in r["v"][v]]
        ta = sum(r["v"][v]["tapa"] for r in res if filtro(r)); tt = sum(r["v"][v]["tapa_total"] for r in res if filtro(r))
        ap = [r["v"][v]["apagados"] for r in res if filtro(r)]
        out[v] = {"siguen": sum(s) / len(s) if s else None, "n_siguen": len(s), "tapa": ta, "tapa_total": tt,
                  "tapa_pct": 100 * ta / tt if tt else None, "apagados": sum(ap) / len(ap), "n": len(ap)}
    return out

def tabla(nombre, filtro, dias=None):
    a = agg(filtro)
    print(f"\n### {nombre}\n")
    print("| Variante | 1. Se sigue hablando (de 12) | 2. En tapa | 3. Apagados (de 12) | 4a. Cambian por vuelta | 4b. Títulos por día | vs V0 |")
    print("|---|---|---|---|---|---|---|")
    for v in vs:
        x = a[v]
        ds = [d for d in (dias or tit[v].keys()) if d in tit[v]]
        tt = [tit[v][d]["titulos"] for d in ds]; cb = [tit[v][d]["cambios_prom"] for d in ds if tit[v][d]["cambios_prom"] is not None]
        t0 = [tit["V0"][d]["titulos"] for d in ds if d in tit["V0"]]
        tpd = sum(tt) / len(tt) if tt else None
        rel = f"{100 * (sum(tt) / sum(t0) - 1):+.0f} %" if tt and t0 and sum(t0) else "—"
        print(f"| {v} | {x['siguen']:.2f} ({x['n_siguen']} momentos) | {x['tapa']} de {x['tapa_total']} ({x['tapa_pct']:.1f} %) | {x['apagados']:.2f} | "
              f"{(sum(cb) / len(cb)) if cb else float('nan'):.2f} | {tpd if tpd is not None else float('nan'):.0f} | {rel} |")
    return a

AJ = {"2026-12-18", "2026-12-19", "2026-12-21"}
if __name__ == "__main__":
    tabla("Todos los momentos", lambda r: True)
    tabla("Días de ajuste (18, 19 y 21/12)", lambda r: r["dia"] in AJ, sorted(AJ))
    tabla("Días de confirmación (11, 15, 16, 17, 20 y 22/12)", lambda r: r["dia"] not in AJ, ["2026-12-16", "2026-12-17", "2026-12-20", "2026-12-22"])
    tabla("Los 5 momentos de la vuelta 004", lambda r: (r["dia"], r["hora"]) in {("2026-12-11", "21:00"), ("2026-12-15", "09:00"), ("2026-12-17", "21:00"), ("2026-12-18", "08:00"), ("2026-12-21", "09:00")})
