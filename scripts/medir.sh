#!/bin/bash
# Mede tempos (sem I/O, lidos da linha "Tempo: X ms" em stderr) da versão sequencial e da paralela
# para cada número de threads de scripts/config.sh, tendo em conta que as máquinas são partilhadas.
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
# Configuração (THREADS, REPS, ...) em scripts/config.sh. OMP_SCHEDULE (ex. "dynamic,4") fica no CSV.
# Variáveis opcionais: SEM_SEQ=1 (não mede a sequencial), PARTICAO, OMP_PROC_BIND, OMP_PLACES (ficam no
# CSV), CSV_SAIDA (nome do CSV a usar).
# Se existir <input>.out, cada corrida é comparada com ele (coluna "correto", 1/0), fora do tempo medido.

INPUT=$1
PAR=${2:-./ecosystem}
SEQ=${3:-./ecosystem_seq}
source "$(dirname "$0")/config.sh"

if [ -z "$INPUT" ]; then
    echo "Uso: $0 <ficheiro_input> [exe_paralelo] [exe_sequencial]"
    exit 2
fi

mkdir -p resultados
ESCALONAMENTO=$(echo "${OMP_SCHEDULE:-static}" | tr "," "-")   # sem vírgulas, por causa do CSV
CSV=${CSV_SAIDA:-"resultados/medicoes_$(hostname)_$(basename "$INPUT" .in)_${ESCALONAMENTO}_$(date +%Y%m%d_%H%M%S).csv"}
scripts/hardware.sh > "${CSV%.csv}_hardware.txt"   # guarda o hardware ao lado dos dados
echo "maquina,hora,escalonamento,repeticao,versao,threads,tempo_ms,carga_1min,utilizadores,processos_alheios,particao,proc_bind,places,executavel,correto" > "$CSV"
ESPERADO="${INPUT%.in}.out"

# Escreve "carga_1min,utilizadores,processos_alheios" (processos de outros utilizadores com > 50% CPU).
estado_maquina() {
    local carga utilizadores alheios
    # Em Windows estes comandos não existem ou dão outro formato: fica 0 (as medições finais são em Linux).
    carga=$(cut -d' ' -f1 /proc/loadavg 2>/dev/null || echo 0)
    utilizadores=$( (who 2>/dev/null || true) | awk '{print $1}' | sort -u | wc -l)
    alheios=$( (ps -eo pcpu=,user= 2>/dev/null || true) | awk -v eu="$USER" '$2 != eu && $1 > 50' | wc -l)
    echo "$carga,$utilizadores,$alheios"
}

# Corre uma vez e acrescenta uma linha ao CSV. O tempo vem da linha "Tempo:" do próprio programa
# (não inclui I/O); a comparação do output com o esperado é feita depois, fora desse tempo.
correr() {
    local rep=$1 versao=$2 threads=$3 exe=$4 estado tempo correto="-"
    local saida erros
    saida=$(mktemp) ; erros=$(mktemp)
    estado=$(estado_maquina)
    OMP_NUM_THREADS=$threads "$exe" < "$INPUT" > "$saida" 2> "$erros"
    tempo=$(awk '/^Tempo:/ {print $2}' "$erros")
    if [ -f "$ESPERADO" ]; then   # tr -d '\r': os .out do professor têm CRLF
        if cmp -s <(tr -d '\r' < "$saida") <(tr -d '\r' < "$ESPERADO"); then correto=1; else correto=0; fi
    fi
    rm -f "$saida" "$erros"
    echo "$(hostname),$(date +%H:%M:%S),$ESCALONAMENTO,$rep,$versao,$threads,$tempo,$estado,${PARTICAO:--},${OMP_PROC_BIND:--},${OMP_PLACES:--},$(basename "$exe"),$correto" >> "$CSV"
}

# Lista de configurações: "seq" (a não ser que SEM_SEQ=1) e cada nº de threads.
CONFS="$THREADS"
[ -z "$SEM_SEQ" ] && CONFS="seq $THREADS"

for rep in $(seq "$REPS"); do
    # Ordem aleatória das configurações em cada repetição ("seq" = versão sequencial).
    for conf in $(echo "$CONFS" | tr ' ' '\n' | shuf); do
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
