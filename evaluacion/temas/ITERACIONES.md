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

**Costo del editor.** Gemma 4 cuesta 0,10 dólares por millón de tokens de entrada y 0,30 por millón de salida. El cupo gratis es de 10.000 neuronas por día, a 0,011 dólares cada 1.000. Cada pregunta usa unos 680 tokens de entrada y 50 de salida. ~~Unas 7,5 neuronas~~: **es un error, el costo real es de unas 18 o 19 neuronas por pregunta** (ver la cuarta serie). Una vuelta completa sin nada guardado haría unas 690 preguntas, alrededor de 5.200 neuronas, más o menos la mitad del cupo de un día. Después, con las respuestas guardadas, solo se pregunta por los grupos nuevos. Hay que medir cuántas son por vuelta antes de pensar en producción.

## Cuarta serie (14/12): las preguntas que faltaban, el costo real y el control general

### Los casos

| # | Cambio | Notas bien | Composición bien | Partidos | Vigencia bien | Preguntas al modelo |
|---|---|---|---|---|---|---|
| 13 | Editor v3 (con el tope agotado antes de Redrado) | 92,8 % | 35 de 38 | 3 | 100 % | 250 |
| 14a | Editor v3 con todas las preguntas respondidas | 92,8 % | 34 de 38 | 4 | 100 % | 147 más |
| 14b | Editor v4: grupos mezclados, partidos distintos del mismo torneo, notas representativas del grupo | **93,2 %** | **35 de 38** | **3** | 100 % | 360 (faltaron 65) |
| 14c | v4 + nota por nota en los grupos chicos | 90,6 % | 33 de 38 | 3 | 100 % | casi todas fallaron (cupo agotado) |
| 14d | v4 + nota por nota, solo hacia grupos grandes (con las respuestas guardadas) | 93,2 % | 35 de 38 | 3 | 100 % | faltan unas 75 |

- **14a.** El 35 de 38 de la iteración 13 era en parte suerte: el ICE estaba bien porque el editor no había llegado a preguntar. Con las respuestas, el editor dice «no» en el ICE y en Redrado.
- **Por qué dice «no»** (`diagnostico.py`, que repite un caso con las respuestas guardadas):
  - los grupos le llegan mezclados. La crítica de Página/12 a la Carta Orgánica quedó con «la dura crítica a Milito» por las palabras «dura crítica». «Quién fue Santucho», con «la demografía es el talón de Aquiles de las dictaduras». Las huelgas de hambre del ICE, con el centro clandestino Automotores Orletti. El modelo ve el grupo mezclado y rechaza la unión;
  - el grupo de la Carta Orgánica se describía con sus 4 notas más nuevas, que eran del acto de Milei, y el modelo no le juntaba la declaración de Redrado;
  - Central-Gimnasia: el editor juntó en un grupo de 78 notas los cuartos de final de varios partidos.
- **14b.** La v4 le avisa al modelo que un grupo puede traer una nota suelta, le da el ejemplo de los partidos distintos y describe los grupos de más de 4 notas con sus 2 notas más representativas más las nuevas. Santucho pasa de 4 pedazos a 3. **Redrado no se pudo medir**: su hora (11/12) quedó sin respuestas porque se agotó el cupo.
- **14c** no vale como medición: casi todas sus preguntas volvieron con error. Además mostró un problema: entre grupos chicos, las notas se cruzaban y quedaban grupos de un solo diario (Markle y la amenaza al Papa quedaron sin tema). **14d** lo corrige: una nota se mueve solo hacia un grupo grande.

### El costo real

El 14/12, a las 10:57, el titulador de producción recibió «you have used up your daily free allocation of 10,000 neurons» (error 4006) y no tituló hasta las 21:00. Ese día los experimentos respondieron 507 preguntas (410.000 tokens de entrada y 25.000 de salida) y el titulador hizo 37 títulos. **Cada pregunta cuesta unas 18 o 19 neuronas, no 7,5.** La conversión de precio a neuronas que se usó antes no es la que aplica Cloudflare. **Regla para los experimentos:** antes de cada corrida con el modelo, el tope se calcula con 19 neuronas por pregunta y con lo que queda del día (UTC), dejando lugar para el titulador.

### Control general (`control_general.py`, workflow «Control general de temas»)

Repite el 11/12 con una vuelta cada 30 minutos (49 vueltas), con los ids de la vuelta anterior y la regla del titulador de producción. No llama al modelo. Resultados en `resultados/control_general.json`.

| Variante | Temas | Historias en Hoy | Historias visibles | Títulos por día |
|---|---|---|---|---|
| `main` | 423 | 49 | 67 | 258 (producción tituló 214 ese día) |
| `main`, se titulan 12 de Hoy | 423 | 49 | 33 | 149 |
| `main`, 12 de Hoy, se rehace con 5 notas nuevas | 423 | 49 | 33 | 50 |
| Iteración 9 | 798 | 156 | 171 | **1.167** |
| Iteración 9, 12 de Hoy | 798 | 156 | 33 | 477 |
| Iteración 9, 12 de Hoy, se rehace con 5 notas nuevas | 798 | 156 | 33 | **144** |

- **Los títulos se multiplican por dos razones.** Hoy entran a «Hoy» todas las historias con al menos una nota del día (156 en promedio), y el titulador titula todas. Además, como los temas de la iteración 9 tienen más notas, cambian más seguido, y cada cambio de notas rehace el título.
- **Propuesta de tope (para Nico):** el titulador titula solo las 12 primeras historias de Hoy (lo que la app puede mostrar: 20 minutos = 12 temas), y un título se rehace cuando la historia suma 5 notas desde que se tituló. Con la iteración 9 serían 144 títulos por día, menos que los 258 de hoy. La regla de rehacer es una aproximación del paso 2 de las etapas («rehacer solo cuando cambia el hecho vigente»).

**Preguntas del editor en producción** (iteración 9, sin restringir a los casos, contando preguntas sin llamar al modelo):

| Clave de la respuesta guardada | Primera vuelta | Preguntas nuevas por día | Máximo en una vuelta | Neuronas por día (19 por pregunta) |
|---|---|---|---|---|
| Por descripción del grupo (v3) | 1.107 | 5.964 | 268 | ~113.000 |
| Por «ancla» (nota más vieja de cada grupo, v4) | 1.111 | 4.005 | 204 | ~76.000 |

**El editor, tal como está, no entra en el cupo gratis**: haría entre 7 y 11 veces el cupo de un día, sin contar el titulador. Cada vuelta del agrupador rearma los grupos, y cada grupo nuevo o cambiado vuelve a preguntar. Caminos posibles, todos para decidir con Nico porque tienen costo o cambian la tecnología:
1. **Preguntar solo por lo que se ve**: los grupos de las historias visibles (unas 33) y sus vecinos. Es lo que hace la evaluación con los casos: entre 20 y 70 preguntas por vuelta completa.
2. **Correr el editor menos seguido** (por ejemplo, cada 2 horas), y entre una vuelta y otra reusar sus uniones por continuidad de ids.
3. **Un modelo más barato para el editor**, evaluado con los mismos casos.
4. **Pasar a Workers Paid**: 0,011 dólares por cada 1.000 neuronas sobre el cupo. Con la clave por ancla serían unos 0,70 dólares por día (21 por mes), más los 5 del plan.

### Qué aprendí

- La medición de un experimento con modelo solo vale si llegaron todas las respuestas: una pregunta sin respuesta deja el grupo como lo armaron las palabras, y eso puede dar mejor o peor por casualidad.
- El modelo juzga bien pares limpios, pero las palabras le entregan grupos mezclados. El límite está más en la calidad de los grupos que en el modelo.
- La evaluación por casos no mide el costo ni la cantidad: el control general tiene que acompañar cada iteración.

## Quinta serie (14 y 15/12): el editor en otro servicio y las vueltas de 10 minutos

### Los casos

| # | Cambio | Notas bien | Composición bien | Partidos | Vigencia bien | Preguntas al modelo |
|---|---|---|---|---|---|---|
| 14b completa | Editor v4 en Gemma (Cloudflare), con las 65 respuestas que faltaban | **94,7 %** | 34 de 38 | 4 | 100 % | 65 más |
| 15a y 15b | Editor v4 en GitHub Models, en lotes de 10 | no se pudo medir | | | | 0 respuestas |

