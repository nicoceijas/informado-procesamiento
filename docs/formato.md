# Formato entre las piezas de Informado

Versión 6 · 22/12/2026 (la ventana de 3 días de los temas, y `vigencia` y `estado_hecho` en cada historia, con el orden nuevo de `hoy.historias`; vuelta 004 de Informado, D-080). Versión 5 · 4/12/2026 (suma los servicios, el registro de la cadena y `disparo` en `origen.json`). Describe lo que pasa hoy de una pieza a otra. Cualquier cambio en estos formatos se acuerda antes con Nico, porque rompe a quien lee.

Nombres (acordados el 4/12): el **clasificador** asigna la sección de cada nota (hoy, dentro del recolector, en `informado/clasificar.py`); el **agrupador** arma temas, historias y avisos (vive y corre en `informado-procesamiento`, que publica el JSON; desde el 4/12, Informado solo lo consume). Dónde termina viviendo cada pieza se decide en la conversación sobre la estructura general.

```
Carril grande (cada 2 horas)
recolector + clasificador ──notas──▶ agrupador ──temas (JSON)──▶ «Publicar» ──▶ Pages ──▶ app
(informado)                     (informado-procesamiento,      (informado: revisa,
                                 rama `publicado`)              registra y alarma)
                                       └──▶ titulador (informado-titulos, prueba)

Carril chico (cada 10 minutos)
servicios: tiempo, alertas del SMN, dólar, riesgo país, inflación ──▶ app (lee la rama directo)
(informado-servicios, rama `publicado`)                         └──▶ «Publicar» (copia de respaldo en Pages)
```

| Pieza | Repositorio | Lee | Escribe |
| --- | --- | --- | --- |
| Recolector y clasificador | `informado` (`informado/recolectar.py` y `clasificar.py`) | RSS, sitemaps y portadas de 9 diarios; `config/fuentes.yaml`, `config/temas.yaml` | `datos/notas/AAAA-MM-DD.json`, con la sección de cada nota en el campo `tema` |
| Agrupador | `informado-procesamiento` (paquete `agrupador/`, workflow «Procesar y publicar el JSON») | `datos/notas/` y `datos/ultima_recoleccion.json` de `informado-recolector` (desde el 11/12) y `config/` de Informado | rama `publicado`: `actual.json`, `notas_semana.json`, `origen.json`, `ids_anterior.json` y `secciones.json` |
| Publicación | `informado` (workflow «Publicar», `informado/consumir.py`, `cadena.py`, `servicios.py`) | ramas `publicado` de `informado-procesamiento` y de `informado-servicios` | `datos/temas/` (copia revisada), `datos/cadena.jsonl` (sección 6) y la app en GitHub Pages (el único que publica) |
| Servicios | `informado-servicios` (paquete `servicios/`, workflow «Servicios (cada 10 minutos)») | Open-Meteo, SMN, Banco Nación, ArgentinaDatos, BCRA, datos.gob.ar; el día del INDEC, las notas de Informado | rama `publicado`: `tiempo.json`, `alertas_smn.json`, `indicadores.json`, `estado.json` (sección 5) |
| Titulador (prueba) | `informado-titulos` | `datos/temas/actual.json` | todavía no publica (formato propuesto abajo) |
| App | `informado` (`app/`) | de Pages: `actual.json`, `notas_semana.json`, `cadena.json`; de la rama `publicado` de servicios (con la copia de Pages de respaldo): `tiempo.json`, `alertas_smn.json`, `indicadores.json`, `estado.json` | nada (solo el teléfono del usuario) |

## 1. Notas (recolector y clasificador → agrupador)

Un archivo por día de publicación en `datos/notas/`, con las últimas 3 semanas. Cada archivo es un objeto `{id_nota: nota}`. Campos de cada nota:

