#!/bin/bash
# Mede tempos (sem I/O, lidos da linha "Tempo: X ms" em stderr) da versão sequencial e da paralela
# com 1, 2, 4, 8 e 16 threads, tendo em conta que as máquinas do laboratório são partilhadas.
#
# Como lidamos com a concorrência de outros utilizadores:
#  - as configurações são corridas intercaladas e por ordem aleatória em cada repetição, para que
#    um período de carga afete todas por igual e não só uma;
#  - antes de cada corrida registamos a carga da máquina (load average), quantos utilizadores
#    estão ligados e quantos processos de outros utilizadores estão a gastar CPU;
#  - no resumo mostramos a mediana (valor típico), o mínimo (melhor caso, máquina mais livre)
#    e o intervalo interquartil (quanto variou por causa da concorrência).
#
# Uso: scripts/medir.sh <ficheiro_input> [exe_paralelo] [exe_sequencial]
# Variáveis: REPS (repetições, por omissão 10), OMP_SCHEDULE (ex. "static" ou "dynamic,4"; fica no CSV)

INPUT=$1
PAR=${2:-./ecosystem}
SEQ=${3:-./ecosystem_seq}
REPS=${REPS:-10}
THREADS="1 2 4 8 16"

if [ -z "$INPUT" ]; then
    echo "Uso: $0 <ficheiro_input> [exe_paralelo] [exe_sequencial]"
    exit 2
fi

mkdir -p resultados
ESCALONAMENTO=$(echo "${OMP_SCHEDULE:-static}" | tr "," "-")   # sem vírgulas, por causa do CSV
CSV="resultados/medicoes_$(hostname)_$(basename "$INPUT" .in)_${ESCALONAMENTO}_$(date +%Y%m%d_%H%M%S).csv"
echo "maquina,hora,escalonamento,repeticao,versao,threads,tempo_ms,carga_1min,utilizadores,processos_alheios" > "$CSV"

# Escreve "carga_1min,utilizadores,processos_alheios" (processos de outros utilizadores com > 50% CPU).
estado_maquina() {
    local carga utilizadores alheios
    carga=$(cut -d' ' -f1 /proc/loadavg)
    utilizadores=$(who | awk '{print $1}' | sort -u | wc -l)
    alheios=$(ps -eo pcpu=,user= | awk -v eu="$USER" '$2 != eu && $1 > 50' | wc -l)
    echo "$carga,$utilizadores,$alheios"
}

# Corre uma vez e acrescenta uma linha ao CSV.
correr() {
    local rep=$1 versao=$2 threads=$3 exe=$4 estado tempo
    estado=$(estado_maquina)
    tempo=$(OMP_NUM_THREADS=$threads "$exe" < "$INPUT" 2>&1 >/dev/null | awk '/^Tempo:/ {print $2}')
    echo "$(hostname),$(date +%H:%M:%S),$ESCALONAMENTO,$rep,$versao,$threads,$tempo,$estado" >> "$CSV"
}

for rep in $(seq "$REPS"); do
    # Ordem aleatória das configurações em cada repetição ("seq" = versão sequencial).
    for conf in $(echo "seq $THREADS" | tr ' ' '\n' | shuf); do
        if [ "$conf" == "seq" ]; then
            correr "$rep" sequencial 1 "$SEQ"
        else
            correr "$rep" paralela "$conf" "$PAR"
        fi
    done
    echo "repetição $rep/$REPS feita"
done

echo
echo "Dados em bruto: $CSV"
scripts/resumir.sh "$CSV"