- **14b completa** es la mejor medición hasta ahora en notas bien ubicadas. Redrado pasa de 5 pedazos a 3. Pero el ICE se parte, porque con su respuesta el editor separa la demanda de las huelgas de hambre, y la ficha dice que son la misma historia. Falta que Nico confirme esa ficha.
- **GitHub Models ya no existe:** GitHub lo retiró el 30/7/2026. El servicio responde «200 OK» en texto, sin modelo detrás (diagnóstico del 15/12 con una llamada). Las variantes 15a y 15b dieron lo mismo que sin editor. El código de proveedor y lotes (`editor_lote`, `EDITOR_PROVEEDOR`) queda, porque sirve con cualquier servicio compatible.
- **Las preguntas en lotes con Gemma** todavía no se midieron en los casos. Hay que ver si decide igual de bien con 10 pares por pedido que con uno.

### Control general con vueltas cada 10 minutos (11/12, 145 vueltas, 12 historias de Hoy)

| Regla para rehacer un título | Títulos por día |
|---|---|
| Con cualquier cambio de notas (la de hoy) | 662 |
| Si cambia la nota representativa del tema | 284 |
| Con 5 notas nuevas | 173 |
| Con un 30 % de notas nuevas | **149** |

Con vueltas cada 10 minutos, la regla de hoy titularía 662 veces por día. Con «30 % de notas nuevas» serían 149, menos que los 258 que hace hoy `main` con vueltas cada 30 minutos. Esta regla se adapta al tamaño de la historia, que era la objeción de Nico a «5 notas».

**El editor solo sobre lo visible, cada hora y en lotes de 10:** 24 vueltas por día, 1.694 decisiones y 192 pedidos (entre 1 y 18 por vuelta). Con Gemma, en lotes, cada decisión costaría unas 8 neuronas (estimación: comparten las instrucciones). Serían unas 13.500 neuronas por día, más que todo el cupo gratis, sin contar el titulador. **Así no entra.** Para que entre hay que bajar la demanda unas 4 veces: correrlo cada 3 o 4 horas, guardar las respuestas por «ancla» y no por descripción, y consultar 2 vecinos en lugar de 3. Eso se mide con el control general antes de gastar cupo.

## Corrección del 15/12: el costo por pregunta

**Una pregunta del editor cuesta unas 9,6 neuronas, no 19.** Cada respuesta de Cloudflare informa las neuronas que gastó (`usage.neurons`). En los 150 títulos de la evaluación del titulador la fórmula da exacta:
- 9,09 neuronas por cada 1.000 tokens de entrada;
- 4,55 por cada 1.000 tokens de entrada que ya estaban en la caché de Cloudflare;
- 27,27 por cada 1.000 tokens de salida.

El 19 de la cuarta serie salía de dividir el cupo agotado el 14/12 por las preguntas del editor. Pero los experimentos de ese día explican unas 4.400 neuronas y los títulos unas 500, y falta saber qué gastó el resto. Desde el 15/12 el editor guarda las neuronas informadas en `editor_cache.json` (`_neuronas`).

**Qué pesa en cada pregunta del editor** (v4, unos 900 tokens de entrada y 52 de salida, 9,6 neuronas):

| Parte | Tokens | Neuronas | Peso |
|---|---|---|---|
| Instrucciones con los ejemplos | ~415 | 3,8 | 39 % |
| Bajadas de las notas (hasta 180 caracteres cada una) | ~270 | 2,5 | 26 % |
| Títulos de las notas (hasta 4 o 5 por grupo) | ~190 | 1,7 | 18 % |
| Respuesta en JSON con el motivo | ~52 de salida | 1,4 | 15 % |

Con el formato de hoy, el editor sobre lo visible, cada hora y en lotes, gastaría unas 10.000 neuronas por día. Con un pedido corto bajaría a unas 2 neuronas por decisión: 2 o 3 títulos por grupo, sin bajadas, las instrucciones una vez por lote y una letra de respuesta. Hay que medir si decide igual de bien.

**Otra corrección (15/12):** el 14/12 falló solo la vuelta del titulador de las 10:57. Desde las 12 tituló con Gemma el resto del día: 131 títulos entre las 12 y las 21 (`registro/2026-12-14.jsonl` de `informado-titulos`). Según el panel de Cloudflare (captura de Nico del 15/12, últimas 24 horas), un día normal gasta unas 3.000 neuronas en títulos, unas 15 por título. La corrida de la 14b completa gastó unas 580.

## Sexta serie (15/12): pedidos cortos, para gastar menos

Pedido de Nico: hacer más eficiente lo que hay antes de pensar en pagar o en cambiar de tecnología.

| # | Cambio | Notas bien | Casos bien | Partidos | Vigencia bien | Neuronas por decisión |
|---|---|---|---|---|---|---|
| 14b completa | Editor v4 de a una pregunta (instrucciones largas, títulos y bajadas, JSON con motivo) | 94,7 % | 34 de 38 | 4 | 100 % | 9,6 |
| **16a** | **Editor corto:** hasta 3 títulos por grupo, sin repetidos ni bajadas; instrucciones cortas una vez cada 10 pares; una letra por par («1S 2N…») | 94,0 % | 34 de 38 | 4 | 100 % | **1,6** |