| Campo | Tipo | Qué es |
| --- | --- | --- |
| `id` | texto | 12 caracteres, estable para la misma nota |
| `diario` | texto | clave del diario en `config/fuentes.yaml` (`clarin`, `lanacion`, …) |
| `url` | texto | enlace a la nota |
| `titulo`, `bajada` | texto | tal como los publica el diario (bajada recortada) |
| `fecha` | ISO 8601 con zona | publicación |
| `seccion` | texto | sección según el diario (puede venir vacía) |
| `tema` | texto | **sección** de Informado que asignó el clasificador (`politica`, `economia`, `futbol`, …, `otros`). Pese al nombre, no es el tema |
| `palabras_clave` | lista | del sitemap, si las hay |
| `edicion_impresa` | sí/no | salió en la edición impresa |
| `home_mejor_pos` | número o nulo | mejor posición en la portada (1 = principal) |
| `fuentes`, `titulo_de`, `visto_primero`, `visto_ultimo` | | de dónde y cuándo se la vio |

Nunca se guarda el cuerpo de la nota.

## 2. Configuración (Informado → agrupador)

Sigue en `config/` del repositorio de Informado, porque ahí la edita la tarea de errores. El agrupador la recibe como carpeta (`--config`). Usa:

- `fuentes.yaml`: `diarios` (nombre, portada, patrón de id en la URL), `servicio_sin_tema`, listas de clima (`clima_tema_principal`, `clima_exterior`, `clima_argentina`).
- `temas.yaml`: `temas` (nombre de cada sección) y `futbol_equipos`.

Las listas que están en el código (`TITULOS_SERVICIO`, `AFECTA`, `OTRA_CORTE`, `NO_ROTULO`, …) viajaron con el código y, desde el 4/12, se editan en `informado-procesamiento`.

## 3. Temas (agrupador → app y titulador)

Se publican en la rama `publicado` de `informado-procesamiento` e Informado los copia, revisados, a su `datos/temas/`.

`datos/temas/actual.json`. Claves de primer nivel:

| Clave | Qué es |
| --- | --- |
| `generado` | hora de la corrida (ISO) |
| `temas` | grupos de notas que cuentan lo mismo (ver abajo) |
| `historias` | temas de la ventana unidos por sección: lo que la app muestra como «tema» |
| `semana` | `propuestos` (ids de historias, por impacto), `propuestos_cuota` (variedad), `afuera`, `afuera_cuota`, `propuestos_temas`, `desde`, `hasta`, `criterio`. Desde el 22/12, `desde` es el primer día de la ventana de los temas |
| `hoy` | `fecha`, `temas` e `historias` de hoy, ordenados. Desde el 22/12, `historias` va ordenado por vigencia (ver abajo) y el Póster lo muestra en ese orden, sin reordenar |
| `afecta`, `tu_dia` | avisos de «Antes de salir» y «Lo que viene» (`paros`), dólar y clima |
| `secciones`, `diarios` | nombres para mostrar |
| `parametros`, `estadisticas` | con qué parámetros se corrió y cuánto dio |

Tema (`temas[]`): `id`, `titulo` (titular representativo), `terminos`, `seccion`, `seccion_nombre`, `puntaje`, `convergencia`, `jerarquia`, `diarios`, `n_notas`, `n_tapas_home`, `dias` (notas por día), `en_seguimiento`, `activo_hoy`, `puntaje_hoy`, `ultima`, `notas` (cada una: `id`, `diario`, `titulo`, `bajada`, `url`, `fecha`, `edicion_impresa`, `home_mejor_pos`).

Historia (`historias[]`): `id`, `temas` (ids), `seccion`, `seccion_nombre`, `titulo` (rótulo automático de 3 palabras), `ultimo` (último titular), `n_diarios`, `n_notas`, `n_dias`, `desde`, `dias`, `hoy`, `convergencia`, `jerarquia`, `tapas`, `puntaje`, `puesto`, `feed` (por día, con eventos: `tema`, `titulo`, `fecha`, `notas`), `vigencia` y `estado_hecho` (desde el 22/12, ver abajo).

