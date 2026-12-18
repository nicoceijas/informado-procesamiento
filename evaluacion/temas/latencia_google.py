"""Diagnóstico (17/12): cuánto tarda Gemma 4 en la API de Gemini frente a Cloudflare, con un lote típico
del juez (10 pares en formato corto). Imprime tiempos, códigos y uso de tokens. No guarda nada."""
import json, os, sys, time, urllib.request, urllib.error
sys.path.insert(0, os.getcwd())
from agrupador import editor

c = json.load(open("evaluacion/temas/resultados/editor_cache.json"))
pares = [v for k, v in c.items() if k.startswith("corto:cloudflare") and v.get("a")][:30]
lotes = [pares[i:i + 10] for i in range(0, 30, 10)]


def texto(lote):
    return "\n\n".join(f"{n + 1}.\nA:\n{p['a']}\nB:\n{p['b']}" for n, p in enumerate(lote))


def pedir(url, clave, cuerpo):
    t0 = time.time()
    try:
        req = urllib.request.Request(url, data=json.dumps(cuerpo).encode(),
                                     headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            resp = json.loads(r.read())
        return round(time.time() - t0, 1), 200, (resp["choices"][0]["message"].get("content") or "")[:60], resp.get("usage")
    except urllib.error.HTTPError as e:
        return round(time.time() - t0, 1), e.code, e.read().decode(errors="replace")[:300], None
    except Exception as e:
        return round(time.time() - t0, 1), "error", str(e)[:200], None


clave_g = os.environ.get("GEMINI_API_KEY")
try:
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                 headers={"x-goog-api-key": clave_g})
    with urllib.request.urlopen(req, timeout=60) as r:
        modelos = [m["name"] for m in json.loads(r.read()).get("models", []) if "gemma" in m["name"]]
    print("modelos gemma en Google:", modelos)
except Exception as e:
    print("no se pudo listar modelos:", e)

for modelo in [os.environ.get("MODELO_G", "gemma-4-26b-a4b-it"), "gemma-4-31b-it"]:
    for lote in lotes:
        cuerpo = {"model": modelo, "temperature": 0, "max_tokens": 100,
                  "messages": [{"role": "system", "content": editor.SISTEMA_CORTO}, {"role": "user", "content": texto(lote)}]}
        print("google", modelo, pedir(editor.URL_GOOGLE, clave_g, cuerpo), flush=True)
        time.sleep(3)
for lote in lotes:
    cuerpo = {"model": editor.MODELO, "temperature": 0, "max_completion_tokens": 100,
              "chat_template_kwargs": {"enable_thinking": False},
              "messages": [{"role": "system", "content": editor.SISTEMA_CORTO}, {"role": "user", "content": texto(lote)}]}
    print("cloudflare", pedir(editor.URL.format(cuenta=os.environ["CF_CUENTA"]), os.environ["CF_CLAVE"], cuerpo), flush=True)
