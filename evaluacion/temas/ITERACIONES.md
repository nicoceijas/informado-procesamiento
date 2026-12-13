# Iteraciones del agrupador (composición y vigencia)

Objetivo (Nico, 11/12): 95 % de notas bien ubicadas, ningún asunto partido, 95 % de vigencia bien y ningún vigente oculto. Cada iteración se mide con `evaluar.py` sobre los mismos casos.

| # | Cambio | Notas bien | Composición bien | Partidos | Vigencia bien | Vigentes ocultos |
|---|---|---|---|---|---|---|
| 0 | El agrupador de hoy: unión en cadena, tope de 35 notas, «Hoy» = día de calendario | 47,7 % | 1 de 11 | 5 | 80 % | 2 |
| 1 | Sin tope de 35 y ventana de unión de 7 días (solo parámetros) | 65,4 % | 2 de 11 | 4 | 90 % | 1 |
| 2 | Unión por promedio en lugar de cadena (umbral 0,10) | 73,2 % | 5 de 11 | 3 | 90 % | 1 |
| 3 | La similitud mezcla el texto completo (30 %) con el texto sin nombres propios (70 %), umbral 0,08 | 74,5 % | 8 de 11 | 2 | 90 % | 1 |
| 4 | Segunda pasada: une los pedazos cuyos centros se parecen (con nombres, 0,40) | 77,9 % | 8 de 11 | 2 | 80 % | 2 |
| 5 | «Hoy» = las últimas 24 horas (decisión de Nico) | 77,9 % | 8 de 11 | 2 | 90 % | 1 |
| 6 | Notas internacionales contra nacionales valen la mitad, y la segunda pasada exige compartir nombres (0,3) **y** asunto (0,15) | **79,2 %** | 8 de 11 | 3 | **100 %** | **0** |

## Qué resolvió cada paso

- **1.** Sacar el tope mejora mucho a Santucho (de 7 pedazos a 3), pero la cadena empieza a juntar de más: Redrado termina dentro de un tema general sobre Milei. Conclusión: con parámetros solos no alcanza.
- **2.** Con la unión por promedio, una nota sola deja de alcanzar para juntar dos asuntos. Se arreglan la recesión técnica, que ahora une las notas que anticipaban el dato con las del resultado, el deck de Caballito y el TramBus. Los asuntos del Papa siguen todos juntos.
- **3.** El nombre del Papa pesaba más que el asunto. Con el texto sin nombres propios, Cisjordania, lefebvrianos, García Cuerva, la amenaza y la COP31 quedan cada uno en su tema. A cambio, los asuntos grandes que evolucionan se parten en pedazos.
- **4.** La segunda pasada empieza a unir esos pedazos, pero con nombres sola no distingue bien.
- **5.** Cisjordania deja de quedar oculta: tenía notas de la noche anterior, y el día de calendario la sacaba a la medianoche.
- **6.** Francia sale del tema de la recesión argentina. Con la segunda pasada doble (nombres y asunto), la Carta Orgánica con Redrado vuelve a estar vigente y la vigencia llega al 100 %.

## Segunda serie (12/12): con casos de control

Sumé 27 casos al azar: 26 temas que el agrupador de hoy arma bien (los controles) y uno que mezcla dos asuntos (jubilaciones docentes con el aguinaldo de los jubilados). Ahora son 38 casos. Con más casos, los números de la primera serie cambian.

| # | Cambio | Notas bien | Composición bien | Partidos | Vigencia bien | Vigentes ocultos |
|---|---|---|---|---|---|---|
| 0 | El agrupador de `main` | 70,6 % | 27 de 38 | 5 | 80 % | 2 |
| 6 | Lo mejor de la primera serie | 87,5 % | 32 de 38 | 5 | 100 % | 0 |
| 7 | Sin castigo entre notas internacionales y nacionales | 87,5 % | 33 de 38 | 3 | 100 % | 0 |
| 8 | Pegar los grupos de un solo diario al tema más parecido | 87,5 % | 33 de 38 | 3 | 100 % | 0 |
| 9 | Las notas de «otros» pueden sumarse a un tema (no forman tema solas). El evaluador cuenta las copias de una nota como ubicadas | **92,5 %** | 33 de 38 | 4 | 100 % | 0 |