`origen.json` (desde el 4/12): de qué recolección salió el JSON. Campos: `procesado`, `recoleccion_inicio`, `recoleccion_fin` (es también el `generado` de `actual.json`), `informado_commit`, `procesamiento_commit`, `estadisticas` y `disparo` (versión 5: `aviso` si lo lanzó el aviso de Informado, `respaldo` si fue la revisión cada 30 minutos, `manual`). Informado lo usa para no publicar nunca un JSON más viejo que el que ya tiene.

### Vigencia y orden de Hoy (22/12, D-080 de Informado)

Cada historia trae dos campos nuevos, calculados sin IA con todas las notas de sus temas (`agrupador/vigencia.py`):

| Campo | Qué es |
| --- | --- |
| `vigencia` | cuánto pesa la historia ahora, con dos decimales. De cada diario cuenta una sola nota por día, la que más pesa: `0,25 + peso_jerarquia` (1 si estuvo entre las 3 primeras de la portada, 0,7 hasta la 10, 0,4 hasta la 25, 0,15 más abajo, 0,8 si salió en la edición impresa). Cada 24 horas, una nota pesa la mitad. Si el hecho ya aconteció, la suma se multiplica por 0,5 |
| `estado_hecho` | `por_venir` si al menos 3 diarios nombran una misma fecha de hoy o futura; `acontecido` si al menos 3 nombran una misma fecha que ya pasó y ninguna de hoy o futura llega a 3; `sin_fecha` en los demás casos. Solo cuentan los días sueltos que nombran el título y la bajada, de 3 días antes a 14 después de publicada cada nota |

**Orden de `hoy.historias`:** entran las historias con alguna nota en las últimas 48 horas (no solo las del día de calendario), de mayor a menor `vigencia` (sin redondear), con `puesto` de desempate. El Póster de la app, el titulador y la cadena toman las 12 primeras tal cual (el diseño G3, que ya no se usa, todavía las reordena por notas de hoy). Con `parametros.vigencia` en 0, vuelve el orden anterior: las historias con notas del día de calendario, por cantidad de notas de hoy (`hoy`) y `puesto`. Los campos `vigencia` y `estado_hecho` se publican igual.

### Ventana de los temas (22/12, D-080 de Informado)

Los temas se arman con las notas de los últimos `parametros.ventana_temas_dias` días (3; hasta el 22/12, 7), contados desde la hora de la corrida: con 72 horas, igual que el límite entre dos notas de un tema (`ventana_horas`). Eso toca 4 días de calendario. `semana.desde` es el primer de esos días. `dias` de cada historia sigue teniendo 7 lugares (de hace 6 días a hoy) para no romper la app; los anteriores a la ventana quedan en cero. La búsqueda (`notas_semana.json`) y los avisos de «Antes de salir» siguen mirando 7 días.

`datos/temas/notas_semana.json`: lista para la búsqueda, con las notas de los últimos 7 días, cada nota como `{i: id, d: diario, t: título, u: url, f: fecha (16 caracteres), s: sección}`.

### Ids estables (4/12, pedido de Nico)

El mismo tema y la misma historia conservan su `id` de una corrida a otra (`agrupador/continuidad.py`). «Procesar» le pasa al agrupador los ids de la corrida anterior, armados con el `actual.json` publicado antes, y publica esa entrada como `ids_anterior.json` junto a los demás archivos (Informado lo copia a `datos/temas/`), para que la verificación pueda repetir la corrida byte a byte.

- Un tema hereda el id de uno anterior si comparten al menos la mitad de las notas de los dos lados.
- Una historia conserva su id si la anterior era la misma (mismo criterio, con todas sus notas) y ese id sigue siendo el de uno de sus temas: el id de una historia es siempre el de uno de sus temas.
- `ids_anterior.json`: `{"generado": "…", "temas": {"<id>": ["<id de nota>", …]}, "historias": {"<id>": ["<id de tema>", …]}}`.
- Sin `ids_anterior.json` (por ejemplo, al simular a mano), los ids salen como antes: el del tema, sha1 de la nota de id más chico; el de la historia, el de su tema más viejo.

