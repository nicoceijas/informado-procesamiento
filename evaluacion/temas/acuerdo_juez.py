"""Prueba de acuerdo (17/12): otro modelo contesta los mismos pares que ya contestó Gemma en Cloudflare
(formato corto, mismas instrucciones) y se mide:
  - cuánto coincide con Gemma (que dio el 97,8 % de la 21b);
  - cuánto acierta en los pares que los casos permiten juzgar (notas del mismo caso: «sí»; notas de un caso
    contra sus «no_van»: «no»).
Uso: python evaluacion/temas/acuerdo_juez.py MODELO [MODELO…]  (Groq, con GROQ_API_KEY)
Variables: ACUERDO_PARES (300), ACUERDO_LOTE (10). Escribe resultados/acuerdo_juez.json.
"""
import json, os, random, re, sys, time, urllib.error, urllib.request
sys.path.insert(0, os.getcwd())
sys.path.insert(0, "evaluacion/temas")
from agrupador import editor
import similitud as S

cache = json.load(open("evaluacion/temas/resultados/editor_cache.json"))
gemma = [v for k, v in cache.items() if k.startswith("corto:cloudflare") and v.get("a") and v.get("mismo_asunto") is not None]
random.seed(17)
si = [v for v in gemma if v["mismo_asunto"]]
no = [v for v in gemma if not v["mismo_asunto"]]
n = int(os.environ.get("ACUERDO_PARES", "300"))
pares = random.sample(si, min(len(si), n // 2)) + random.sample(no, min(len(no), n - min(len(si), n // 2)))
random.shuffle(pares)

# Etiquetas de los casos
notas = S.cargar_notas()
por_titulo = {}
for i, x in notas.items():
    por_titulo.setdefault(S.normalizar_titulo(x["titulo"]), i)
casos = json.load(open("evaluacion/temas/casos.json"))["casos"]
caso_si = {i: c["id"] for c in casos for i in c["notas"]}
caso_no = {}
for c in casos:
    for i in c.get("no_van", []):
        caso_no.setdefault(i, set()).add(c["id"])


def ids(texto):
    return {por_titulo.get(S.normalizar_titulo(l[2:] if l.startswith("- ") else l)) for l in texto.splitlines()} - {None}


def oro(p):
    a, b = ids(p["a"]), ids(p["b"])
    ca, cb = {caso_si[i] for i in a if i in caso_si}, {caso_si[i] for i in b if i in caso_si}
    if ca and cb:
        return bool(ca & cb) if (ca & cb or (len(ca) == 1 and len(cb) == 1)) else None
    if any(c in caso_no.get(i, ()) for c in ca for i in b) or any(c in caso_no.get(i, ()) for c in cb for i in a):
        return False
    return None


etiquetas = [oro(p) for p in pares]
print(f"{len(pares)} pares ({len(si)} sí y {len(no)} no disponibles); con etiqueta de los casos: "
      f"{sum(e is not None for e in etiquetas)}", flush=True)


def pedir(modelo, lote):
    texto = "\n\n".join(f"{k + 1}.\nA:\n{p['a']}\nB:\n{p['b']}" for k, p in enumerate(lote))
    cuerpo = {"model": modelo, "temperature": 0, "max_completion_tokens": 8 * len(lote) + 20,
              "messages": [{"role": "system", "content": editor.SISTEMA_CORTO}, {"role": "user", "content": texto}]}
    if "gpt-oss" in modelo:
        cuerpo.update({"reasoning_effort": "low", "include_reasoning": False, "max_completion_tokens": 1500})
    else:
        cuerpo["reasoning_effort"] = "none"
    for intento in range(6):
        t0 = time.time()
        try:
            req = urllib.request.Request(editor.URL_GROQ, data=json.dumps(cuerpo).encode(),
                                         headers={"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}",
                                                  "Content-Type": "application/json", "User-Agent": editor.AGENTE})
            with urllib.request.urlopen(req, timeout=120) as r:
                resp = json.loads(r.read())
            salida = (resp["choices"][0]["message"].get("content") or "").strip()
            vistos = {int(x): l.upper() == "S" for x, l in re.findall(r"(\d+)\s*[:.)-]?\s*([SsNn])\b", salida)}
            return [vistos.get(k + 1) for k in range(len(lote))], resp.get("usage") or {}, round(time.time() - t0, 1)
        except urllib.error.HTTPError as e:
            cuerpo_err = e.read().decode(errors="replace")[:200]
            espera = e.headers.get("retry-after") if e.headers else None
            print(f"  HTTP {e.code} (espera {espera}): {cuerpo_err}", flush=True)
            try:
                espera = float(espera)
            except (TypeError, ValueError):
                espera = 15 * (intento + 1)
            if e.code != 429 or espera > 600:
                return [None] * len(lote), {}, 0
            time.sleep(espera + 1)
    return [None] * len(lote), {}, 0


salida = {"pares": len(pares), "etiquetados": sum(e is not None for e in etiquetas), "modelos": {}}
gemma_r = [p["mismo_asunto"] for p in pares]
ok_gemma = [g == e for g, e in zip(gemma_r, etiquetas) if e is not None]
salida["gemma_acierto_casos"] = round(100 * sum(ok_gemma) / max(1, len(ok_gemma)), 1)
lote_n = int(os.environ.get("ACUERDO_LOTE", "10"))
for modelo in sys.argv[1:]:
    respuestas, tok_e, tok_s, tiempos = [], 0, 0, []
    for k in range(0, len(pares), lote_n):
        r, uso, seg = pedir(modelo, pares[k:k + lote_n])
        respuestas += r
        tok_e += uso.get("prompt_tokens", 0)
        tok_s += uso.get("completion_tokens", 0)
        tiempos.append(seg)
        time.sleep(float(os.environ.get("ACUERDO_PAUSA", "8")))   # 8.000 tokens por minuto
    validas = [(m, g) for m, g in zip(respuestas, gemma_r) if m is not None]
    acuerdo = sum(m == g for m, g in validas)
    con_e = [(m, e) for m, e in zip(respuestas, etiquetas) if m is not None and e is not None]
    r = {"respondidos": len(validas), "acuerdo_con_gemma": round(100 * acuerdo / max(1, len(validas)), 1),
         "si_de_gemma_que_dice_si": round(100 * sum(m and g for m, g in validas) / max(1, sum(g for _, g in validas)), 1),
         "no_de_gemma_que_dice_no": round(100 * sum((not m) and (not g) for m, g in validas) / max(1, sum(not g for _, g in validas)), 1),
         "acierto_casos": round(100 * sum(m == e for m, e in con_e) / max(1, len(con_e)), 1),
         "tokens_entrada": tok_e, "tokens_salida": tok_s,
         "segundos_por_pedido": round(sum(tiempos) / max(1, len(tiempos)), 1)}
    salida["modelos"][modelo] = r
    print(modelo, json.dumps(r, ensure_ascii=False), flush=True)
json.dump(salida, open("evaluacion/temas/resultados/acuerdo_juez.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(salida, ensure_ascii=False, indent=1))
