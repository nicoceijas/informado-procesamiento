# Vuelta 005 de Informado: qué se habla ahora (orden de Hoy)

Medición sin IA (cero neuronas, cero pedidos a Groq). El resultado está en `ITERACIONES.md`, decimotercera serie; los datos, en `resultados/2026-12-22-vuelta005/`.

Cómo se repite (las rutas a los clones de `informado`, `informado-recolector`, `informado-procesamiento` e `informado-titulos` están en `/home/user/…` dentro de los scripts; cambiarlas si hace falta):

1. `git log --format=%H -- datos/ultima_recoleccion.json` en un clon **completo** de `informado-recolector`, con el `fin` de cada recolección, en `$VUELTA005_DIR/indice.txt` (`commit fin`, ordenado por `fin`).
2. `python3 cadenas.py`: una cadena por día (desde las 18 h del día anterior), cada recolección con `procesar.py` sin IA (`PARAMS_EXTRA` como en la duodécima serie) y con el `actual.json` anterior, como en producción. `sc/sitecustomize.py` le pone memoria al *stemmer*: mismo `actual.json`, unas 4 veces más rápido.
3. `python3 tapas.py COMMIT…`: por recolección, la mejor posición de portada hasta esa hora y las notas entre las 10 primeras en esa recolección (`home_top10_corridas` subió frente a la anterior).
4. `python3 medir.py V0 V1 … > resultados.json`, `python3 titulos.py cNN V0 V1 …`, `python3 casos.py …` y `python3 informe.py resultados.json`.
5. `python3 diag_otros.py COMMIT [patrón]`: grupos con 3 diarios o más que no llegan a tema porque sus notas quedan en «otros».
