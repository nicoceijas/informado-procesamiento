"""Las medidas 1 a 3 por momento y variante. Uso: python3 medir.py [variantes...] > resultados.json"""
import json, sys
from datetime import timedelta
from lib import AR, cargar, orden, apagados, tapa_medida, mapa_futuro, VARIANTES
from momentos import momentos, corrida_en

def medir(variantes):
    res = []
    for m in momentos():
        r = corrida_en(m["t"])
        if not r:
            continue
        c = cargar(str(r[1]))
        fila = {k: m[k] for k in ("dia", "hora", "tipo", "grupo")}
        fila["corrida"] = c["ahora"].astimezone(AR).strftime("%d/%m %H:%M")
        fila["atraso_min"] = round((m["t"] - c["ahora"]).total_seconds() / 60)
        fut = None
        h = int(m["hora"][:2])
        if 7 <= h <= 19:
            r2 = corrida_en(c["ahora"] + timedelta(hours=6))
            if r2 and (c["ahora"] + timedelta(hours=6) - r2[0]).total_seconds() < 3600:
                c2 = cargar(str(r2[1]))
                fut = mapa_futuro(c, c2)
                fila["corrida_6h"] = c2["ahora"].astimezone(AR).strftime("%d/%m %H:%M")
        fila["v"] = {}
        for v in variantes:
            o = orden(c, v)
            top = o[:12]
            a, b = tapa_medida(top, c)
            d = {"n_hoy": len(o), "top": [[h["id"], h["titulo"][:90]] for h in top],
                 "tapa": a, "tapa_total": b, "apagados": apagados(top, c)}
            if fut is not None:
                d["siguen"] = sum(1 for h in top if len(fut.get(h["id"], ())) >= 3)
            fila["v"][v] = d
        res.append(fila)
        print(fila["dia"], fila["hora"], fila["corrida"], {v: (x.get("siguen"), x["tapa"], x["apagados"]) for v, x in fila["v"].items()}, file=sys.stderr, flush=True)
    return res

if __name__ == "__main__":
    vs = sys.argv[1:] or list(VARIANTES)
    json.dump(medir(vs), sys.stdout, ensure_ascii=False)
