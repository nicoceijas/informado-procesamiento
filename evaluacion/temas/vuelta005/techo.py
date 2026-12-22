"""Techo de la medida 1: si se eligieran las 12 historias que de verdad siguieron (las de más diarios en las 6 h siguientes)."""
import json, sys
from datetime import timedelta
from lib import cargar, mapa_futuro, VIG
from momentos import momentos, corrida_en
out = []
for m in momentos():
    if not 7 <= int(m["hora"][:2]) <= 19: continue
    r = corrida_en(m["t"])
    if not r: continue
    c = cargar(str(r[1]))
    r2 = corrida_en(c["ahora"] + timedelta(hours=6))
    if not r2 or (c["ahora"] + timedelta(hours=6) - r2[0]).total_seconds() >= 3600: continue
    fut = mapa_futuro(c, cargar(str(r2[1])))
    elegibles = [h for h in c["hs"] if VIG.entra_en_hoy(h["notas"], c["ahora"])]
    n3 = sum(1 for h in elegibles if len(fut.get(h["id"], ())) >= 3)
    out.append((m["dia"], m["hora"], min(n3, 12), n3))
for x in out: print(*x)
print("promedio techo", sum(x[2] for x in out) / len(out), len(out))
