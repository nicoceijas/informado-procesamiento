"""Los momentos de la medición y la corrida que le corresponde a cada uno."""
from datetime import datetime, timedelta, timezone
from lib import AR, corridas
DIAS = ["2026-12-16", "2026-12-17", "2026-12-18", "2026-12-19", "2026-12-20", "2026-12-21", "2026-12-22"]
HORAS = ["00:30", "07:00", "09:00", "13:00", "19:00", "23:00"]
AJUSTE = {"2026-12-18", "2026-12-19", "2026-12-21"}          # se elige con estos días
EXTRA = [("2026-12-11", "21:00"), ("2026-12-15", "09:00"), ("2026-12-17", "21:00"), ("2026-12-18", "08:00"),
         ("2026-12-21", "09:00"), ("2026-12-22", "00:12"), ("2026-12-22", "10:54"), ("2026-12-22", "13:18")]
FIN = datetime(2026, 12, 22, 16, 18, 51, tzinfo=timezone.utc)

def momentos():
    out = [(d, h, "grilla") for d in DIAS for h in HORAS]
    out += [(d, h, "extra") for d, h in EXTRA if (d, h) not in {(a, b) for a, b, _ in out}]
    res = []
    for d, h, tipo in out:
        t = datetime.fromisoformat(f"{d}T{h}").replace(tzinfo=AR)
        if t > FIN + timedelta(minutes=5):
            continue
        res.append({"dia": d, "hora": h, "t": t, "tipo": tipo, "grupo": "ajuste" if d in AJUSTE else "confirmación"})
    return res

def corrida_en(t, cadena=None):
    """La última corrida terminada hasta t (con 5 minutos de tolerancia), en la cadena del día de t."""
    cad = cadena or "c" + t.astimezone(AR).strftime("%d")
    cs = [(f, d) for f, d in corridas(cad) if f <= t + timedelta(minutes=5)]
    return cs[-1] if cs else None
