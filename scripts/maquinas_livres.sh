#!/bin/bash
# Mostra a carga atual das máquinas de MAQUINAS (scripts/config.sh), da mais livre para a mais
# ocupada, para escolher onde medir. Precisa de ssh sem password entre as máquinas.
# Uso: scripts/maquinas_livres.sh

source "$(dirname "$0")/config.sh"

for m in $MAQUINAS; do
    estado=$(timeout 5 ssh -o BatchMode=yes -o ConnectTimeout=3 "$m" \
        'echo "$(cut -d" " -f1 /proc/loadavg) $(who | wc -l)"' 2>/dev/null)
    [ -n "$estado" ] && echo "$m $estado"
done | sort -k2 -g | awk 'BEGIN {print "maquina carga_1min sessoes"} {print}'
