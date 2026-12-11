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

## Qué falta

- **Santucho** (5 pedazos y 9 notas sin tema): las notas de contexto, como «Quién fue Santucho» o la columna de Larrabure, forman pares de un solo diario o de dos, y no se unen al tema principal. Hay además dos notas mal ubicadas: «La UBA canceló el homenaje» quedó en el tema de las sesiones extraordinarias.
- **Redrado** (5 pedazos): las notas del 10 y el 11/12 sobre la Carta Orgánica quedan sueltas o pegadas a temas que no tienen nada que ver.
- **García Cuerva** (2 pedazos): el castigo a la mezcla internacional y nacional lo parte, porque unos diarios lo publicaron en Internacionales y otros en Política.
- **Riesgo de sobreajuste:** son 11 casos, elegidos porque fallaban. Faltan casos de control (temas que hoy están bien) para comprobar que los cambios no rompen lo que andaba.
