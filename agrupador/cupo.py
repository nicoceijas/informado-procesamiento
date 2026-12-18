"""Cuidar el cupo gratis de Workers AI (18/12/2026, aprobado por Nico).

Con las vueltas por franja horaria (unas 52 por día hábil) el gasto se acerca a las 10.000 neuronas
diarias de Cloudflare. Si se pasan, Cloudflare corta y el titulador se queda sin modelo. Por eso cada
vuelta mira las neuronas de las últimas 24 horas y reparte lo que queda con este orden:

1. Los títulos: siempre (unas 1.500 neuronas por día).
2. El respaldo del juez en Cloudflare: solo mientras las últimas 24 horas estén por debajo de
   JUEZ_HASTA (7.000). Por encima, el juez usa solo Groq y, si Groq no contesta, el grupo queda como
   lo armaron las palabras.
3. Las fichas del hecho: solo mientras las últimas 24 horas estén por debajo de FICHAS_HASTA (5.000), y
   en cada vuelta como máximo lo que falta para llegar ahí (y nunca más de 600).

Si la consulta falla, la vuelta no escribe fichas y deja el respaldo del juez prendido.

Uso: python -m agrupador.cupo GITHUB_ENV  (escribe FICHAS_TOPE, EDITOR_SIN_RESPALDO y CUPO_24H)
Variables: CF_CUENTA, CF_CLAVE, CUPO_JUEZ_HASTA, CUPO_FICHAS_HASTA, CUPO_FICHAS_VUELTA.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://api.cloudflare.com/client/v4/graphql"
CONSULTA = ("query($c:String!,$d:Time!,$h:Time!){viewer{accounts(filter:{accountTag:$c}){"
            "aiInferenceAdaptiveGroups(limit:1000,filter:{datetime_geq:$d,datetime_lt:$h}){sum{totalNeurons}}}}}")


def neuronas_24h(cuenta, clave, ahora=None):
    """Neuronas de Workers AI de las últimas 24 horas, o None si la consulta falla."""
    ahora = ahora or datetime.now(timezone.utc)
    desde = (ahora - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    hasta = (ahora + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    req = urllib.request.Request(URL, data=json.dumps({"query": CONSULTA, "variables": {
        "c": cuenta, "d": desde, "h": hasta}}).encode(),
        headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json",
                 "User-Agent": "informado-cupo/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            datos = json.loads(r.read())
        filas = datos["data"]["viewer"]["accounts"][0]["aiInferenceAdaptiveGroups"]
        return sum((f.get("sum") or {}).get("totalNeurons") or 0 for f in filas)
    except (urllib.error.URLError, KeyError, IndexError, TypeError, ValueError) as e:
        print(f"cupo: no se pudo consultar el uso de Workers AI ({e})", file=sys.stderr)
        return None


def decidir(usado, juez_hasta=7000, fichas_hasta=5000, fichas_vuelta=600):
    """Devuelve (tope de fichas de esta vuelta, si el juez va sin respaldo)."""
    if usado is None:
        return 0, False
    fichas = max(0, min(fichas_vuelta, int(fichas_hasta - usado)))
    return fichas, usado >= juez_hasta


def main():
    usado = neuronas_24h(os.environ.get("CF_CUENTA", ""), os.environ.get("CF_CLAVE", ""))
    fichas, sin_respaldo = decidir(usado, float(os.environ.get("CUPO_JUEZ_HASTA", 7000)),
                                   float(os.environ.get("CUPO_FICHAS_HASTA", 5000)),
                                   float(os.environ.get("CUPO_FICHAS_VUELTA", 600)))
    texto = "sin dato" if usado is None else f"{usado:.0f} neuronas"
    print(f"cupo: últimas 24 horas, {texto}; fichas hasta {fichas} neuronas en esta vuelta; "
          f"respaldo del juez en Cloudflare {'apagado' if sin_respaldo else 'prendido'}")
    if len(sys.argv) > 1:
        with open(sys.argv[1], "a") as f:
            f.write(f"FICHAS_TOPE={fichas}\n")
            f.write(f"EDITOR_SIN_RESPALDO={'1' if sin_respaldo else ''}\n")
            f.write(f"CUPO_24H={'' if usado is None else round(usado)}\n")


if __name__ == "__main__":
    main()
