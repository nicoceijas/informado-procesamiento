"""Vigencia de una historia: cuánto pesa ahora, y no cuánto se habló de ella.

Vuelta 004 de Informado (22/12/2026, D-080): Informado habla de ahora mismo, de lo que pasa en un rato
y del futuro. Lo que ya pasó pesa menos en el orden de Hoy (no en la pantalla). Se calcula sin IA:

1. Presencia. De cada diario cuenta una sola nota por día, la que más pesa: 0,25 + peso_jerarquia(nota).
   Publicar mucho no suma.
2. Antigüedad. Cada 24 horas, la nota pesa la mitad.
3. Acontecido. Si al menos 3 diarios nombran una fecha que ya pasó, y ninguna fecha de hoy o futura llega
   a 3 diarios, la vigencia de toda la historia se multiplica por 0,5.

Hoy (`hoy.historias`) se ordena por vigencia, de mayor a menor, con `puesto` de desempate, y entran las
historias con alguna nota en las últimas ENTRA_H horas. El interruptor es PARAMS["vigencia"] de agrupar.py.
"""
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from .fechas import fechas_en
from .texto import normalizar

AR = timezone(timedelta(hours=-3))
VIDA_MEDIA_H = 24          # cada 24 horas, una nota pesa la mitad
FACTOR_ACONTECIDO = 0.5    # descuento de la historia cuyo hecho ya pasó
MIN_DIARIOS_FECHA = 3      # diarios que tienen que nombrar la misma fecha
ENTRA_H = 48               # una historia sin notas en este plazo no entra en Hoy


def _fechas(nota):
    """Los días sueltos que nombra la nota (no los rangos), de 3 días antes a 14 después de publicada."""
    pub = datetime.fromisoformat(nota["fecha"]).astimezone(AR).date()
    txt = normalizar(nota["titulo"] + " " + (nota.get("bajada") or ""))
    return {b for a, b in fechas_en(txt, pub) if a == b and -3 <= (b - pub).days <= 14}


def estado(notas, ahora):
    """«por_venir», «acontecido» o «sin_fecha», según las fechas que nombran al menos 3 diarios."""
    hoy, diarios = ahora.astimezone(AR).date(), defaultdict(set)
    for n in notas:
        for d in _fechas(n):
            diarios[d].add(n["diario"])
    firmes = [d for d, quienes in diarios.items() if len(quienes) >= MIN_DIARIOS_FECHA]
    if any(d >= hoy for d in firmes):
        return "por_venir"
    return "acontecido" if firmes else "sin_fecha"


def vigencia(notas, ahora, peso_jerarquia):
    """Devuelve (peso, estado). De cada diario cuenta una sola nota por día: la que más pesa."""
    mejor = {}
    for n in notas:
        f = datetime.fromisoformat(n["fecha"])
        horas = max((ahora - f).total_seconds() / 3600, 0)
        w = (0.25 + peso_jerarquia(n)) * 0.5 ** (horas / VIDA_MEDIA_H)
        clave = (n["diario"], f.astimezone(AR).date())
        mejor[clave] = max(mejor.get(clave, 0), w)
    e = estado(notas, ahora)
    return sum(mejor.values()) * (FACTOR_ACONTECIDO if e == "acontecido" else 1), e


def entra_en_hoy(notas, ahora):
    """Si la historia tiene alguna nota en las últimas ENTRA_H horas."""
    corte = (ahora - timedelta(hours=ENTRA_H)).timestamp()
    return any(datetime.fromisoformat(n["fecha"]).timestamp() >= corte for n in notas)