## 4. Títulos (titulador → app) · en producción desde el 4/12

`titulos.json`, en la rama `publicado` de `informado-titulos` (un solo commit que se reemplaza). «Publicar» de Informado lo revisa (`informado/consumir_titulos.py`: que se lea, que traiga `titulos` y que no sea más viejo) y lo copia a `datos/temas/titulos.json` y a la página. La app lo lee además de `actual.json`: si un tema tiene `titulo`, muestra ese; si no (falta, todavía no se tituló o el control lo descartó), muestra el `titulo` de la historia, que es el rótulo automático.

```json
{
  "generado": "2026-12-04T22:50:00+00:00",
  "temas_de": "2026-12-04T20:59:22+00:00",
  "modelo": "qwen3.5-4b",
  "pendientes": ["<id de historia>"],
  "estadisticas": {"visibles": 86, "visibles_con_titulo": 80, "generados_esta_vuelta": 12,
                   "descartados_esta_vuelta": 1, "errores_esta_vuelta": 0, "pendientes": 0, "segundos_esta_vuelta": 690},
  "errores": [],
  "titulos": {
    "<id de historia>": {"titulo": "Murió Warren Buffett a los 96 años", "propuesto": "Murió Warren Buffett a los 96 años",
                          "hecho_central": "Murió Warren Buffett", "control_ok": true, "control_motivos": [],
                          "rotulo": "Warren Buffett, imperio y fortuna", "rotulo_actual": "…", "huella": "9f2c41ab0e11",
                          "n_notas": 35, "n_diarios": 8, "seccion": "economia", "generado": "…", "segundos": 54.1,
                          "modelo": "qwen3.5-4b", "anteriores": [{"titulo": "…", "propuesto": "…", "rotulo": "…", "generado": "…", "n_notas": 30}]}
  }
}
```

- `titulo` es `null` si el control descartó el título; lo que propuso el modelo queda en `propuesto` y el motivo en `control_motivos`.
- `temas_de` es el `generado` del `actual.json` que se tituló. Si la app tiene otro, igual sirve para las historias cuyo id siga existiendo.
- `desactualizado: true`: cambiaron las notas de la historia y todavía no se rehízo; mientras tanto se muestra el anterior.
- Se titulan las historias visibles (`semana.propuestos`, `hoy.historias`, `semana.propuestos_cuota`, `semana.afuera` y `semana.afuera_cuota`, en ese orden), con un tope de 100 minutos por vuelta; lo que no entra queda en `pendientes`.
- Cada título generado queda además en `registro/AAAA-MM-DD.jsonl` (rama `main` de `informado-titulos`), con el rótulo automático al lado, para medir cómo anduvo.

### Requisito: títulos estables (pedido de Nico, 4/12)

Un título no se rehace en cada corrida de 2 horas. Se mantiene igual mientras no cambien las notas que contiene la historia.

- Cada título guarda `huella`: sha1 de los ids de las notas de la historia, ordenados (12 caracteres). Si la huella es la misma, se copia el título anterior sin llamar al modelo, aunque la historia haya cambiado de id.
- Si entraron notas nuevas, se vuelve a titular. Más adelante, con el antetítulo, el título cambiaría solo si cambia el hecho central, no porque aparezcan derivados.
- Los ids ya son estables entre corridas (ver la sección 3, «Ids estables»).

## 5. Servicios (informado-servicios → app) · desde el 4/12

Rama `publicado` de `informado-servicios`, un solo commit que se reemplaza en cada vuelta (cada 10 minutos). Antes de publicar, cada archivo se valida (que se lea, que tenga los campos y que no sea más viejo que el anterior); si no pasa, queda el anterior. La app los lee de `https://raw.githubusercontent.com/nicoceijas/informado-servicios/publicado/<archivo>` y se queda con el más nuevo entre ese y la copia de Pages.

