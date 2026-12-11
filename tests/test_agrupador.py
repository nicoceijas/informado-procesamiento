"""Pruebas del agrupador, mudadas de nicoceijas/informado (tests/test_basico.py) el 3/12/2026.

Solo cambian los imports (informado.* → agrupador.*) y la carpeta de configuración, que en las
pruebas es config_pruebas/ (copia de la de Informado; ver conftest.py).
"""
from pathlib import Path

import yaml

from agrupador.texto import normalizar

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = RAIZ / "config_pruebas"


def test_agrupador_puntaje():
    from agrupador.agrupar import peso_jerarquia, puntuar, tokens
    assert "presupuest" in tokens("El Presupuesto presupuestario")
    assert peso_jerarquia({"home_mejor_pos": 2}) == 1.0
    assert peso_jerarquia({"edicion_impresa": True}) == 0.8
    uno = puntuar([{"diario": "a", "dia": "2026-11-24"}, {"diario": "b", "dia": "2026-11-24"}])[0]
    muchos = puntuar([{"diario": d, "dia": f"2026-11-2{i}", "home_mejor_pos": 1} for i, d in enumerate("abcdef")])[0]
    assert 0 < uno < muchos <= 100


def test_deduplicar():
    from agrupador.agrupar import deduplicar
    cfg = {"diarios": {"perfil": {"id_en_url": "-([A-Za-z0-9]{12})/?$"}, "ambito": {}}}
    notas = [
        {"diario": "perfil", "url": "https://www.perfil.com/economia/argentina-entro-en-recesion-aWvO15i42sut",
         "titulo": "Argentina entró en recesión", "fecha": "2026-11-24T19:09:58+00:00", "visto_ultimo": "2026-11-24T19:20:00+00:00"},
        {"diario": "perfil", "url": "https://perfil.com/economia/argentina-entro-en-recesion-aWvO15i42sut",
         "titulo": "Argentina entró en recesión", "fecha": "2026-11-24T19:09:58+00:00", "visto_ultimo": "2026-11-24T21:20:00+00:00"},
        {"diario": "perfil", "url": "https://www.perfil.com/economia/la-actividad-entro-en-recesion-aWvO15i42sut",
         "titulo": "La actividad entró en recesión", "fecha": "2026-11-24T19:09:58+00:00", "visto_ultimo": "2026-11-25T05:15:00+00:00"},
        {"diario": "ambito", "url": "https://www.ambito.com/informacion-general/alerta-n6348454",
         "titulo": "Alerta amarilla", "fecha": "2026-11-24T01:51:00+00:00", "visto_ultimo": "2026-11-24T03:00:00+00:00"},
        {"diario": "ambito", "url": "https://www.ambito.com/informacion-general/alerta-n6348454",
         "titulo": "Buen tiempo en el AMBA", "fecha": "2026-11-25T02:45:00+00:00", "visto_ultimo": "2026-11-25T05:15:00+00:00"},
        {"diario": "ambito", "url": "https://www.ambito.com/economia/otra-nota-n6348999",
         "titulo": "Otra nota", "fecha": "2026-11-25T02:45:00+00:00", "visto_ultimo": "2026-11-25T05:15:00+00:00"},
    ]
    titulos = sorted(n["titulo"] for n in deduplicar(notas, cfg))
    assert titulos == ["Buen tiempo en el AMBA", "La actividad entró en recesión", "Otra nota"]


