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


# ---------- Cambio 2: la vigencia ----------

def _n(diario, fecha, titulo="Sesión en el Congreso", pos=None):
    return {"id": f"{diario}-{fecha.isoformat()}", "diario": diario, "titulo": titulo, "bajada": "",
            "fecha": fecha.isoformat(), "home_mejor_pos": pos}


def _peso(n):
    from agrupador.agrupar import peso_jerarquia
    return peso_jerarquia(n)


def test_el_peso_baja_a_la_mitad_en_24_horas():
    from agrupador.vigencia import vigencia
    ahora = datetime(2026, 12, 22, 20, 0, tzinfo=AR)
    recien, _ = vigencia([_n("clarin", ahora)], ahora, _peso)
    ayer, _ = vigencia([_n("clarin", ahora - timedelta(hours=24))], ahora, _peso)
    assert recien == pytest.approx(0.25)
    assert ayer == pytest.approx(recien / 2)
    tapa, _ = vigencia([_n("clarin", ahora, pos=1)], ahora, _peso)
    assert tapa == pytest.approx(1.25)   # 0,25 + jerarquía de la nota principal


def test_diez_notas_de_un_diario_en_un_dia_pesan_como_una():
    from agrupador.vigencia import vigencia
    ahora = datetime(2026, 12, 22, 20, 0, tzinfo=AR)
    una, _ = vigencia([_n("clarin", ahora - timedelta(hours=1), pos=2)], ahora, _peso)
    diez = [_n("clarin", ahora - timedelta(hours=1, minutes=k), pos=2 if k == 0 else 30) for k in range(10)]
    assert vigencia(diez, ahora, _peso)[0] == pytest.approx(una)
    # Otro diario, u otro día del mismo diario, sí suman.
    assert vigencia(diez + [_n("lanacion", ahora - timedelta(hours=1), pos=2)], ahora, _peso)[0] > una
    assert vigencia(diez + [_n("clarin", ahora - timedelta(days=1, hours=1))], ahora, _peso)[0] > una


def test_fecha_pasada_con_3_diarios_descuenta_y_con_2_no():
    from agrupador.vigencia import estado, vigencia
    ahora = datetime(2026, 12, 22, 20, 0, tzinfo=AR)   # martes 22
    pub = datetime(2026, 12, 21, 10, 0, tzinfo=AR)
    tit = "Así fue la despedida de Tevez el domingo 20 en la Bombonera"
    tres = [_n(d, pub, tit) for d in ("clarin", "lanacion", "infobae")]
    dos = tres[:2]
    assert estado(tres, ahora) == "acontecido"
    assert estado(dos, ahora) == "sin_fecha"
    sin_descuento = sum(0.25 * 0.5 ** (34 / 24) for _ in tres)
    assert vigencia(tres, ahora, _peso)[0] == pytest.approx(sin_descuento * 0.5)
    assert vigencia(dos, ahora, _peso)[0] == pytest.approx(sin_descuento * 2 / 3)


def test_fecha_futura_con_3_diarios_evita_el_descuento():
    from agrupador.vigencia import estado
    ahora = datetime(2026, 12, 22, 20, 0, tzinfo=AR)
    pub = datetime(2026, 12, 22, 10, 0, tzinfo=AR)
    pasada = [_n(d, pub, "Tras la sesión del domingo 20, el oficialismo cuenta los votos") for d in ("clarin", "lanacion", "infobae")]
    futura = [_n(d, pub, "Diputados vota el Presupuesto el miércoles 23") for d in ("perfil", "ambito", "cronista")]
    assert estado(pasada, ahora) == "acontecido"
    assert estado(pasada + futura, ahora) == "por_venir"
    assert estado(pasada + futura[:2], ahora) == "acontecido"
    # Hoy también cuenta como «por venir».
    hoy = [_n(d, pub, "Diputados vota hoy el Presupuesto") for d in ("perfil", "ambito", "cronista")]
    assert estado(pasada + hoy, ahora) == "por_venir"


def test_a_las_0012_hoy_no_se_vacia(tmp_path, monkeypatch):
    ahora = datetime(2026, 12, 22, 0, 12, tzinfo=AR)
    ayer = ahora - timedelta(hours=3)                    # lunes 21 a las 21:12
    pasado = asunto(400, "La despedida de Tevez llenó la Bombonera el domingo 20", ayer - timedelta(hours=12),
                    diarios=DIARIOS[:5], seccion="futbol")
    viene = asunto(500, "El Senado vota mañana el acuerdo comercial con Estados Unidos", ayer, diarios=DIARIOS[:3])
    notas = pasado + viene + relleno(ahora - timedelta(days=1))
    actual, _ = correr(tmp_path, monkeypatch, notas, ahora)
    por_id = {h["id"]: h for h in actual["historias"]}
    hoy = [por_id[i] for i in actual["hoy"]["historias"]]
    assert len(hoy) >= 2
    assert all("vigencia" in h and h["estado_hecho"] in ("por_venir", "acontecido", "sin_fecha") for h in actual["historias"])
    assert [h["vigencia"] for h in hoy] == sorted((h["vigencia"] for h in hoy), reverse=True)
    titulos = [h["ultimo"] for h in hoy]
    assert titulos.index(viene[0]["titulo"]) < titulos.index(pasado[0]["titulo"])
    assert next(h for h in hoy if h["ultimo"] == pasado[0]["titulo"])["estado_hecho"] == "acontecido"
    # Con «vigencia»: 0, Hoy vuelve a contar las notas del día de calendario: a las 00:12, vacío.
    actual0, _ = correr(tmp_path, monkeypatch, notas, ahora, vigencia=0)
    assert actual0["hoy"]["historias"] == []


def test_fuera_de_hoy_sin_notas_en_48_horas(tmp_path, monkeypatch):
    ahora = datetime(2026, 12, 23, 12, 0, tzinfo=AR)
    viejo = asunto(600, "El Senado aprobó la ley de humedales costeros", ahora - timedelta(hours=50))
    nuevo = asunto(700, "Diputados debate el Presupuesto con cambios en Ganancias", ahora - timedelta(hours=40))
    actual, _ = correr(tmp_path, monkeypatch, viejo + nuevo + relleno(ahora - timedelta(days=1)), ahora)
    por_id = {h["id"]: h for h in actual["historias"]}
    en_hoy = {por_id[i]["ultimo"] for i in actual["hoy"]["historias"]}
    assert nuevo[0]["titulo"] in en_hoy and viejo[0]["titulo"] not in en_hoy
