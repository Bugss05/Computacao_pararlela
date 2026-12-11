#!/bin/bash
# Mede o tempo (sem I/O, lido da linha "Tempo: X ms" em stderr) para 1, 2, 4, 8 e 16 threads
# e calcula o speedup face à versão sequencial e face a 1 thread.
# Cada medição é repetida REPS vezes e fica a mediana.
# Uso: scripts/medir.sh <ficheiro_input> [exe_paralelo] [exe_sequencial]

INPUT=$1
PAR=${2:-./ecosystem}
SEQ=${3:-./ecosystem_seq}
REPS=${REPS:-5}

if [ -z "$INPUT" ]; then
    echo "Uso: $0 <ficheiro_input> [exe_paralelo] [exe_sequencial]"
    exit 2
fi

# Corre um executável REPS vezes e devolve a mediana do tempo em ms.
mediana() {
    local exe=$1 threads=$2
    for i in $(seq "$REPS"); do
        OMP_NUM_THREADS=$threads "$exe" < "$INPUT" 2>&1 >/dev/null | awk '/^Tempo:/ {print $2}'
    done | sort -g | awk '{v[NR]=$1} END {print v[int((NR+1)/2)]}'
}

t_seq=$(mediana "$SEQ" 1)
t_1=$(mediana "$PAR" 1)
echo "input: $INPUT   repetições: $REPS   sequencial: $t_seq ms"
echo "threads,tempo_ms,speedup_vs_seq,speedup_vs_1thread"
for t in 1 2 4 8 16; do
    tt=$(mediana "$PAR" "$t")
    awk -v t="$t" -v tt="$tt" -v s="$t_seq" -v u="$t_1" \
        'BEGIN {printf "%d,%.2f,%.2f,%.2f\n", t, tt, s/tt, u/tt}'
done
