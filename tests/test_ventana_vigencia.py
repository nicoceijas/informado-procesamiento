"""Vuelta 004 (22/12/2026, D-080 de Informado): los temas se arman con 3 días y Hoy se ordena por vigencia."""
import json
from datetime import datetime, timedelta, timezone

import pytest

AR = timezone(timedelta(hours=-3))
DIARIOS = ["clarin", "lanacion", "infobae", "ambito", "perfil", "cronista"]
SIN_IA = {"editor": 0, "historias_juez": 0, "fichas_partidos": 0, "partir_pais": 0, "cohesion_significado": 0,
          "reagrupar_sacadas": 0, "historias_significado": 0}
# Palabras de relleno, distintas en cada nota, para que el TF-IDF tenga con qué medir lo habitual.
RELLENO = ("albahaca bergamota cardamomo damasco estragon frambuesa grosella hinojo jengibre kumquat lavanda "
           "mandarina nispero oregano pomelo quinoto romero salvia tomillo uva verbena wasabi yuyo zarzamora "
           "acelga brocoli calabaza durazno endibia frutilla guinda higo jazmin kiwi lima mango nabo olivo palta "
           "rucula sandia tamarindo uvilla vainilla").split()


def nota(i, diario, titulo, fecha, seccion="politica", bajada="", pos=None):
    return {"id": f"n{i:04d}", "diario": diario, "url": f"https://{diario}.com.ar/nota-{i}", "titulo": titulo,
            "bajada": bajada, "fecha": fecha.isoformat(), "seccion": seccion, "tema": seccion,
            "palabras_clave": [], "edicion_impresa": False, "home_mejor_pos": pos,
            "visto_ultimo": fecha.isoformat()}


def relleno(desde, n=60):
    """Notas sueltas que no forman tema (cada una con palabras propias)."""
    out = []
    for k in range(n):
        a, b = RELLENO[k % len(RELLENO)], RELLENO[(k * 7 + 3) % len(RELLENO)]
        out.append(nota(9000 + k, DIARIOS[k % len(DIARIOS)], f"Informe {a} {b} numero {k}", desde - timedelta(hours=k),
                        seccion="sociedad"))
    return out


def correr(tmp_path, monkeypatch, notas, ahora, **params):
    from agrupador import agrupar
    por_dia = {}
    for n in notas:
        dia = datetime.fromisoformat(n["fecha"]).astimezone(AR).date().isoformat()
        por_dia.setdefault(dia, {})[n["id"]] = n
    carpeta = tmp_path / "notas"
    carpeta.mkdir(exist_ok=True)
    for dia, ns in por_dia.items():
        (carpeta / f"{dia}.json").write_text(json.dumps(ns, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(agrupar, "NOTAS", carpeta)
    monkeypatch.setattr(agrupar, "SALIDA", tmp_path / "salida")
    monkeypatch.setattr(agrupar, "ANTERIOR", None)
    monkeypatch.setattr(agrupar, "SECCIONES", None)
    for k, v in {**SIN_IA, **params}.items():
        monkeypatch.setitem(agrupar.PARAMS, k, v)
    agrupar.main(ahora)
    actual = json.loads((tmp_path / "salida" / "actual.json").read_text(encoding="utf-8"))
    busqueda = json.loads((tmp_path / "salida" / "notas_semana.json").read_text(encoding="utf-8"))
    return actual, busqueda


AHORA = datetime(2026, 12, 23, 12, 0, tzinfo=AR)   # miércoles 23/12, 12 h en Buenos Aires


def asunto(base, titulo, cuando, diarios=DIARIOS[:3], **kw):
    return [nota(base + k, d, titulo, cuando - timedelta(minutes=10 * k), **kw) for k, d in enumerate(diarios)]


def test_una_nota_de_4_dias_no_forma_tema_pero_se_busca(tmp_path, monkeypatch):
    viejo = asunto(100, "El Senado aprobó la ley de humedales costeros", AHORA - timedelta(days=4))
    nuevo = asunto(200, "Diputados debate el Presupuesto con cambios en Ganancias", AHORA - timedelta(hours=5))
    actual, busqueda = correr(tmp_path, monkeypatch, viejo + nuevo + relleno(AHORA - timedelta(days=1)), AHORA)
    en_temas = {n["id"] for t in actual["temas"] for n in t["notas"]}
    assert not any(n["id"] in en_temas for n in viejo)
    assert all(n["id"] in en_temas for n in nuevo)
    buscables = {n["i"] for n in busqueda}
    assert all(n["id"] in buscables for n in viejo + nuevo)
    # «desde» es el primer día de la ventana; «dias» sigue con 7 lugares y los más viejos en cero.
    assert actual["semana"]["desde"] == "2026-12-20"
    h = next(h for h in actual["historias"] if set(h["temas"]) & {t["id"] for t in actual["temas"]})
    assert len(h["dias"]) == 7 and h["dias"][:3] == [0, 0, 0]
    # Con 7 días, la nota de hace 4 días vuelve a formar tema.
    actual7, _ = correr(tmp_path, monkeypatch, viejo + nuevo + relleno(AHORA - timedelta(days=1)), AHORA,
                        ventana_temas_dias=7)
    en_temas7 = {n["id"] for t in actual7["temas"] for n in t["notas"]}
    assert all(n["id"] in en_temas7 for n in viejo)
    assert actual7["semana"]["desde"] == "2026-12-17"


def test_un_aviso_de_hace_5_dias_para_manana_sigue(tmp_path, monkeypatch):
    # Publicado el viernes 18/12; anuncia el paro para el jueves 24, que es mañana.
    aviso = [nota(300, "clarin", "La UTA anunció un paro de colectivos para el jueves 24 de diciembre",
                  AHORA - timedelta(days=5), seccion="ciudad")]
    actual, _ = correr(tmp_path, monkeypatch, aviso + relleno(AHORA - timedelta(days=1)), AHORA)
    paros = actual["tu_dia"]["paros"]
    assert any(p["estado"] == "Mañana" and p["notas"][0]["id"] == "n0300" for p in paros)
