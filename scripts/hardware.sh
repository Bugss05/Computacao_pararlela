#!/bin/bash
# Deteta e mostra o hardware da máquina atual (para o relatório e para interpretar speedups).
# Uso: scripts/hardware.sh

# Em Windows (Git Bash) não há lscpu nem free: mostra o que se consegue e avisa.
if ! command -v lscpu > /dev/null; then
    echo "maquina:          $(hostname)"
    echo "cpu:              $(grep -m1 'model name' /proc/cpuinfo 2>/dev/null | cut -d: -f2)"
    echo "threads hardware: ${NUMBER_OF_PROCESSORS:-$(nproc)}"
    echo "gcc:              $(gcc -dumpfullversion 2>/dev/null || gcc -dumpversion)"
    echo "sistema:          $(uname -sr)  (sem lscpu: cores físicos e cache não detetados)"
    exit 0
fi

echo "maquina:          $(hostname)"
echo "cpu:              $(lscpu | awk -F: '/Model name/ {gsub(/^ +/, "", $2); print $2; exit}')"
echo "sockets:          $(lscpu | awk -F: '/Socket\(s\)/ {gsub(/ /, "", $2); print $2}')"
echo "cores fisicos:    $(lscpu -p=core,socket | grep -v '^#' | sort -u | wc -l)"
echo "threads hardware: $(nproc)"
echo "cache L3:         $(lscpu | awk -F: '/L3/ {gsub(/^ +/, "", $2); print $2; exit}')"
echo "memoria:          $(free -h | awk '/Mem:/ {print $2}')"
echo "gcc:              $(gcc -dumpfullversion 2>/dev/null || gcc -dumpversion)"
echo "sistema:          $(uname -sr)"