def test_servicio_y_estado_aviso():
    from datetime import date, datetime, timezone
    from agrupador.agrupar import categoria_servicio, estado_aviso
    cfg = yaml.safe_load((CONFIG / "fuentes.yaml").read_text(encoding="utf-8"))["servicio_sin_tema"]
    assert categoria_servicio("Dólar tarjeta hoy: a cuánto cotiza el dólar turista", cfg) == "dolar"
    assert categoria_servicio("Dólar hoy en Colombia: precio y cotización", cfg) == "cotizaciones_exterior"
    assert categoria_servicio("Semana de calor en el AMBA: qué días la temperatura estará por encima de 30", cfg) == "clima"
    assert categoria_servicio("ANSES: quiénes cobran hoy, miércoles 25 de noviembre", cfg) == "pagos"
    assert categoria_servicio("Decreto 1296: qué jubilados quedan fuera del bono y quiénes cobran", cfg) is None
    assert categoria_servicio("El Indec publica el dato de actividad", cfg) is None
    assert categoria_servicio("Llega la Noche de los Templos: cómo estará el clima durante la jornada nocturna", cfg) is None
    assert categoria_servicio("Se aproxima un veranito con 34° de máxima en Buenos Aires: cómo estará el clima", cfg) == "clima"
    assert categoria_servicio("Cómo estará el clima este domingo en el AMBA", cfg) == "clima"
    ahora = datetime(2026, 11, 25, 15, 0, tzinfo=timezone.utc)   # miércoles 25, 12 h en Buenos Aires
    mie = date(2026, 11, 25)
    nota = lambda t, f="2026-11-25T10:00:00-03:00": [{"titulo": t, "bajada": "", "fecha": f,
                                                      "_t": datetime.fromisoformat(f).timestamp()}]
    assert estado_aviso(nota("Se diluyó el paro de colectivos: la UTA cerró un acuerdo salarial"), ahora, mie)[0] == "Sin paro"
    assert estado_aviso(nota("Sin acuerdo, la UTA confirmó el paro de colectivos para mañana"), ahora, mie)[0] == "Mañana"
    assert estado_aviso(nota("Paro de trenes hoy: cómo funcionan las líneas"), ahora, mie)[0] == "Hoy"
    assert estado_aviso(nota("ATE amenaza con paros en los aeropuertos"), ahora, mie)[0] == "Sin fecha"
    # «mañana» se cuenta desde el día de la nota: publicada el lunes, ya pasó.
    assert estado_aviso(nota("Paro de colectivos mañana", "2026-11-23T10:00:00-03:00"), ahora, mie)[0] is None
    # Sin fecha y vieja: no sirve.
    assert estado_aviso(nota("Marcha al Congreso por los fondos", "2026-11-22T10:00:00-03:00"), ahora, mie)[0] is None
    # Publicada el lunes, anuncia un corte para el sábado.
    assert estado_aviso(nota("Cerrarán la autopista Lugones el fin de semana", "2026-11-23T10:00:00-03:00"), ahora, mie)[0] == "Sáb 28/11"


def test_fechas():
    from datetime import date
    from agrupador.fechas import estado_por_fecha, fechas_en
    vie = date(2026, 11, 27)
    f = lambda t, pub=vie: fechas_en(normalizar(t), pub)
    assert f("Paro de subte esta mañana en la línea B") == [(vie, vie)]
    assert f("Alerta naranja por tormentas para este viernes 27") == [(vie, vie)]
    assert f("El lunes 30 habrá paro de trenes")[0][0] == date(2026, 11, 30)
    assert f("Cortes en la Panamericana el 2 de diciembre") == [(date(2026, 12, 2),) * 2]
    assert f("Habrá cierres durante el fin de semana") == [(date(2026, 11, 28), date(2026, 11, 29))]
    assert f("Los gremios preparan medidas de fuerza para 2027") == [(date(2027, 1, 1), date(2027, 12, 31))]
    assert f("El jueves pasado hubo demoras en los vuelos") == [(date(2026, 11, 26),) * 2]
    assert estado_por_fecha(f("Habrá cierres durante el fin de semana"), vie) == ("Mañana", date(2026, 11, 28))
    assert estado_por_fecha(f("Habrá cierres durante el fin de semana"), date(2026, 11, 28))[0] == "Hoy"
    assert estado_por_fecha(f("Los gremios preparan medidas de fuerza para 2027"), vie) == (None, None)
    assert estado_por_fecha(f("El lunes 30 habrá paro de trenes"), vie)[0] == "Lun 30/11"