- **6 → 7.** El castigo a la unión entre internacionales y nacionales partía temas que andaban bien: Michael Caine, el ICE y García Cuerva, porque cada diario los publica en una sección distinta. Sin el castigo se arreglan, pero Francia vuelve al tema de la recesión argentina y la brecha cambiaria se parte.
- **8.** No cambió nada. Al revisar por qué, apareció la causa real: 7 de las 9 notas de Santucho «sin tema» eran notas que el clasificador manda a «otros» (columnas, notas de contexto, «Para Villarruel, el homenaje es un ataque a la democracia»), y esas notas nunca entraban en un tema.
- **9.** Con «otros» adentro, Santucho baja de 9 a 3 notas sin tema y se arregla el caso de las jubilaciones. Lo que se pierde: Central-Gimnasia se parte en dos.

### Qué queda y por qué

Las 5 fallas que quedan son de sentido, no de palabras:
- **Francia** dentro de la recesión argentina: los títulos comparten casi todas las palabras.
- **Redrado y la Carta Orgánica:** hablan del mismo asunto con palabras distintas.
- **Santucho:** sigue partido en 5.
- **La brecha cambiaria y Central-Gimnasia:** se parten.

**Iteración 10: agrupar por significado** (`agrupador/significado.py`). Un modelo multilingüe chico, que corre en la máquina de GitHub, traduce cada nota a un vector, y su similitud se mezcla con la de palabras. Como desde las sesiones de Claude no se puede bajar el modelo, el workflow «Experimento de temas» corre las variantes de `experimento.json` en GitHub y guarda el resultado en `resultados/experimento.txt`.

### Resultado de la iteración 10 (GitHub Actions, 12/12)

| Variante | Notas bien | Composición bien | Partidos | Vigencia bien |
|---|---|---|---|---|
| Palabras (iteración 9) | 92,1 % | 33 de 38 | 4 | 100 % |
| Palabras + significado (MiniLM) al 50 % | 91,7 % | 31 de 38 | 3 | 70 % |
| Palabras + significado al 70 % | 92,1 % | 30 de 38 | 5 | 70 % |
| Palabras + significado al 50 %, umbral 0,12 | 92,5 % | 32 de 38 | 3 | 80 % |
| e5 (otro modelo) | falló por un error del armado, no del modelo | | | |

**El significado de un modelo chico no ayuda: une por tema general, no por asunto.** Mejora Santucho (de 7 pedazos a 2 o 3), pero vuelve a juntar los asuntos del Papa, mete a Francia en un tema general sobre el dólar y empeora la vigencia. Estos modelos saben que dos notas hablan «de economía» o «del Papa», pero no si cuentan el mismo hecho.

**Conclusión:** con palabras se llega a 92 %, y el significado de un modelo chico no lo supera. Lo que falta es juzgar como un editor si dos notas cuentan el mismo asunto. Eso lo hace bien un modelo de lenguaje, como el que ya usa el titulador. Es un cambio de tecnología y se le propone a Nico.

## Qué faltaba después de la primera serie

- **Santucho** (5 pedazos y 9 notas sin tema): las notas de contexto, como «Quién fue Santucho» o la columna de Larrabure, forman pares de un solo diario o de dos, y no se unen al tema principal. Hay además dos notas mal ubicadas: «La UBA canceló el homenaje» quedó en el tema de las sesiones extraordinarias.
- **Redrado** (5 pedazos): las notas del 10 y el 11/12 sobre la Carta Orgánica quedan sueltas o pegadas a temas que no tienen nada que ver.
- **García Cuerva** (2 pedazos): el castigo a la mezcla internacional y nacional lo parte, porque unos diarios lo publicaron en Internacionales y otros en Política.
- **Riesgo de sobreajuste:** son 11 casos, elegidos porque fallaban. Faltan casos de control (temas que hoy están bien) para comprobar que los cambios no rompen lo que andaba.

