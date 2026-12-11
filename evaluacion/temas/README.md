# Evaluación de los temas

Mide qué notas quedan juntas en un tema (composición) y si cada tema está vigente cuando corresponde (vigencia). La definición está en `ARQUITECTURA.md`, sección 6: un tema es un asunto, no un protagonista. Lo aprobó Nico el 11/12/2026.

- `casos.json` tiene las fichas. Cada caso es un asunto real, con una hora y tres datos: las notas que tienen que ir juntas, las que no tienen que estar y si el tema tiene que estar vigente a esa hora. Las fichas las arma Claude, Nico revisa una muestra y `revisado_por_nico` marca las que ya revisó.
- `evaluar.py` corre el clasificador y el agrupador con las notas publicadas hasta la hora de cada caso, igual que en producción, y compara el resultado con las fichas.
- `resultados/` guarda cada medición.

**Objetivo (Nico, 11/12):**
- 95 % de notas bien ubicadas;
- ningún asunto de los 12 partido en dos;
- 95 % de temas bien clasificados en vigencia;
- ningún tema vigente oculto.

Mientras el agrupador no marque la vigencia, «vigente» se mide como «está entre los temas de Hoy».

```
python evaluacion/temas/evaluar.py --notas RUTA_DEL_RECOLECTOR/datos/notas --config RUTA_DE_INFORMADO/config --salida evaluacion/temas/resultados/AAAA-MM-DD.json
```

Cualquier cambio en cómo se unen las notas o en la vigencia se mide contra la última medición de `main` antes de entrar.
