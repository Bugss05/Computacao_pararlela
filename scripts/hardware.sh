#!/bin/bash
# Deteta e mostra o hardware da máquina atual (para o relatório e para interpretar speedups).
# Uso: scripts/hardware.sh

echo "maquina:          $(hostname)"
echo "cpu:              $(lscpu | awk -F: '/Model name/ {gsub(/^ +/, "", $2); print $2; exit}')"
echo "sockets:          $(lscpu | awk -F: '/Socket\(s\)/ {gsub(/ /, "", $2); print $2}')"
echo "cores fisicos:    $(lscpu -p=core,socket | grep -v '^#' | sort -u | wc -l)"
echo "threads hardware: $(nproc)"
echo "cache L3:         $(lscpu | awk -F: '/L3/ {gsub(/^ +/, "", $2); print $2; exit}')"
echo "memoria:          $(free -h | awk '/Mem:/ {print $2}')"
echo "gcc:              $(gcc -dumpfullversion 2>/dev/null || gcc -dumpversion)"
echo "sistema:          $(uname -sr)"