- `tiempo.json`: `actualizado`, `zonas` (por zona: `id`, `nombre`, `temp`, `estado`, `hora`, `fuente`, `url`, `min`, `max`, `fuente_minmax`, `pronostico`), `errores`. Igual que el que medía Informado.
- `alertas_smn.json`: `actualizado`, `ok`, `amba` (alertas vigentes o próximas en el AMBA), `fuente`, `url`, `control`, `error` si falló. Igual que el que medía Informado.
- `indicadores.json`: `generado` (hora de la vuelta), `dolar` (`compra`, `venta`, `fecha`), `riesgo_pais` (`valor`, `fecha`), `inflacion` (`valor`, `mes`, `mes_nombre`), cada uno con `fuente`, `url`, `actualizado` (falso si quedó el último valor bueno) y `medido` (cuándo se midió). Si la inflación es provisoria, trae además `provisorio: true` y `diarios` (los diarios que coincidieron).
- `estado.json`: `actualizado`, `medido` (qué se midió en esta vuelta), `servicios` (por servicio: `intento`, `ok`, `error`), `inflacion` (`oficial`, `provisorio`, `ultimo_provisorio`, `discrepancia`, `publicacion_vigente`, `proxima_publicacion`), `validacion`, `avisos` y `alarmas` (`clave`, `texto`).

## 6. Registro de la cadena (Informado) · desde el 4/12

`datos/cadena.jsonl` en Informado: una línea por cada JSON de temas que «Publicar» consume o rechaza (los rechazos iguales seguidos no se repiten), 30 días. Campos: `registrado`, `resultado` (`nuevo` o `rechazado: motivo`), `publicar_disparo` (`workflow_dispatch` si llegó el aviso, `schedule` si fue el respaldo, `push`), `recoleccion_inicio`, `recoleccion_fin`, `notas_nuevas` (por diario), `errores_recoleccion`, `procesado`, `procesamiento_disparo`, `procesamiento_commit`, `demora_min` (de fin de recolección a la publicación), `pages` (`pendiente`, `ok` o `fallo`), `pages_hora` y `visibilidad` (`notas_semana`, `en_temas`, `en_hoy` —las 12 historias de Hoy—, `en_semana` —las 12 propuestas— y `por_diario`). Pages lleva las últimas 50 líneas en `datos/cadena.json`, para el panel del modo Nico.

## 7. Secciones (clasificador → agrupador) · en producción desde el 11/12

`secciones.json`. Desde el 11/12 (paso 2 de la mudanza), «Procesar» corre primero el clasificador y el agrupador toma de este archivo la sección de cada nota (`--secciones`), no la que guardó el recolector: las descartadas no entran y una nota que no figura conserva la suya. Se publica en la rama `publicado`, junto con `actual.json`, para que la verificación repita la corrida. La comparación con el clasificador del recolector sigue en la rama `clasificado` hasta que el recolector deje de clasificar.

```json
{"generado": "...", "recoleccion_fin": "...",
 "notas": {"2026-12-04": {"<id>": {"seccion": "politica", "tema": "politica", "motivo": "seccion:politica"}}},
 "descartadas": {"2026-12-04": {"<id>": "seccion:honduras"}},
 "estadisticas": {"clasificadas": 0, "descartadas": 0, "por_tema": {}}}
```

Va por día de publicación, como `datos/notas/`, porque una misma nota puede estar guardada en dos días con datos distintos. `seccion` es la sección del diario (la de la URL o, si el clasificador no la conoce, la del feed); `tema` es la sección de Informado. `descartadas` son las notas que no entran (opción A, elegida por Nico el 4/12: secciones excluidas, títulos excluidos, «EN VIVO» y notas automáticas de partidos), con el motivo.

La comparación con lo que guardó el recolector queda en `verificacion/clasificador.json` (`estado`: `identico`, `distinto` o `esperando`; `ventana`: las notas de los últimos 8 días, que el recolector reclasifica en cada corrida).