def test_historias():
    from datetime import date
    from agrupador.agrupar import tokens
    from agrupador.historias import armar_historias, frecuencias_semana, propuesta, rotulo
    def tema(i, sec, titulos, dia, puntaje=50):
        return {"id": f"t{i}", "seccion": sec, "seccion_nombre": sec.capitalize(), "titulo": titulos[0], "puntaje": puntaje,
                "convergencia": puntaje, "jerarquia": puntaje, "n_tapas_home": 1, "terminos": [],
                "notas": [{"id": f"n{i}{k}", "diario": f"d{k}", "titulo": t, "bajada": "", "url": f"https://x/{i}{k}",
                           "fecha": f"2026-11-{dia}T15:00:00+00:00", "home_mejor_pos": None} for k, t in enumerate(titulos)]}
    santucho = ["Suspendieron el homenaje a Mario Santucho en la UBA", "Polémica por el homenaje a Mario Santucho en la UBA"]
    temas = [tema(1, "politica", santucho, 23, 80),
             tema(2, "politica", ["Villarruel contra la UBA por el homenaje a Mario Santucho", "El homenaje a Mario Santucho divide a la UBA"], 24, 60),
             tema(3, "futbol", ["Boca venció a Racing en la Bombonera", "Boca ganó y sueña"], 24, 70),
             tema(4, "futbol", ["Boca y Racing: la previa del partido en la Bombonera", "Boca recibe a Racing"], 23, 40),
             tema(5, "economia", ["El dólar cerró en alza", "Subió el dólar"], 25, 30)]
    palabras = ["Mendoza vendimia", "Salta turismo", "Chubut pesca", "Misiones yerba", "Jujuy litio", "Neuquén petróleo",
                "Córdoba industria", "Tucumán azúcar", "Corrientes arroz", "Formosa algodón", "Catamarca minería", "Rioja olivos"]
    temas += [tema(10 + k, "economia", [f"{w} crece", f"{w} en alza"], 22, 20) for k, w in enumerate(palabras)]
    otros = [f"Nota de relleno número {k} sobre otra cosa distinta" for k in range(40)]
    hs = armar_historias(temas, date(2026, 11, 25), tokens, [n["titulo"] for t in temas for n in t["notas"]] + otros)
    por_tema = {t: h for h in hs for t in h["temas"]}
    assert por_tema["t1"] is por_tema["t2"]                 # Santucho: una sola historia
    assert por_tema["t3"] is not por_tema["t4"]             # fútbol no se une solo
    s = por_tema["t1"]
    assert s["id"] == "t1" and s["puesto"] == 1 and s["n_notas"] == 4 and s["feed"][0]["dia"] == "2026-11-24"
    assert "Santucho" in s["titulo"]
    assert [h["puesto"] for h in hs] == list(range(1, len(hs) + 1))
    prop, afuera = propuesta(hs)
    assert set(prop) | set(afuera) == {h["id"] for h in hs}
    df, n = frecuencias_semana(otros)
    assert rotulo(["La economía entró en recesión técnica", "Recesión técnica: qué dijo el Gobierno"], df, n).startswith("Recesión técnica")


def test_union_mismo_partido():
    # Propuesta M (29/11): en fútbol se unen los temas del mismo día que tratan el mismo partido.
    from datetime import date
    from agrupador.agrupar import tokens
    from agrupador.historias import armar_historias, equipos_en, partido
    assert equipos_en("Rosario Central vs. Barracas Central, hoy por el Torneo Clausura") == {"rosario central", "barracas central"}
    assert equipos_en("Central eliminó por penales a Barracas") == {"rosario central", "barracas central"}
    assert equipos_en("Independiente Rivadavia recibe a Boca") == {"independiente rivadavia", "boca"}
    def tema(i, titulos, dia, sec="futbol"):
        return {"id": f"t{i}", "seccion": sec, "seccion_nombre": sec, "titulo": titulos[0], "puntaje": 50,
                "convergencia": 50, "jerarquia": 50, "n_tapas_home": 0, "terminos": [],
                "notas": [{"id": f"n{i}{k}", "diario": f"d{k}", "titulo": t, "bajada": "", "url": f"https://x/{i}{k}",
                           "fecha": f"2026-11-{dia}T18:00:00+00:00", "home_mejor_pos": None} for k, t in enumerate(titulos)]}
    temas = [tema(1, ["Rosario Central eliminó a Barracas por penales", "Central eliminó a Barracas y es semifinalista",
                      "Así quedó el cuadro del Clausura"], 29),
             tema(2, ["Torneo Clausura: Central eliminó por penales a Barracas", "Rosario Central vs. Barracas Central: alargue"], 29),
             tema(3, ["River y Barracas, la previa", "River recibe a Barracas"], 29),     # otro partido
             tema(4, ["Rosario Central y Barracas Central: la previa", "Central recibe a Barracas"], 26),  # otro día
             tema(5, ["Barros Schelotto puso en duda su continuidad en Vélez", "Racing sueña con Barros Schelotto"], 29)]
    assert partido(temas[0]) == ("barracas central", "rosario central") and partido(temas[4]) is None
    hs = armar_historias(temas, date(2026, 11, 29), tokens, [n["titulo"] for t in temas for n in t["notas"]])
    por_tema = {t: h for h in hs for t in h["temas"]}
    assert por_tema["t1"] is por_tema["t2"]
    assert por_tema["t3"] is not por_tema["t1"] and por_tema["t4"] is not por_tema["t1"] and por_tema["t5"] is not por_tema["t1"]


def test_conjuncion():
    from agrupador.historias import conjuncion
    assert conjuncion("informe") == "e" and conjuncion("INDEC") == "e" and conjuncion("Iglesia") == "e"
    assert conjuncion("hijos") == "e" and conjuncion("hielo") == "y" and conjuncion("Senado") == "y"