- **Decide casi igual con la sexta parte del gasto:** 407 decisiones en 54 pedidos gastaron 662 neuronas (lo informa Cloudflare). Fallan los mismos 4 casos; Santucho queda en 4 pedazos en lugar de 3.
- **Con este formato, el editor entra en el cupo:** sobre lo visible y cada hora serían unas 1.700 decisiones por día, unas 2.800 neuronas.
- **El titulador corto** (rama `eficiencia-titulos` de `informado-titulos`, pull request #7) cuesta 10,6 neuronas por título en lugar de 15,2, con 98 % de fichas contra 97,3 %.

### Cómo cuenta el cupo Cloudflare (consulta del 15/12)

Desde el 15/12 la clave de Cloudflare puede leer las estadísticas (workflow «Uso de Workers AI», `resultados/uso_workers_ai.json`). **Ningún día UTC llegó a 10.000 neuronas:** 6.452 el 13/12 y 6.692 el 14/12. El corte del 14/12 a las 10:57 coincide con las **últimas 24 horas**: desde el mediodía del 13/12 suman unas 10.500. La documentación dice que el cupo se reinicia a las 00:00 UTC, pero los datos se parecen más a una ventana móvil de 24 horas. **Regla para los experimentos:** antes de gastar, mirar las neuronas de las últimas 24 horas con ese workflow, y dejar margen para el titulador (unas 150 a 300 por hora).

**La ficha del ICE (Nico, 15/12):** la huelga de hambre no es una protesta contra el centro de detención de la demanda, así que son dos historias distintas. El caso `control-ice-inmigrantes` se separó en `control-ice-demanda` y `control-ice-huelga`, cada una con las notas de la otra como ajenas. Ahora son 39 casos. Con las respuestas guardadas, sin gastar cupo, la 16a (editor corto) da **94,8 % de notas bien, 36 de 39 casos, 3 partidos** (Santucho, Central-Gimnasia y Redrado), 100 % de vigencia y ningún oculto. Los dos casos del ICE salen bien.

## Séptima serie (15/12): las propuestas de la investigación

Propuestas de `claude/investigacion-agrupador-resultados.md` (proyecto de Claude). Todas las mediciones con los 39 casos. «Sin editor» compara contra la iteración 9 medida hoy; «con editor», contra la 16a. Las que no llevan editor no gastan cupo.

| # | Cambio | Notas bien | Casos bien | Partidos | Vigencia | Ocultos |
|---|---|---|---|---|---|---|
| 9 | Iteración 9, sin editor (base de hoy) | 91,1 % | 32 de 39 | 4 | 100 % | 0 |
| 16a | Editor corto (base con editor) | **94,8 %** | **36 de 39** | 3 | 100 % | 0 |
| 17a | Identidad fija: cada nota entra una sola vez, sin juez | 83,3 % | 21 de 39 | 16 | 100 % | 0 |
| 17b | 17a con rearmado nocturno de la semana (hereda los números) | 87,4 % | 29 de 39 | 7 | 100 % | 0 |
| 17c | 17b sin la unión por nombres entre historias | 85,5 % | 29 de 39 | 7 | 100 % | 0 |
| 17e | 17b con notas transitorias: las de las últimas 4 horas se reagrupan entre sí en cada vuelta y entran en bloque (patente de Yahoo) | 89,2 % | 31 de 39 | 5 | 90 % | 0 |
| 17d | Reubicar notas (centro propio contra centros vecinos, margen 0,05), sin editor | 92,2 % | 33 de 39 | 3 | 90 % | 1 |
| **18a-0** | **Partidos por ficha, sin editor** | 91,4 % | 33 de 39 | 3 | 100 % | 0 |
| 18b-0 | Partidos por ficha + reubicar, sin editor | 92,9 % | 34 de 39 | 2 | 90 % | 1 |
| 18c-0 | 18b-0 con reubicar solo desde grupos de hasta 4 notas | 92,2 % | 33 de 39 | 3 | 90 % | 1 |

- **Similitud aprendida (alternativa 3): no gana.** Un clasificador (logística o árboles) con 8 rasgos (coseno completo, sin nombres y de nombres, horas, misma sección, internacional distinto, mismo diario, «otros»), entrenado con 2.417 pares de las respuestas del juez y validado dejando un caso afuera, separa los pares de los casos con un AUC por caso de 0,908, contra 0,918 de la mezcla de hoy (0,3 completo + 0,7 sin nombres). Sumando los pares de los casos al entrenamiento empeora (0,57 a 0,73): los casos son pocos y muy distintos. El juez da peso al texto completo y a los nombres, y casi nada al texto sin nombres: decide por hecho. `similitud.py` queda para volver a probar con los rasgos de la ficha.
- **Identidad fija (alternativa 1), sin juez: empeora.** Asignar cada nota una sola vez, al llegar, parte historias que el agrupador por lotes une después: las primeras notas del deck de Caballito se pegaron a la historia del Trambus, que ya existía, y Menem reelecto quedó en dos historias armadas en paralelo. Con el rearmado nocturno mejora, pero las notas del día siguen decidiéndose en línea. Las notas mal ubicadas caen en la zona gris (similitud promedio entre 0,07 y 0,14), que es donde la propuesta pone al juez: **la medición que define es con juez** (workflow «Identidad fija con juez»).
- **Cuánto preguntaría el juez con identidad fija** (17b con zona gris de 0,07 a 0,14, sin modelo): unas 490 preguntas de nota contra historia y 90 de historia contra historia por día, unas 580 decisiones. En lotes por vuelta serían entre 700 y 1.000 neuronas por día, por debajo de la estimación de la investigación (2.000 a 3.300). Las que tocan los casos son 536 en los 22 días.
- **Ficha del hecho (alternativa 2):** con Gemma, en lotes de 20, **1,72 neuronas por nota** (medido: 2.024 neuronas, 1.179 notas). En 819 el modelo copió la «N» del formato y corrió los campos; se corrigieron las instrucciones (con una línea de ejemplo) y el lector, y se vuelven a pedir. La fecha del hecho sale inconsistente (el mismo partido, con fecha 22/11 y 24/11), así que por ahora no se usa. La pareja de equipos sí es estable.
- **Partidos por ficha:** las notas que la ficha marca como partido de los mismos dos equipos, dentro de las 72 horas, van a un grupo propio. Arregla Central-Gimnasia (sacaba una nota del grupo de 78 de los cuartos) sin romper ningún caso. Es la primera mejora limpia sin modelo desde la iteración 9.
- **Reubicar notas: no se usa.** Saca notas de grupos armados por una palabra (Santucho con «dictaduras»), pero también parte historias grandes en sus hechos: el grupo del BCRA se dividió en el acto de Milei, la promulgación y Redrado, y el caso perdió la vigencia. Corta por hecho, no por historia.
- **Lo que falta medir con modelo** (16/12, cuando haya cupo): la 18a (16a + partidos por ficha) y la identidad fija con juez (17j).
- **Diagnóstico de los 3 partidos de la 16a:** en los tres, la historia principal está bien armada y lo que falta son notas sueltas en grupos chicos formados por una palabra en común («duras críticas», «conducción», «dictaduras», «pensar») o en un grupo grande mezclado (los cuartos del Clausura).

### Cuándo rehacer un título (15/12): la regla de «hecho nuevo»

Medida sobre el volcado del control general del 11/12 (iteración 9, vueltas cada 10 minutos, 12 de Hoy; `resultados/volcado_0.jsonl.gz`) con `reglas_titulos.py`. Los títulos vencidos se miden en 100 momentos al azar de historias visibles (49 historias). Claude marcó a mano en qué momento aparece un hecho que cambia el título (`resultados/titulos/marcas_titulos.json`: 16 cambios en 15 historias); Nico revisa 20 (`resultados/titulos/revision_nico.md`).

| Regla | Títulos por día | Títulos vencidos |
|---|---|---|
| Con cualquier cambio de notas (producción) | 647 | 0 % |
| Con 30 % de notas nuevas (retirada) | 132 | 7 % |
| Hecho nuevo, umbral 0,35, 2 diarios | 144 | 6 % |
| **Hecho nuevo, umbral 0,25, 2 diarios** | **159** | **4 %** |
| Hecho nuevo, umbral 0,25, 1 diario | 312 | 2 % |

- **«Hecho nuevo»:** se rehace cuando entran al menos 2 notas «novedosas» de 2 diarios distintos que se parecen entre sí. Es novedosa si se parece poco (coseno sin nombres menor que el umbral) a las notas con que se tituló, o si trae un nombre propio nuevo o un verbo de desenlace que no estaba. Freno de 45 minutos por historia. No depende del tamaño de la historia.
- Con la lista de verbos de la investigación daba 5 %. Se sumaron «logró», «renovó», «adjudicó», «obtuvo», «dictaminó», «se realizó», «expulsó», «deportó» e «inauguró», que salieron de esta misma muestra: el 4 % está ajustado a ella y **hay que confirmarlo con otro día**.
- Lo que se escapa: el bitcoin (lo publicó un solo diario, y la regla pide 2) y el dictamen del presupuesto universitario (las dos notas se parecen poco entre sí).
- La regla de producción da 647 en la reproducción y 662 en el control: la diferencia son historias que cambian de número entre vueltas.

## Octava serie (16/12): con el juez, hacia el objetivo

Desde el 16/12 Informado está en pausa (pedido de Nico) y el titulador de producción no gasta cupo. Todas con Gemma y las respuestas completas (ninguna variante llegó al tope de pedidos). 39 casos.

| # | Cambio | Notas bien | Casos bien | Partidos | Vigencia | Ocultos |
|---|---|---|---|---|---|---|
| 16a | Editor corto (base) | 94,8 % | 36 de 39 | 3 | 100 % | 0 |
| 18a | 16a + partidos por ficha | 95,2 % | 37 de 39 | 2 | 100 % | 0 |
| 19a | 18a + nota por nota en lotes (grupos de hasta 3, 2 grupos grandes por nota) | 96,3 % | 37 de 39 | 2 | 100 % | 0 |
| 19b | 19a + candidatos por nombres (0,15), grupos de hasta 4 | 95,5 % | 34 de 39 | 4 | 100 % | 0 |
| 19c | 19b con grupos de hasta 5 | 95,5 % | 34 de 39 | 4 | 100 % | 0 |
| **20a** | **19a + notas fuera de lugar** | **96,7 %** | **37 de 39** | **2** | 100 % | 0 |
| 20b | 19a + palabras de prensa | 95,9 % | 37 de 39 | 2 | 100 % | 0 |
| 20c | 20a + palabras de prensa | 96,7 % | 37 de 39 | 2 | 100 % | 0 |
| 21a | 20a + nombres exclusivos (el 60 % de las menciones de un nombre está en un grupo grande) | 97,0 % | 36 de 39 | 3 | 100 % | 0 |
| **21b** | **21a con parecido de texto mínimo 0,10 para esos candidatos (final)** | **97,8 %** | **38 de 39** | **1** | 100 % | 0 |
| 22a | 21b + el grupo se describe con sus notas más parecidas a la nota | 97,0 % | 37 de 39 | 2 | 100 % | 0 |

- **Partidos por ficha (18a)** resuelve Central-Gimnasia también con el juez, y pasa el 95 % de notas bien.
- **Nota por nota en lotes (19a):** la 14d (que nunca se midió completa) llevada al formato corto. Cada nota de un grupo de hasta 3 se pregunta contra los 2 grupos grandes más parecidos. Suma 1,1 puntos.
- **Candidatos por nombres (19b, descartado):** el juez dice que sí por protagonista. La amenaza al Papa se fue con García Cuerva, la CIA con una nota de Trump sobre Cuba, Messi con su boletín, y con grupos de hasta 4 se revisaron grupos coherentes (Central-Gimnasia y las jubilaciones docentes se rompieron). El parecido de texto no separa las mudanzas buenas (0,10 a 0,23) de las malas (0,04 a 0,38).
- **Notas fuera de lugar (20a):** una nota de un grupo de cualquier tamaño se pregunta contra otro grupo grande si su centro le queda al menos 0,05 más cerca que el de su propio grupo (sin ella) y pasa 0,15. Las notas que juntó la regla de partidos no se mueven. «La UBA canceló el homenaje», que estaba dentro del grupo de la mesa política, vuelve a Santucho (de 3 pedazos a 2).
- **Palabras de prensa (20b, sin efecto):** sacar «dura», «crítica», «fuerte», «polémica» y otros adjetivos no despega «duras críticas a la Carta Orgánica» de las otras «duras críticas».
- **Lo que queda** (Santucho y Redrado) son notas que comparten con su historia un nombre exclusivo («Santucho», «Carta Orgánica») pero poco texto sin nombres: «Quién fue Mario Santucho», «Santucho, Gordon, la UBA y la glorificación del terror», Larrabure, «duras críticas a la modificación de la Carta Orgánica» y «Pese a la nueva Carta Orgánica, el Banco Central seguirá interviniendo». Dos notas de Santucho no están entre las notas de esa hora y no se pueden ubicar.
- **Arreglos de memoria:** los centros de los grupos en la revisión nota por nota pasan a ser matrices dispersas (con densas, la hora del 11/12 no entraba en 8 GB).

- **Nombres exclusivos (21a y 21b):** si la mayoría de las notas de la semana que nombran a alguien («Santucho», «Carta Orgánica») está en un grupo grande, una nota con ese nombre que quedó en otro grupo se pregunta contra él. Sin piso de texto (21a), el juez unió la CIA con una nota de Maduro y rompió la mesa política; con un parecido mínimo de 0,10 (21b), Santucho queda entero y no se rompe nada. **La 21b es la versión final.**
- **Describir el grupo con sus notas más parecidas (22a, descartado):** cambia respuestas del juez (Santucho vuelve a partirse) y no arregla Redrado.
- **Lo que queda: Redrado en 2.** El juez rechaza siempre «Duras críticas a la modificación de la Carta Orgánica» contra el grupo del BCRA, descripto por el acto de Milei, aunque sus instrucciones dicen que las críticas son parte de la historia (con el ejemplo de Redrado).
- **Costo en producción** (control general del 11/12 con la 21b, vueltas cada 30 minutos, juez sobre lo visible, sin llamar al modelo): 3.862 preguntas nuevas por día en 470 pedidos, unas 6.200 neuronas. En producción va con un tope de 20 pedidos por vuelta.
- **Memoria:** con el juez sobre todos los grupos de la semana, los centros densos no entraban en 8 GB; con centros dispersos, la vuelta del 11/12 usa 4,5 GB y tarda 81 segundos.

## Novena serie (17/12): el juez en la API de Gemini

- **23a (la 21b con el juez en Google, Gemma 4 26B gratis): no se pudo medir.** En 2 horas el workflow hizo 32 pedidos y guardó 99 respuestas, de unas 1.500, y se cortó por tiempo.
- **Diagnóstico** (`latencia_google.py`, 17/12 a las 12:37): Gemma 4 26B en Google contestó las 3 veces «503: el modelo tiene mucha demanda»; Gemma 4 31B contestó 1 de 3, en 71 segundos y razonando en voz alta sin dar las respuestas, y las otras 2 con 503. Cloudflare contestó las 3 en un segundo (16 neuronas por lote de 10 pares).
- **Conclusión:** el cupo gratis de Gemma en Google existe, pero hoy el modelo está saturado. No sirve como base del juez; a lo sumo como primer intento con Cloudflare de respaldo inmediato.
- **Groq (17/12):** la API rechazaba los pedidos con «403, error code: 1010» por el identificador por defecto de Python; con un identificador propio anda.
- **Prueba de acuerdo** (`acuerdo_juez.py`, 300 pares que ya contestó Gemma, mitad «sí» y mitad «no»; 32 se pueden juzgar con los casos):

| Modelo | Coincide con Gemma | Acierta en los casos (32) | Segundos por pedido |
|---|---|---|---|
| Gemma 4 26B (Cloudflare) | — | 81,2 % | ~1 |
| **Qwen 3.8 27B (Groq)** | **83,3 %** | **96,9 %** | **0,4** |
| gpt-oss-120b (Groq) | 81,0 % | 81,2 % | 1,3 |
| gpt-oss-20b (Groq) | 74,3 % | 59,4 % | 0,5 |

| # | Cambio | Notas bien | Casos bien | Partidos | Vigencia | Ocultos |
|---|---|---|---|---|---|---|
| 21b | Final con Gemma en Cloudflare | 97,8 % | 38 de 39 | 1 | 100 % | 0 |
| **24a** | **21b con el juez en Groq (Qwen 3.8 27B), lotes de 20, sin respaldo** | **98,5 %** | **39 de 39** | **0** | **100 %** | **0** |

- **24a cumple los cuatro objetivos.** 685 respuestas en 61 pedidos, sin errores. Qwen usa unos 140 tokens por decisión sin razonamiento (`reasoning_effort: none`), así que el cupo gratis de Groq (100 pedidos y 200.000 tokens por día) da para unas 1.400 decisiones diarias; lo que sobra va a Cloudflare.
- **A producción:** `informado-procesamiento` #5.

## Décima serie: pruebas del núcleo (18/12)

Informado en pausa desde las 11:06 del 18/12 (pedido de Nico, `informado` #67). Rama `pruebas-nucleo` de `informado-procesamiento` (main + estas pruebas). Nada de esto está en `main`.

**Casos nuevos:** 11 casos armados con los reportes de Nico del 18/12 (`informado` #34 a #66), con id `r18-…`, a las 8:30 del 18/12. Dos son de historias (`"nivel": "historia"`): miden la unión de temas que muestra la app. Las notas del 12 al 18/12 se congelaron en `notas/` (lo ya congelado no cambió). CGT y ATE quedó afuera hasta que Nico defina el criterio.

### Prueba 1: memoria del juez por notas (`EDITOR_REUSO`)

La clave de cada pregunta sale de los títulos que ve el juez, y entre ellos están los más nuevos del grupo: cada nota nueva cambia la clave. Con `EDITOR_REUSO=θ`, una respuesta guardada sirve para dos grupos que se parecen a los de esa respuesta en al menos θ (Jaccard por ids de notas).

Control general, jueves 11/12, vueltas por franja, memoria vacía con 6 h de calentamiento (solo cuenta, no pregunta):

| Variante | Preguntas nuevas por día | Pedidos por día | Máximo por vuelta |
|---|---|---|---|
| Como hoy | 3.885 | 305 | 9 |
| θ 0,7 | 2.527 | 243 | 8 |
| θ 0,5 | 1.663 | 195 | 5 |

Los 39 casos no cambian (98,5 %), pero eso solo prueba que el código no rompe nada: las respuestas viejas no tienen ids. Falta saber si la respuesta reusada es tan buena como una nueva. Sigue por encima de los 100 pedidos por día de Groq.

### Prueba 3: el significado como filtro (`cohesion_significado`, `historias_significado`)

Una nota que no se parece en significado al resto de su grupo queda sola (después del juez), y dos temas se unen en una historia solo si además se parecen en significado. No une nada (la iteración 10 mostró que el significado une por tema general).

Experimento con los 50 casos (39 + 11), juez Qwen en Groq:

| Variante | Notas bien (50) | Partidos | 39 casos bien | 11 casos del 18/12 bien |
|---|---|---|---|---|
| 24a (main) | 87,0 % | 2 | 39 | 0 |
| MiniLM, cohesión 0,35, historias 0,6 | 87,5 % | 2 | 39 | 1 |
| MiniLM, 0,45 y 0,7 | 88,6 % | 2 | 39 | 1 |
| MiniLM, 0,55 y 0,8 | 90,5 % | 1 | 39 | 2 |
| mpnet, 0,45 y 0,7 | 90,8 % | 0 | 39 | 1 |
| **mpnet, 0,55 y 0,8** | **91,6 %** | **0** | **39** | **3** |

- **Ojo con la medición:** Groq llegó a sus 100 pedidos del día (producción los había usado a la mañana) y las cuatro primeras variantes no recibieron respuestas para las preguntas nuevas del 18/12. Las dos de mpnet sí. Se repitió 24a en la sesión con todas las respuestas ya guardadas: **0 de 11**. El juez, tal como está, no arregla ninguno de los casos reportados.
- **Lo que arregla el filtro (mpnet 0,55):** Doral sin Ponzio, el Trofeo de Campeones sin Colapinto ni el árbitro de Titanes, Zelenski sin Francia ni Irán.
- **Lo que no:** los «muertos» siguen juntos (el significado también los ve parecidos), la IA conserva 4 notas ajenas, Tevez 2, la inflación mayorista conserva a Lula. Francia queda sin tema: sus 2 notas salen del grupo y no se vuelven a juntar entre sí.
- **Historias:** el filtro no frena PASO con Súper RIGI: para el significado, dos leyes votadas en el Congreso se parecen mucho.

### Prueba 4: la sección y la ficha del hecho como freno (`partir_seccion`, `partir_pais`, `historias_freno`)

Idea de Nico (18/12): las palabras proponen, y algo con sentido confirma o frena. El clasificador ya sabe la sección de cada nota, y la ficha del hecho (una por nota, Gemma en Cloudflare) sabe en qué país pasó. Después del juez, un grupo que mezcla fútbol con otra sección, o hechos de países distintos, se parte. Las fichas de producción (2.556) se sumaron a las de la evaluación y se pidieron las que faltaban (cubren 974 de las 976 notas de los grupos de los casos). Por un error, se pidieron unas 1.240 en lugar de 148: unas 2.000 neuronas.

| Variante | Notas bien (50) | Partidos | 39 de siempre | 11 del 18/12 |
|---|---|---|---|---|
| 24a, con las fichas completas | 87,8 % | 0 | 39 | 1 |
| + sección (fútbol e internacionales aparte) | 87,0 % | 2 | 37 | 1 |
| + sección y país | 90,5 % | 3 | 37 | 2 |
| + historias con freno | 90,5 % | 3 | 37 | 2 |
| Freno corregido: solo fútbol aparte, y país (medido en la sesión con las respuestas guardadas) | 91,3 % | 1 | 39 | 2 |
| **Freno corregido + significado (mpnet, 0,55 y 0,8)** | **92,9 %** | **0** | **39** | **4** |

- **Internacionales no se separa de las secciones nacionales:** rompía la condena del Gobierno a Irán y al Papa con García Cuerva, que son repercusiones argentinas de un hecho de afuera.
- **El país sí sirve:** separa el alud de Perú de la mortalidad en la Argentina, y achica las notas ajenas de Francia, Zelenski, Tevez y la IA.
- **Volver a juntar por protagonistas compartidos no sirve** (`pais_protagonistas`): «Estados Unidos» o «Milei» unen historias distintas. Es el mismo error del juez del 16/12.
- **El freno en historias no cambia nada:** PASO y Súper RIGI son de la misma sección y del mismo país. Eso le toca al juez de historias.
- **Con las fichas completas, la regla de partidos ya arregla el Trofeo de Campeones.**
- **Mortalidad en la Argentina queda sin tema** porque sus dos notas son de «otros», que solo forman tema junto a notas de las seis secciones: hay que revisar si el caso está bien planteado.
- **Francia queda sin tema** cuando el significado saca sus dos notas: falta que las notas sacadas se vuelvan a juntar entre sí.
- **Costo:** el freno no usa Groq ni Cloudflare. Las fichas ya están en el presupuesto (~1.900 neuronas por día).

### Prueba 2: el juez de historias (`historias_juez`)

Los pares de temas que las palabras unirían en una historia se le preguntan al juez en un lote; si dice que no, no se unen; sin respuesta, vale la regla de palabras. Son muy pocos pares: de 1 a 2 por hora de los casos.

| Variante | Notas bien (50) | Partidos | 39 de siempre | 11 del 18/12 |
|---|---|---|---|---|
| 24a + juez de historias | 90,2 % | 0 | 39 | 3 (Trofeo, PASO y Senado-Súper RIGI) |
| **Propuesta completa: freno + significado + juez de historias** | **95,4 %** | **0** | **39** | **6** |

- **El juez de historias separa PASO de Súper RIGI** con 2 pares.
- **La propuesta completa pasa el 95 % de notas bien ubicadas en los 50 casos**, sin asuntos partidos ni temas vigentes ocultos.
- **Siguen mal:** Francia (queda sin tema), mortalidad en la Argentina (notas de «otros»: revisar el caso), Tevez (1 ajena), la IA (3 ajenas) e inflación mayorista (Lula).
- **Groq se agotó de nuevo** en la segunda variante: 5 pares de historias de tres horas de los casos viejos quedaron sin respuesta y usaron la regla de palabras. Las horas del 18/12 tuvieron todas sus respuestas, y los casos viejos se miden por tema, así que no cambia la tabla.
- **Fichas de la semana:** la corrida sin tope se cortó en el primer pedido porque Cloudflare ya había usado sus 10.000 neuronas del día. Quedan 6.614 por pedir.

## Undécima serie: 19/12

### Volver a juntar las notas sacadas (`reagrupar_sacadas`) y juez para las dudosas (`cohesion_dudosa`)

Experimento con los 50 casos, sobre la propuesta completa (freno + significado + juez de historias):

| Variante | Notas bien (50) | Partidos | 39 de siempre | 11 del 18/12 |
|---|---|---|---|---|
| Propuesta completa (18/12) | 95,4 % | 0 | 39 | 6 |
| **+ volver a juntar las sacadas (0,6)** | **95,9 %** | **0** | **39** | **7** |
| + juez para las dudosas (0,55 a 0,70) | 95,1 % | 1 | 37 | 8 |

- **Volver a juntar arregla Francia** y no rompe nada. Se midió con todas las respuestas del juez.
- **El juez para las dudosas saca demasiado:** 43 de 81 notas dudosas en una hora. Arregla a Tevez, pero rompe la AUH (partida) y la huelga del ICE (sin tema). Además, Groq cortó 7 pedidos en horas de los casos viejos, así que la medición quedó incompleta. Descartado por ahora.
- **Siguen mal:** la IA (3 ajenas), la inflación mayorista (Lula), Tevez (1 ajena) y mortalidad (notas de «otros»: revisar el caso).

### ¿La respuesta reusada vale lo mismo que una nueva? (`EDITOR_REUSO`)

Sin gastar cupo. Primero se anotaron los ids de notas en las 755 respuestas guardadas de los 50 casos. Después, para cada pregunta que ya tenía respuesta, se buscó la mejor respuesta de otra pregunta parecida por notas:

| Notas en común (mínimo de los dos grupos) | Preguntas que se podrían reusar | Coincide con la respuesta real |
|---|---|---|
| 50 % | 294 | 87,4 % |
| 70 % | 196 | 88,3 % |
| 90 % | 56 | 89,3 % |

Y forzando el reuso en lugar de la respuesta real (`EDITOR_REUSO_FORZAR`), los casos casi no cambian: **87,5 % con 50 % y con 70 % de notas en común, frente a 87,8 % sin reusar**, con los mismos casos bien. La memoria por notas es segura: baja los pedidos al juez de 305 a 195 por día, sin empeorar los casos.

### La mejor variante con las fichas de la semana (20/12)

Las fichas de la semana se completaron en siete corridas entre el 19/12 y el 20/12: 11.928 de 12.108 (faltan 180, casi todas de «otros»). El cupo de Cloudflare es una ventana de 24 horas, no un día fijo, según el informe «Uso de Workers AI».

Repetida la mejor variante (propuesta completa + volver a juntar las sacadas) con esas fichas: **95,9 %, 0 partidos, 39 de 39, 7 de 11 y vigencia 100 %**, con todas las respuestas del juez (9 preguntas nuevas, 3 pedidos, sin errores). Es igual que con las fichas de los grupos de los casos. Las fichas de toda la semana sirven para medir un día entero y para prender Informado, no para los casos.

## Duodécima serie (22/12): Informado habla de ahora (vuelta 004 de Informado, D-080)

Dos cambios (rama `claude/vigencia-ahora`, un commit cada uno):

1. **Ventana de 3 días** (`ventana_temas_dias`): los temas se arman con las notas de los últimos 3 días, no 7. Coincide con el límite de 72 horas entre dos notas de un tema. La búsqueda y los avisos siguen con 7 días.
2. **Vigencia** (`agrupador/vigencia.py`, `vigencia`): de cada diario cuenta una nota por día, la que más pesa (0,25 + jerarquía); cada 24 horas una nota pesa la mitad; si al menos 3 diarios nombran una fecha que ya pasó y ninguna de hoy o futura llega a 3, la historia pesa la mitad. `hoy.historias` se ordena por vigencia, con las historias que tienen alguna nota en las últimas 48 horas.

**La medida:** cuántas notas que estuvieron entre las 3 primeras de una portada en las 24 horas previas, sin contar Olé, quedan dentro de los 12 primeros temas de Hoy. Es optimista en días pasados, porque `home_mejor_pos` guarda la mejor posición también después de esa hora.

### Las pruebas de Nico (chat del 22/12, sin IA ni filtro de significado)

| Momento | Hoy | Solo vigencia, 7 días | Vigencia y 3 días | Notas de tapa |
|---|---|---|---|---|
| 11/12, 21:00 | 12 | 16 | 19 | 34 |
| 15/12, 9:00 | 11 | 20 | 18 | 38 |
| 17/12, 21:00 | 17 | 16 | 16 | 43 |
| 18/12, 8:00 | 8 | 17 | 24 | 47 |
| 21/12, 9:00 | 12 | 11 | 15 | 31 |
| **Total** | **60** | **80** | **92** | **193** |

Con 4 días, casi igual que con 3.

### La repetición de Claude (22/12, sin IA ni filtro de significado)

Notas del recolector del 22/12 (13:54 UTC), recortadas por `fecha` a cada hora; clasificador y agrupador como en producción, con `PARAMS_EXTRA` sin editor, juez de historias, fichas, país ni significado. «Hoy» es `main`.

| Momento | Hoy | Solo vigencia, 7 días | Vigencia y 3 días | Notas de tapa |
|---|---|---|---|---|
| 11/12, 21:00 | 12 | 16 | 19 | 37 |
| 15/12, 9:00 | 11 | 20 | 19 | 39 |
| 17/12, 21:00 | 16 | 16 | 15 | 43 |
| 18/12, 8:00 | 8 | 15 | 22 | 47 |
| 21/12, 9:00 | 10 | 14 | 16 | 32 |
| **Total** | **57** | **81** | **91** | **198** |

- **Las notas de tapa dan 198 y no 193.** Coinciden el 17 y el 18/12; en los otros días hay 1 a 3 notas más. Lo más probable es que el recolector haya actualizado `home_mejor_pos` después de la medición de Nico. Con 91 de 198 (46 %) se pasa el umbral de 87.
- **22/12 a las 00:12:** Hoy tiene 260 historias (con `main`, 13). El paro de la CGT queda 10.º (acontecido, pesa la mitad). **El acuerdo con Estados Unidos queda 14.º, no entre los 5 primeros:** en esta corrida no se junta con el Presupuesto (27.º), que es lo que en la prueba de Nico lo subía. Juntos sumarían 5,08 y quedarían 3.º. No se tocó: es agrupamiento.
- **Equivalencia:** con `vigencia: 0` y `ventana_temas_dias: 7`, `actual.json` y `notas_semana.json` salen idénticos a `main` (21/12, 9:00), salvo los campos y parámetros nuevos.

### Los casos (sin IA; 7 y 3 días, los dos con la vigencia prendida)

Para las dos corridas se sacaron de cada caso las notas con más de 3 días a la hora del caso (70 de 383), porque la ventana nueva las deja afuera a propósito (`resultados/2026-12-22-vuelta004-casos.json`). Quedaron 42 casos: 8 se quedaron sin notas.

| | Casos | Notas bien | Composición bien | Partidos | Vigencia bien | Vigentes ocultos |
|---|---|---|---|---|---|---|
| 7 días | 42 | 81,5 % | 69,0 % | 3 | 100 % | 0 |
| 3 días | 42 | 80,1 % | 59,5 % | 4 | 90 % | 1 |
| 7 días, sin los casos de un solo diario | 37 | 81,0 % | 64,9 % | 3 | 100 % (10) | 0 |
| 3 días, sin los casos de un solo diario | 37 | 81,4 % | 62,2 % | 4 | 90 % (10) | 1 |

- **Los casos de un solo diario:** 5 casos quedan con notas publicadas a esa hora de un solo diario (Central-Gimnasia, Belgrano Cargas, AUH de diciembre, CIA y Cuba, huelga del ICE). Un tema necesita 2 diarios (`min_diarios_tema`), así que no pueden salir bien. Con 7 días salían bien porque se unían con las notas viejas que el filtro ya no cuenta.
- **Notas bien no empeora** (81,0 → 81,4). **Composición y vigencia sí, más de 2 puntos,** por dos casos:
  - **Messi y el Balón de Oro (26/11, 18:00):** con 3 días, la nota de Diario Popular se va a un grupo armado por la palabra «eligió» (la playa de Mar del Plata, Kiki Ramos y Haití) y el asunto queda partido en 2. Es el tipo de grupo que el juez separa en producción, pero esta medición no lo usa.
  - **La Carta Orgánica con Redrado (11/12, 18:00):** la composición mejora (de 5 pedazos a 3), pero el tema principal pasa a ser el de la promulgación del 9/12, que junta 5 notas del caso y no está en Hoy. El tema de Redrado sigue en Hoy en las dos corridas. La vigencia se mide con `hoy.temas` del tema principal, que esta vuelta no cambia.
- La ventana no se subió (pedido de Nico): los dos casos quedan para que Nico decida.

### La corrida «como producción», sin claves (22/12, 14:14:56 UTC)

Se usaron la recolección de la última publicación, la memoria del juez y las fichas de `publicado`, `EDITOR_REUSO=0.5` y el significado, sin claves: no hubo ningún pedido nuevo. `main` sin claves repite 11 de los 12 temas publicados (comparten al menos la mitad de las notas).

| | Publicado | `main` sin claves | Rama nueva sin claves |
|---|---|---|---|
| Notas de tapa en los 12 primeros (de 60) | 12 | 12 | 16 |
| Historias en Hoy | — | 72 | 179 |

La posición de portada es la que había a esa hora, así que esta medida no es optimista. Con la vigencia salen de los 12 Premios Olimpia (36.º) y el paro de la CGT (19.º), los dos acontecidos; también ANSES y el aguinaldo (23.º), que con 3 días pierde notas. Entra 12.º el Trofeo de Campeones de River (19/12), por tres notas del 22/12: ya pasó, pero ninguna nota nombra la fecha, así que no pesa la mitad. Los 12 de cada columna están en el pull request `nicoceijas/informado-procesamiento#8`.

## Decimotercera serie (22/12): qué se habla ahora (vuelta 005 de Informado)

**La pregunta (Nico):** si ordenar Hoy por lo que se habla ahora mismo y lo que es inminente (la propuesta de la vuelta 005) mejora el orden de D-080 que corre desde el 22/12. **Es solo medición: no cambia producción.** Sin IA: cero neuronas y cero pedidos a Groq. Scripts en `evaluacion/temas/vuelta005/` y datos en `resultados/2026-12-22-vuelta005/`.

### Cómo se midió

- **Cada momento, con la recolección de esa hora.** Se rearmaron 321 recolecciones del historial de `informado-recolector` (11/12 y del 15 al 22/12), cada una con su commit: la posición en portada es la que había a esa hora, no la mejor posterior. Clasificador y agrupador de `main` (con D-080), sin IA, como en la duodécima serie, y encadenadas con el `actual.json` anterior para que los ids sigan como en producción. Una cadena por día, con 6 horas de precalentamiento.
- **Tapa actual:** una nota está entre las 10 primeras de su portada en una recolección si su `home_top10_corridas` subió frente a la recolección anterior.
- **Una sola agrupación por momento:** las variantes solo reordenan las mismas historias. V0 reproduce exacto el `hoy.historias` del agrupador. Todas usan la misma entrada de D-080 (alguna nota en 48 horas) y `puesto` de desempate.
- **47 momentos:** 0:30, 7, 9, 13, 19 y 23 del 16 al 22/12 (el 22, hasta las 13:18), con el fin de semana del 19 y el 20; los 5 de la vuelta 004 (11/12 21:00, 15/12 9:00, 17/12 21:00, 18/12 8:00 y 21/12 9:00) y los casos del 22/12 (0:12, 10:54 y 13:18). Cada momento usa la última recolección hasta esa hora. Hay 4 con más de 40 minutos de atraso, porque no hubo recolección: 16/12 0:30 y 13:00, 18/12 8:00 y 19:00 (el 18/12 no hubo recolecciones entre las 16:41 y las 19:25).
- **Se eligió con el 18, 19 y 21/12 y se confirmó con el 11, 15, 16, 17, 20 y 22/12.**
- **Medida 1 (se sigue hablando):** de los 12 primeros, cuántos reciben notas de 3 diarios o más en las 6 horas siguientes. Se usan los momentos de 7 a 19 con recolección a las +6 horas (23 momentos). Las notas nuevas se asignan con los grupos de la recolección posterior: una historia posterior le corresponde a la anterior con la que comparte más notas, o a cualquiera de la que se lleva al menos el 30 % de sus notas (fusiones y particiones). **Corrección:** con solo «la que comparte más», el 18/12 a las 7 el Senado y el Presupuesto (5 diarios en 6 horas) daba 0, porque a las 12:15 se fusionó con Diputados.
- **Medida 2 (en tapa):** la de la vuelta 004 (notas entre las 3 primeras de una portada, sin Olé, publicadas en las 24 horas previas, que quedan en los 12), con la mejor posición **hasta esa hora**.
- **Medida 4 (costo):** `planear` del titulador (`titulador/produccion.py`, con su regla de hecho nuevo) en cada recolección del día, con `hoy.historias` reemplazado por el orden de cada variante. Cada pendiente cuenta como un título (10,6 neuronas). Los títulos por día salen de los días completos con recolección cada 20 minutos (18 a 21/12). La simulación sin IA da 51 títulos por día con V0; producción tituló 67 el 18/12 y 129 el 21/12, con juez y otro orden.

### Las variantes

| | Qué es |
|---|---|
| V0 | Producción: D-080 |
| V1 | La propuesta: 50 «se habla ahora» (vida media de 6 h, 6 diarios) + 25 «en tapa ahora» (3 diarios) + 25 «inminente» (fecha de hoy, mañana o pasado en el título, en 2 diarios y en un tercio) |
| V2 | V1 sin «inminente» |
| V3 | D-080 con vida media de 6 horas |
| V4 | V1 con el descuento de D-080 (acontecido × 0,5) |
| V5 | D-080 con vida media de 12 horas |
| V8 | D-080 × (1 + diarios en tapa ahora / 3, hasta 1): premio por tapa actual, hasta el doble |
| V10 | Solo «se habla ahora» (50, 6 horas) |
| V12 | V5 con el premio de V8 |

También se probaron, solo en los días de ajuste: la propuesta con 12 horas (V6, V7), D-080 con premio por inminente (V9, hasta × 1,5: no cambia nada), solo tapa (V11: 3,45 en la medida 1), V3 con premio por tapa (V13), V8 con medio premio (V14) y V8 sin descuento (V15). Ninguna pasa a V0 por un tema.

### Resultados

| Variante | 1. Se sigue hablando (de 12, 23 momentos) | 2. En tapa (47 momentos) | 3. Apagados (de 12) | 4a. Cambian por vuelta | 4b. Títulos por día (18 a 21/12) | Neuronas por día |
|---|---|---|---|---|---|---|
| **V0** | **4,17** | **784 de 1925 (40,7 %)** | **5,79** | **0,91** | **51** | **541** |
| V1 | 4,17 (=) | 689 (35,8 %, −4,9) | 3,47 | 1,78 | 77 (+50 %) | 814 |
| V2 | 4,22 (+0,04) | 713 (37,0 %, −3,7) | 3,04 | 1,75 | 78 (+53 %) | 827 |
| V3 | 4,26 (+0,09) | 753 (39,1 %, −1,6) | 3,45 | 1,58 | 74 (+46 %) | 787 |
| V4 | 3,96 (−0,22) | 665 (34,5 %, −6,2) | 3,62 | 1,89 | 80 (+57 %) | 848 |
| V5 | 4,22 (+0,04) | 814 (42,3 %, +1,6) | 4,79 | 1,08 | 56 (+9 %) | 591 |
| V8 | 4,35 (+0,17) | 833 (43,3 %, +2,6) | 5,68 | 1,17 | 54 (+5 %) | 567 |
| V10 | 4,48 (+0,30) | 619 (32,2 %, −8,5) | 2,47 | 1,73 | 77 (+51 %) | 816 |
| V12 | 4,26 (+0,09) | 851 (44,2 %, +3,5) | 4,81 | 1,22 | 61 (+19 %) | 644 |

- **Ninguna variante cumple el éxito** (+1 tema en la medida 1, no más de −2 puntos en tapa y no más de +20 % de títulos). La mejor en la medida 1 (V10) gana 0,30 temas y pierde 8,5 puntos de tapa. **Se queda D-080.**
- **Ajuste y confirmación dicen lo mismo.** Medida 1 en ajuste (12 momentos) y confirmación (11): V0 4,42 y 3,91; V1 4,17 y 4,18; V3 4,67 y 3,82; V8 4,50 y 4,18; V12 4,58 y 3,91. La tapa de V8 sube en los dos grupos (+3,7 y +1,8 puntos) y la de V1 baja en los dos (−5,5 y −4,5).
- **Por momento, las diferencias son ruido:** V1 contra V0 mejora en 7 momentos, empata en 10 y empeora en 6 (de −3 a +2). V8: mejora en 6, empata en 15 y empeora en 2.
- **El techo:** si se eligieran las 12 historias que de verdad siguieron, serían 9,9 de 12. Más de la mitad de las que siguen con 3 diarios o más tenía 0 a 3 diarios en las 24 horas previas: es lo nuevo que ninguna señal anticipa. Lo que sí predice que un tema siga (días de ajuste, todas las historias que entran en Hoy): 6 diarios en las últimas 6 horas (58 % siguió), 8 o más en 24 horas (53 %), vigencia de D-080 de 5 o más (44 a 48 %) y 3 o más diarios en tapa ahora (50 a 75 %, con pocos casos). Con la fecha del hecho: por venir 35 %, acontecido 21 %, sin fecha 3 %.
- **La vuelta 004 con la posición de esa hora:** en sus 5 momentos, V0 deja en los 12 88 de 182 notas de tapa (48 %). La medición de la duodécima serie daba 91 de 198 (46 %) con la mejor posición posterior.

### Qué aporta cada parte de la propuesta

- **«Se habla ahora» (6 horas):** baja los temas apagados (de 5,8 a 3,0–3,5 de 12; de día, de 5,4 a 2,7–3,2), pero eso es casi por construcción, porque mide lo mismo que premia. No mejora la medida 1, baja la tapa entre 1,6 y 4,9 puntos, duplica los cambios por vuelta y pide entre 46 y 53 % más de títulos (entre 250 y 290 neuronas más por día). La vida media de 12 horas (V5) queda en el medio: +9 % de títulos y +1,6 puntos de tapa, sin ganar en la medida 1.
- **«En tapa ahora»:** es la única señal que mejora la tapa sin costo. Como premio sobre D-080 (V8): +2,6 puntos de tapa, +0,17 temas y +5 % de títulos. Sola (V11) no sirve: 3,45 temas. **Límite:** hoy la tapa actual casi solo la dan Página/12 (11 notas por recolección), Perfil (9,2), Diario Popular (7,9) y Ámbito (6,2). La Nación aporta 1,6, Infobae 0,8 y Clarín, Olé y El Cronista, 0 (ver el diagnóstico).
- **«Inminente»:** no aporta. V1 contra V2: −0,05 temas y −1,2 puntos de tapa. Como premio sobre D-080 (V9), no cambia ningún momento. Y mete notas de servicio arriba: ANSES, cobros o aguinaldo están entre los 5 primeros en 10 de los 47 momentos con V1 y en 3 con V2 (V0: 0), y contando el tiempo y las cotizaciones, 17 contra 4 (V0: 2). Ayuda en un caso: el veredicto por Maradona (13:18), que entra 7.º solo por la fecha.
- **El descuento de D-080 sobre la propuesta (V4):** empeora todo.
- **La cantidad de notas fuera del cálculo:** D-080 ya no la usa.

### Los casos (puesto en Hoy; agrupación sin IA)

| Caso | Pide | V0 | V1 | V2 | V3 | V4 | V5 | V8 | V12 |
|---|---|---|---|---|---|---|---|---|---|
| 21/12 19:00 · conciliación del paro de vuelos | en los 12 | 6 ✓ | 2 ✓ | 2 ✓ | 3 ✓ | 2 ✓ | 5 ✓ | 4 ✓ | 3 ✓ |
| 22/12 0:12 · temas en Hoy | 12 o más | 260 ✓ | 260 ✓ | 260 ✓ | 260 ✓ | 260 ✓ | 260 ✓ | 260 ✓ | 260 ✓ |
| 22/12 0:12 · acuerdo con Estados Unidos | entre los 5 | 12 ✗ | 35 ✗ | 35 ✗ | 33 ✗ | 32 ✗ | 22 ✗ | 12 ✗ | 25 ✗ |
| 22/12 10:54 · robo del auto de Rosatti | fuera de los 12 | 16 ✓ | 32 ✓ | 31 ✓ | 17 ✓ | 31 ✓ | 15 ✓ | 19 ✓ | 17 ✓ |
| 22/12 13:18 · CGT | fuera de los 5 | 18 ✓ | 19 ✓ | 17 ✓ | 59 ✓ | 60 ✓ | 35 ✓ | 22 ✓ | 36 ✓ |
| 22/12 13:18 · usuarios sin luz | en los 12 | 10 ✓ | 11 ✓ | 7 ✓ | 4 ✓ | 11 ✓ | 5 ✓ | 12 ✓ | 7 ✓ |
| 22/12 13:18 · veredicto por Maradona | en los 12 | 94 ✗ | 7 ✓ | 39 ✗ | 39 ✗ | 7 ✓ | 60 ✗ | 96 ✗ | 64 ✗ |
| ANSES y cobros entre los 5 primeros (47 momentos) | ninguno | 0 ✓ | 10 ✗ | 3 ✗ | 1 ✗ | 11 ✗ | 0 ✓ | 0 ✓ | 2 ✗ |

- **El acuerdo con Estados Unidos a las 0:12** no entra entre los 5 con ninguna variante: en la agrupación sin IA, su historia tiene 4 notas con ese tema y 1 diario en las últimas 6 horas. El Senado lo trataba ese día, pero lo que lo subía era unirse al Presupuesto (duodécima serie). Es agrupamiento, no orden.
- **El veredicto por Maradona** solo entra por la fecha del título (V1 y V4). Su historia tiene 3 notas: el resto del asunto, 16 notas de 7 diarios, quedó en un grupo que no llega a tema por «otros» (diagnóstico).
- **No coinciden con la foto del prompt** (recolección de las 13:18 publicada, con juez): ahí la CGT estaba 4.ª, los usuarios sin luz 14.º y Maradona 63.º; sin IA, 18.º, 10.º y 94.º. Los casos se miden sobre la agrupación sin IA.

Las listas de V0, V1 y V8 del 20/12 a las 13, el 21/12 a las 13 y el 22/12 a las 13:18 están en `resultados/2026-12-22-vuelta005/lado_a_lado.md`. V0 y V1 comparten 4, 8 y 6 de 12; V0 y V8, 10, 10 y 11.

### Diagnóstico, sin arreglar

**Portadas** (notas del 19 al 22/12, posición de portada guardada):

| Diario | Notas | Vistas en portada | Entre las 10 primeras | Entre las 3 primeras | Mejor puesto en 3 semanas |
|---|---|---|---|---|---|
| Clarín | 602 | 341 | 0 | 0 | 11 (nunca mejor desde el 1/12) |
| Olé | 532 | 280 | 0 | 0 | 19 |
| El Cronista | 374 | 316 | 0 | 0 | 23 (el 9/12, una vez 3) |
| La Nación | 738 | 441 | 29 | 0 | 7 |
| Infobae | 497 | 150 | 25 | 17 | 2 |
| Página/12, Perfil, Diario Popular y Ámbito | | | 24 a 155 | 17 a 58 | 1 o 2 |

- **El Cronista: la portada es la edición de Estados Unidos.** Bajada el 22/12 desde una máquina en Estados Unidos, como las de GitHub donde corre el recolector, `https://www.cronista.com` redirige a `/usa/`. `posiciones_home` cuenta 70 enlaces (el recolector registró 71 en su última recolección): los 8 primeros son menús y mercados (`/usa/ultimas-noticias-usa/`, `/MercadosOnline/…`), y siguen notas de `/usa/`, que el recolector no guarda. Las notas argentinas aparecen desde el puesto 55. Ninguna de las 305 notas de El Cronista del 20 al 22/12 es de `/usa/`.
- **La Nación: los primeros enlaces son de menú.** Los 6 primeros que pasan el filtro de `posiciones_home` son secciones, cartas de lectores y etiquetas (`/economia/comercio-exterior/`, `/opinion/carta-de-lectores/`, `/tema/dolar-blue-tid67294/`), y después vienen los «en vivo». Por eso su mejor puesto es 7 y nunca entra entre las 3 primeras.
- **Clarín y Olé: sin confirmar.** Sus sitios no se pueden habilitar en la red de esta sesión. Su mejor puesto fijo (11 y 19 en tres semanas, todos los días) indica un bloque fijo de enlaces que pasan el filtro antes de la primera nota.
- **Qué implica:** mientras siga así, «en tapa» (D-080, la propuesta o un premio como el de V8) mide casi solo a cuatro diarios, y en D-080 la jerarquía de Clarín, Olé, El Cronista y La Nación vale menos (0,4 desde el puesto 11, contra 1 en el 1 al 3).

**Notas en «otros»** (`diag_otros.py`; un grupo «perdido» tiene 3 diarios o más pero menos de 2 con sección de Informado, así que no llega a tema):

| Recolección | Temas | Grupos perdidos | De los 15 más grandes, con 5 diarios o más | Temas con más diarios contando «otros» |
|---|---|---|---|---|
| 18/12 12:56 | 420 | 109 | 15 | 114 |
| 19/12 12:39 | 371 | 88 | 13 | 97 |
| 21/12 12:47 | 271 | 77 | 13 | 69 |
| 22/12 10:54 | 300 | 91 | 11 | 65 |

- **El veredicto por Maradona** (22/12, 10:54): 16 notas de 7 diarios en un grupo, pero solo la de Olé tiene sección (fútbol). Las demás quedaron en «otros», la mayoría por `sin_coincidencias`. El grupo no es tema, y lo que queda en Hoy es otra historia de 3 notas.
- **Entre los perdidos hay de todo:** fútbol del exterior y ciencia, que no son de Informado, pero también hechos policiales y accidentes con 6 a 8 diarios (el choque y saqueo en La Pampa, el conductor alcoholizado de Villa Urquiza, el crimen de Ramiro Sosa, el ingreso de Ginóbili al Salón de la Fama). Las notas en «otros» son unas 10.650 de 27.976 (38 %); `sin_coincidencias` explica entre 650 y 940 por recolección.
- **Los «temas con más diarios contando otros»** no pierden orden: la vigencia y `puesto` ya cuentan esas notas. Solo cambia el número de diarios que muestra el tema.

### Costo

Sin IA: cero neuronas y cero pedidos a Groq. 321 corridas del agrupador; con la memoria del *stemmer* (`sc/sitecustomize.py`, que da el mismo `actual.json`), unos 20 segundos cada una.
