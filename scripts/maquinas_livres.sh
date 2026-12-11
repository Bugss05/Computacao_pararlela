#!/bin/bash
# Mostra a carga atual das máquinas do Lab8 (l801 a l829, sem a l813), da mais livre para a mais
# ocupada, para escolher onde medir. Precisa de ssh sem password entre as máquinas do DCC.
# Uso: scripts/maquinas_livres.sh

for n in $(seq 801 829); do
    [ "$n" -eq 813 ] && continue
    estado=$(timeout 5 ssh -o BatchMode=yes -o ConnectTimeout=3 "l$n" \
        'echo "$(cut -d" " -f1 /proc/loadavg) $(who | wc -l)"' 2>/dev/null)
    [ -n "$estado" ] && echo "l$n $estado"
done | sort -k2 -g | awk 'BEGIN {print "maquina carga_1min sessoes"} {print}'
