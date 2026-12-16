"""Ficha del hecho por nota (alternativa 2 de la investigación del 15/12/2026).

El modelo lee el título y la bajada de cada nota una sola vez y escribe una ficha:
  - hecho: qué pasó, en 5 a 10 palabras y sin nombres propios;
  - protagonistas: hasta 3 nombres propios (en un partido, los dos equipos);
  - país donde ocurre el hecho;
  - tipo de hecho (partido, sesión, fallo, paro…);
  - fecha del hecho, si se puede deducir.
La ficha se guarda con el id de la nota y no se vuelve a pedir. Se piden de a 20 notas por pedido,
con Gemma 4 26B en Cloudflare Workers AI (CF_CUENTA y CF_CLAVE), y se anotan las neuronas que informa
Cloudflare en cada respuesta.

Uso: python -m agrupador.fichas DATOS_NOTAS_DIR FICHAS.json [--dias 8] [--tope 600]
Variables: FICHAS_TOPE_NEURONAS (tope de la vuelta, por defecto 600), FICHAS_LOTE (20).
"""
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

URL = "https://api.cloudflare.com/client/v4/accounts/{cuenta}/ai/v1/chat/completions"
MODELO = "@cf/google/gemma-4-26b-a4b-it"
AR = timezone(timedelta(hours=-3))
SISTEMA = """Para cada nota de un diario argentino (fecha de publicación, título y bajada) escribí una ficha en UNA línea, con este formato:
N|hecho|protagonistas|país|tipo|fecha
- hecho: qué pasó, en 5 a 10 palabras, SIN nombres propios (ni personas, ni equipos, ni partidos, ni organizaciones, ni lugares): «el presidente vetó una ley», «un club ganó un partido de playoffs».
- protagonistas: hasta 3 nombres propios principales, separados por «;». En un partido, los dos equipos.
- país: dónde ocurre el hecho (Argentina, Estados Unidos, Francia…).
- tipo: una palabra: partido, elección, sesión, ley, fallo, causa, paro, protesta, anuncio, declaración, dato, acto, accidente, crimen, acuerdo, medida, conflicto, otro.
- fecha: el día del hecho como AAAA-MM-DD si se puede deducir de la nota y de su fecha de publicación; si no, vacío.
Respondé solo las líneas, una por nota y en el mismo orden, empezando por el número de la nota (no escribas la letra N). Ejemplo para la nota 1:
1|el banco central bajó la tasa de interés|BCRA;Santiago Bausili|Argentina|medida|2026-11-24"""


def cargar_notas(carpeta):
    notas = {}
    for f in sorted(Path(carpeta).glob("*.json*")):
        crudo = gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes()
        notas.update(json.loads(crudo.decode("utf-8")))
    return notas


def linea_nota(k, n):
    dia = datetime.fromisoformat(n["fecha"]).astimezone(AR).date().isoformat()
    bajada = (n.get("bajada") or "").strip()[:220]
    return f"{k}. [{dia}] {n['titulo'].strip()}" + (f" — {bajada}" if bajada else "")


def pedir(texto, n, uso):
    cuerpo = {"model": MODELO, "temperature": 0, "max_completion_tokens": 45 * n + 40,
              "chat_template_kwargs": {"enable_thinking": False},
              "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": texto}]}
    req = urllib.request.Request(URL.format(cuenta=os.environ["CF_CUENTA"]), data=json.dumps(cuerpo).encode(),
                                 headers={"Authorization": f"Bearer {os.environ['CF_CLAVE']}",
                                          "Content-Type": "application/json"})
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                resp = json.loads(r.read())
            u = resp.get("usage") or {}
            uso["neuronas"] = round(uso["neuronas"] + float(u.get("neurons") or 0), 2)
            uso["tokens_entrada"] += u.get("prompt_tokens", 0)
            uso["tokens_salida"] += u.get("completion_tokens", 0)
            uso["pedidos"] += 1
            return (resp["choices"][0]["message"].get("content") or "").strip()
        except urllib.error.HTTPError as e:
            cuerpo_error = e.read().decode(errors="replace")[:300]
            print(f"fichas: HTTP {e.code}: {cuerpo_error}", file=sys.stderr)
            if e.code == 429 and "daily" in cuerpo_error.lower():
                return None   # se agotó el cupo del día: se corta
            time.sleep(20 * (intento + 1))
        except Exception as e:
            print(f"fichas: error: {e}", file=sys.stderr)
            time.sleep(20 * (intento + 1))
    return None