## Control general con los datos del 12/12 (procesar.py completo)

| | Temas en la semana | Temas en «Hoy» | Temas de 2 notas | Temas de 6 notas o más |
|---|---|---|---|---|
| Agrupador de `main` | 430 | 19 | 200 | 76 |
| Iteración 9 | 820 | 90 | 229 | 221 |
| Iteración 9 sin «otros» | 881 | 77 | 386 | 157 |
| Iteración 9 con «Hoy» de calendario | 820 | 54 | 229 | 221 |

Con la unión por promedio, el agrupador arma casi el doble de temas y deja muchas más notas dentro de algún tema. Eso es lo buscado: antes, la cadena y la poda dejaban afuera muchas notas. Pero hay un efecto que los casos no medían: **«Hoy» pasa de 19 a 90 temas.** Como el titulador titula todo lo visible, incluido «Hoy», eso multiplicaría los títulos por día. **La iteración 9 no está lista para producción** hasta que haya un tope de lo que se titula y la evaluación mida también estos números generales.

## Tercera serie (13/12): el editor, un modelo de lenguaje para los casos dudosos

Las notas de la evaluación quedaron congeladas en `notas/` (del 20/11 al 12/12), porque el recolector borra las viejas y los casos se iban quedando sin notas. Con esas notas, la iteración 9 da lo mismo que antes. Las corridas con el modelo se hacen en GitHub Actions con la clave de Cloudflare que Nico cargó el 13/12, con un tope de preguntas por corrida.

| # | Cambio | Notas bien | Composición bien | Partidos | Vigencia bien | Preguntas al modelo |
|---|---|---|---|---|---|---|
| 9 | Palabras (lo mejor hasta ahí) | 92,5 % | 33 de 38 | 4 | 100 % | — |
| 11 | Editor v1: «¿mismo asunto?», con respuesta de 8 tokens | 87,3 % | 31 de 38 | 4 | 100 % | 200 |
| 11b | Editor v2: razonamiento apagado, JSON con motivo, ejemplos; separa solo una nota internacional en un grupo nacional | 91,7 % | 33 de 38 | 5 | 100 % | 200 |
| 12 | Además, el editor ordena por asunto los grupos mezclados (componer) | 90,6 % | 30 de 38 | 8 | 100 % | 100 |
| 13 | Editor v3: «¿la misma historia?», con los ejemplos de Nico; sin componer | **92,8 %** | **35 de 38** | **3** | **100 %** | 250 (llegó al tope) |

- **11.** La respuesta llegaba vacía, porque Gemma 4 gastaba los 8 tokens pensando, y las que llegaban decían todas «NO». Es el mismo problema que tuvo el titulador el 10/12.
- **11b.** El editor ya juzga bien: separa a Francia de la recesión argentina y no mezcla el dólar con la recesión. Pero la mitad de los grupos que le llegan ya vienen mezclados, y es más estricto que las fichas.
- **12.** Peor: el editor parte por hecho, no por historia. Separa la previa de Menem de su reelección y el horario de la final de su árbitro, y `PRODUCTO.md` dice lo contrario.
- **13.** Con la pregunta «¿la misma historia?» y los ejemplos de Nico, se resuelven Francia, la brecha cambiaria, el ICE, el deck, la AUH y la final. Quedan Santucho (4 pedazos), Central-Gimnasia (2) y Redrado (5). El tope de 250 preguntas se agotó antes de llegar a los últimos casos, entre ellos Redrado.

**Costo del editor.** Gemma 4 cuesta 0,10 dólares por millón de tokens de entrada y 0,30 por millón de salida. El cupo gratis es de 10.000 neuronas por día, a 0,011 dólares cada 1.000. Cada pregunta usa unos 680 tokens de entrada y 50 de salida, unas 7,5 neuronas (medido en 550 preguntas). Una vuelta completa sin nada guardado haría unas 690 preguntas, alrededor de 5.200 neuronas, más o menos la mitad del cupo de un día. Después, con las respuestas guardadas, solo se pregunta por los grupos nuevos. Hay que medir cuántas son por vuelta antes de pensar en producción.
