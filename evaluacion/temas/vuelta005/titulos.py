"""Medida 4: estabilidad de los 12 y títulos por día con la regla del titulador (planear, sin modelo).
Uso: python3 titulos.py CADENA [variantes...]  (la cadena del día D arranca a las 18 h del día anterior)"""
import gzip, json, sys
from datetime import datetime
sys.path.insert(0, "/home/user/informado-titulos")
from titulador.produccion import planear, huella, foto
from lib import AR, cargar, orden, corridas, VARIANTES

def simular(cadena, variantes):
    dia = None
    cs = corridas(cadena)
    dia = max(f.astimezone(AR).date() for f, _ in cs)  # el día de la cadena (la última corrida)
    dia = datetime.strptime("2026-12-" + cadena[1:], "%Y-%m-%d").date() if cadena[1:].isdigit() else dia
    out = {}
    for v in variantes:
        anterior, prev_top = None, None
        titulos_dia, cambios, vueltas, hoy_titulos = 0, [], 0, 0
        for f, d in cs:
            c = cargar(str(d))
            a = json.loads(gzip.open(d / "actual.json.gz").read())
            ids = [h["id"] for h in orden(c, v)]
            a["hoy"]["historias"] = ids
            tit, pend, hist = planear(a, anterior, c["ahora"])
            for pid in pend:
                hh = hist[pid]
                tit[pid] = {"titulo": "x", "huella": huella(hh), "foto": foto(hh), "foto_ids": [n["id"] for n in hh["notas"]],
                            "generado": c["ahora"].isoformat(timespec="seconds")}
            anterior = {"titulos": tit}
            top = ids[:12]
            if f.astimezone(AR).date() == dia:
                titulos_dia += len(pend)
                hoy_titulos += len([p for p in pend if p in top])
                if prev_top is not None:
                    cambios.append(len(set(top) - set(prev_top)))
                vueltas += 1
            prev_top = top
        out[v] = {"dia": dia.isoformat(), "vueltas": vueltas, "titulos": titulos_dia, "titulos_hoy12": hoy_titulos,
                  "cambios_prom": round(sum(cambios) / len(cambios), 2) if cambios else None, "cambios_total": sum(cambios)}
        print(cadena, v, out[v], file=sys.stderr, flush=True)
    return out

if __name__ == "__main__":
    cad = sys.argv[1]
    vs = sys.argv[2:] or list(VARIANTES)
    json.dump(simular(cad, vs), sys.stdout)