def leer(salida, n):
    """{posición: ficha} a partir de las líneas «N|hecho|protagonistas|país|tipo|fecha»."""
    fichas = {}
    for linea in salida.splitlines():
        m = re.match(r"\s*(\d+)\s*[.)|:-]?\s*\|?(.*)", linea)
        if not m:
            continue
        k = int(m.group(1))
        partes = [p.strip() for p in m.group(2).split("|")]
        if partes and partes[0].upper() == "N":   # 15/12: a veces el modelo copia la «N» del formato
            partes = partes[1:]
        if not 1 <= k <= n or len(partes) < 4:
            continue
        partes += [""] * (5 - len(partes))
        fecha = partes[4] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", partes[4] or "") else ""
        fichas[k] = {"hecho": partes[0], "protagonistas": [p.strip() for p in partes[1].split(";") if p.strip()],
                     "pais": partes[2], "tipo": partes[3].lower(), "fecha": fecha}
    return fichas


def main():
    """Producción (16/12): completa las fichas de las notas de los últimos --dias días que no tienen, de
    la más nueva a la más vieja, hasta --tope neuronas, y borra las de notas más viejas."""
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("notas_dir")
    ap.add_argument("salida")
    ap.add_argument("--dias", type=float, default=8)
    ap.add_argument("--tope", type=float, default=float(os.environ.get("FICHAS_TOPE_NEURONAS", "600")))
    a = ap.parse_args()
    salida_ruta = Path(a.salida)
    notas = cargar_notas(a.notas_dir)
    desde = datetime.now(timezone.utc) - timedelta(days=a.dias)
    semana = sorted((n for n in notas.values() if datetime.fromisoformat(n["fecha"]) >= desde),
                    key=lambda n: n["fecha"], reverse=True)
    ids_semana = {n["id"] for n in semana}
    datos = json.loads(salida_ruta.read_text(encoding="utf-8")) if salida_ruta.exists() else {}
    fichas = {i: f for i, f in datos.get("fichas", {}).items() if i in ids_semana}
    datos["fichas"] = fichas
    uso = datos.setdefault("_uso", {"neuronas": 0.0, "tokens_entrada": 0, "tokens_salida": 0, "pedidos": 0})
    lote = int(os.environ.get("FICHAS_LOTE", "20"))
    faltan = [n["id"] for n in semana if n["id"] not in fichas]
    inicio = uso["neuronas"]
    if not os.environ.get("CF_CUENTA") or not os.environ.get("CF_CLAVE"):
        print("fichas: sin clave de Cloudflare, no se piden", file=sys.stderr)
        faltan = []
    print(f"fichas: {len(faltan)} por pedir, {len(fichas)} guardadas", file=sys.stderr)
    for k in range(0, len(faltan), lote):
        if uso["neuronas"] - inicio >= a.tope:
            print(f"fichas: tope de {a.tope} neuronas; quedan para la vuelta siguiente", file=sys.stderr)
            break
        grupo = faltan[k:k + lote]
        r = pedir("\n".join(linea_nota(j + 1, notas[i]) for j, i in enumerate(grupo)), len(grupo), uso)
        if r is None:
            break
        for j, f in leer(r, len(grupo)).items():
            fichas[grupo[j - 1]] = f
    salida_ruta.parent.mkdir(parents=True, exist_ok=True)
    salida_ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"fichas": len(fichas), "neuronas_esta_vuelta": round(uso["neuronas"] - inicio, 1)}))


if __name__ == "__main__":
    main()