def test_poda_encadenadas():
    import numpy as np
    from agrupador.agrupar import podar
    # 0 = Tether/Lemon (Cronista), 1 = Lemon (Clarín), 2 = IA (Perfil): 2 solo se parece a 0.
    sim = np.array([[1, .34, .30], [.34, 1, 0], [.30, 0, 1]])
    assert podar([0, 1, 2], sim) == ([0, 1], [2])
    # Si el lazo es fuerte, no se poda.
    sim2 = np.array([[1, .5, .45], [.5, 1, 0], [.45, 0, 1]])
    assert podar([0, 1, 2], sim2) == ([0, 1, 2], [])


def test_decisiones_27_11_rotulos_y_propuesta():
    """Parte de test_decisiones_27_11 de Informado que es del agrupador: rótulos y orden por impacto."""
    from agrupador.historias import propuesta, rotulo, frecuencias_semana
    df, n = frecuencias_semana([f"Nota de relleno {k}" for k in range(30)])
    r = rotulo(["Milei viaja a Paraguay para reunirse con Santiago Peña",
                "Javier Milei viaja a Paraguay y se reúne con Santiago Peña"], df, n)
    assert "Javier" not in r and "Peña" in r
    hs = [{"id": f"h{k}", "seccion": "politica" if k < 4 else "ciudad"} for k in range(6)]
    assert propuesta(hs, {"propuestas": 3, "afuera": 9, "por_seccion": 2})[0] == ["h0", "h1", "h2"]
    assert propuesta(hs, {"propuestas": 3, "afuera": 9, "por_seccion": 2}, cuota=True)[0] == ["h0", "h1", "h4"]


def test_corte_judicial_no_es_aviso():
    # 2/12: «Corte» como tribunal entró en «Antes de salir» como aviso de vuelos.
    from agrupador.agrupar import afecta_transporte
    nota = lambda t, tema="economia": {"titulo": t, "bajada": "", "tema": tema}
    assert not afecta_transporte(nota("YPF y Aerolíneas Argentinas: La Argentina enfrenta dos definiciones clave "
                                      "por sus expropiaciones en la Corte de los Estados Unidos"))
    assert not afecta_transporte(nota("Aerolíneas Argentinas: la Corte Suprema revisa el caso"))
    assert afecta_transporte(nota("Corte total en la Panamericana por obras este sábado", "ciudad"))
    assert afecta_transporte(nota("Habrá corte de calles y desvíos de colectivos en Palermo", "ciudad"))


def test_clima_solo_de_la_argentina():
    # 2/12: «Alerta extrema en Australia…» salía en la caja «Clima».
    from agrupador.agrupar import categoria_servicio
    cats = yaml.safe_load((CONFIG / "fuentes.yaml").read_text(encoding="utf-8"))["servicio_sin_tema"]
    assert categoria_servicio("Alerta extrema en Australia: el verano arrancó con una ola de calor que supera los 40 grados",
                              cats, "internacionales") is None
    assert categoria_servicio("Ola de calor en España: alerta roja en Madrid", cats, "sociedad") is None
    assert categoria_servicio("Alerta amarilla por vientos fuertes en el AMBA y tormentas en 11 provincias",
                              cats, "sociedad") == "clima"
    assert categoria_servicio("Ola de calor en Brasil y Argentina: alerta en Misiones", cats, "internacionales") == "clima"


def test_secciones_del_clasificador(tmp_path):
    """11/12 (paso 2 de la mudanza): con secciones.json, la sección de cada nota la pone el clasificador
    de procesamiento, las descartadas no entran y las que no figuran conservan la suya."""
    import json
    from agrupador.agrupar import cargar_notas
    dia = {f"n{i}": {"titulo": f"Nota {i}", "tema": "politica"} for i in range(4)}
    (tmp_path / "2026-12-11.json").write_text(json.dumps(dia), encoding="utf-8")
    secciones = {"notas": {"2026-12-11": {"n0": {"seccion": "politica", "tema": "economia", "motivo": "prueba"},
                                          "n1": {"seccion": "politica", "tema": "politica", "motivo": "prueba"}}},
                 "descartadas": {"2026-12-11": {"n2": "prueba"}}}
    sin = cargar_notas(tmp_path)
    assert [n["tema"] for n in sin] == ["politica"] * 4
    con = {n["titulo"]: n["tema"] for n in cargar_notas(tmp_path, secciones)}
    assert con == {"Nota 0": "economia", "Nota 1": "politica", "Nota 3": "politica"}
