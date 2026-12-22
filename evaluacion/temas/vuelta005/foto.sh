#!/bin/bash
# foto.sh COMMIT SALIDA [ACTUAL_ANTERIOR]  -> corre clasificador+agrupador sin IA sobre datos/ del commit
set -e
C=$1; S=$2; A=$3
W=${VUELTA005_DIR:-/tmp/vuelta005}/datos/$C
if [ ! -d $W/datos ]; then mkdir -p $W; git -C /home/user/informado-recolector archive $C datos | tar -x -C $W; fi
mkdir -p $S; S=$(cd $S; pwd)
export PYTHONPATH=${VUELTA005_SC:-$(dirname $0)/sc}
export PARAMS_EXTRA='{"editor": 0, "historias_juez": 0, "fichas_partidos": 0, "partir_pais": 0, "cohesion_significado": 0, "reagrupar_sacadas": 0, "historias_significado": 0}'
EX=""; [ -n "$A" ] && EX="--actual-anterior $A"
cd ${PROC:-/home/user/informado-procesamiento}
python3 procesar.py /home/user/informado $S --datos $W/datos --forzar $EX > $S/log.txt 2>&1
rm -f $S/notas_semana.json $S/ids_anterior.json
