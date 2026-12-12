#!/bin/bash
# Corre TODAS as medições do relatório por ordem de prioridade (se a noite acabar a meio, o mais
# importante já está feito). Uso, na raiz do projeto (com o PC livre, sem mais nada a correr):
#     scripts/medir_noite.sh
# Ensaio rápido (REPS=1, THREADS="1 2", inputs minúsculos; não serve para resultados):
#     ENSAIO=1 scripts/medir_noite.sh
#
# Experiências (por prioridade). As durações vêm de tempos medidos no PC de desenvolvimento
# (Ryzen 7 5800X3D); o script imprime no início a sua própria estimativa (mais grosseira).
#   E0 custo de uma barreira OpenMP (scripts/custo_barreira.c) ................. segundos
#   E1 escalonamento da versão final (static, static,4, dynamic,1, dynamic,4, guided, PARTICAO=adaptativa)
#      nos 4 inputs do professor, threads de config.sh ......................... (REPS_E1=20)
#   E2 escada de versões (seq, regioes, critical, faixas, intencoes, final) nos 4 inputs do
#      professor (a final usa o melhor escalonamento de E1) .................... (REPS_E2=15)
#      (critical: poucas reps/threads e com limite de tempo)
#   E3 afinidade (só se o sistema a suportar; em Windows não) e política de espera active/passive
#   E4 escalabilidade forte (800x800, 1600x1600; final + faixas + intencoes + regioes) e fraca
#      (tests/grandes/, gerados por scripts/gerar_grandes.sh se não existirem) . (REPS_E4=10)
#   E5 curva completa de 1 a 16 threads (final, faixas, regioes) em input200x200 e 800x800 (REPS_E5=15)
#   Ver a duração total prevista no topo de resultados/<pasta>/progresso.log.
#
# Resultados: resultados/noite_<data>/ (um CSV por configuração + progresso.log + medir.log) e o
# resumo único em resultados/resumo_noite.txt. Nunca pára por um erro isolado.

source "$(dirname "$0")/config.sh"
REPS_E1=${REPS_E1:-20}
REPS_E2=${REPS_E2:-15}
REPS_CRITICAL=${REPS_CRITICAL:-3}          # a versão critical é muito lenta: poucas repetições
THREADS_CRITICAL=${THREADS_CRITICAL:-"1 4 8"}
LIMITE_CRITICAL=${LIMITE_CRITICAL:-2400}   # segundos máximos por medição da critical
REPS_E3=${REPS_E3:-$REPS}
REPS_E4=${REPS_E4:-10}
THREADS_E3=${THREADS_E3:-"8 16"}
REPS_E5=${REPS_E5:-15}
# Duração prevista com estes valores (tempos medidos no Ryzen 7 5800X3D, Windows): E1 ~2 h 45,
# E2 ~1 h 50 (com a critical), E3 ~3 min, E4 ~40 min, E5 ~1 h 50; total ~7 h.
THREADS_E5=${THREADS_E5:-"$(seq -s ' ' 1 16)"}   # curva completa: todas as contagens de 1 a 16
VERSOES_E4=${VERSOES_E4:-"faixas intencoes regioes"}   # além da final, nos mundos fortes
VERSOES_E5=${VERSOES_E5:-"faixas regioes"}             # além da final, na curva de 1 a 16 threads

TESTES=tests/casos
GRANDES=tests/grandes
RESUMO=resultados/resumo_noite.txt
ETIQ=noite
if [ -n "$ENSAIO" ]; then
    REPS=1; REPS_E1=1; REPS_E2=1; REPS_CRITICAL=1; REPS_E3=1; REPS_E4=1; REPS_E5=1
    THREADS="1 2"; THREADS_CRITICAL="1 2"; THREADS_E3="1 2"; THREADS_E5="1 2 3"
    INPUTS_E1="$TESTES/input10x10.in"; IN_GRANDE=$TESTES/input10x10.in; IN_PEQUENO=$TESTES/input20x20.in
    INPUTS_E2="$IN_GRANDE $IN_PEQUENO"
    GRANDES=tests/grandes_ensaio; ETIQ=ensaio; RESUMO=resultados/resumo_noite_ensaio.txt
else
    IN_GRANDE=$TESTES/input200x200.in; IN_PEQUENO=$TESTES/input100x100_unbal01.in
    INPUTS_E1="$TESTES/input100x100.in $TESTES/input100x100_unbal01.in $TESTES/input100x100_unbal02.in $TESTES/input200x200.in"
    INPUTS_E2=$INPUTS_E1                   # escada de versões nos 4 inputs do professor
fi
MAXT=$(echo $THREADS | tr ' ' '\n' | sort -n | tail -1)
MODOS=("OMP_SCHEDULE=static" "OMP_SCHEDULE=static,4" "OMP_SCHEDULE=dynamic,1" "OMP_SCHEDULE=dynamic,4" \
       "OMP_SCHEDULE=guided" "PARTICAO=adaptativa")
MELHOR="OMP_SCHEDULE=dynamic,1"            # por omissão; E1 escolhe o melhor pela mediana

DIR=resultados/${ETIQ}_$(date +%Y%m%d_%H%M)
mkdir -p "$DIR"
LOG=$DIR/progresso.log
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" | tee -a "$LOG"; }

# Corre scripts/medir.sh sem parar o script se falhar.
#   med <nome_csv> <input> <exe> <reps> "<threads>" <sem_seq:0|1> [VAR=valor ...]
# LIMITE (segundos) opcional na variável global; limpa as variáveis OMP/PARTICAO herdadas.
LIMITE=0
med() {
    local nome=$1 input=$2 exe=$3 reps=$4 threads=$5 sem=$6; shift 6
    local pre=""; [ "$sem" == 0 ] && sem=""
    [ "$LIMITE" -gt 0 ] && command -v timeout > /dev/null && pre="timeout $LIMITE"
    log "inicio $nome ($(basename "$input"), exe=$(basename "$exe"), reps=$reps, threads=$threads, $*)"
    echo "=== $nome ===" >> "$DIR/medir.log"
    $pre env -u OMP_SCHEDULE -u PARTICAO -u OMP_PROC_BIND -u OMP_PLACES \
        REPS="$reps" THREADS="$threads" CSV_SAIDA="$DIR/$nome.csv" ${sem:+SEM_SEQ=1} "$@" \
        scripts/medir.sh "$input" "$exe" ./ecosystem_seq >> "$DIR/medir.log" 2>&1
    local rc=$?
    [ $rc -ne 0 ] && log "AVISO: $nome terminou com código $rc (continuo)"
    return 0
}

# Mediana do tempo (coluna 7) de um CSV para uma versão ("paralela"|"sequencial") e nº de threads.
mediana_csv() {
    awk -F, -v v="$2" -v t="$3" 'NR > 1 && $5 == v && $6 == t && $7 != "" {print $7}' "$1" | sort -g |
        awk '{a[NR] = $1} END {if (NR) print a[int((NR + 1) / 2)]}'
}

# Nome seguro para ficheiros a partir de "OMP_SCHEDULE=static,4".
etiqueta() { echo "$1" | sed 's/OMP_SCHEDULE=//; s/PARTICAO=/part_/; s/,/-/g'; }

# Há executável (em Windows o gcc acrescenta .exe, o teste -x do bash trata disso)?
existe() { [ -x "$1" ] || [ -x "$1.exe" ]; }

if ! existe ./ecosystem || ! existe ./ecosystem_seq; then
    log "ERRO: faltam ./ecosystem e/ou ./ecosystem_seq (corre make). A sair."; exit 1
fi

# ---------------------------------------------------------------- estimativa do tempo total
# Mede UMA vez a sequencial em cada input (~1 min no total) e estima o resto com uma regra simples:
# tempo com t threads ~ T1 / min(t, 5) (os dados reais dirão o contrário, é só para planear).
log "a medir uma vez a sequencial em cada input para estimar a duração..."
seq1() { ./ecosystem_seq < "$1" 2>&1 >/dev/null | awk '/^Tempo:/ {printf "%.1f", $2 / 1000}'; }
SOMA=0
for f in $INPUTS_E1; do
    t=$(seq1 "$f"); log "  sequencial $(basename "$f"): ${t} s"
    SOMA=$(awk -v a="$SOMA" -v b="${t:-0}" 'BEGIN {print a + b}')
done
T_GRANDE=$(seq1 "$IN_GRANDE"); T_PEQ=$(seq1 "$IN_PEQUENO")
FATOR=$(echo $THREADS | tr ' ' '\n' | awk '{s += 1 / ($1 > 5 ? 5 : $1)} END {print s}')   # soma de 1/speedup
FATOR3=$(echo $THREADS_E3 | tr ' ' '\n' | awk '{s += 1 / ($1 > 5 ? 5 : $1)} END {print s}')
FATORC=$(echo $THREADS_CRITICAL | tr ' ' '\n' | awk '{s += 1 / ($1 > 5 ? 5 : $1)} END {print s}')
# Custo por célula-geração, a partir do input grande: tempo / (células x gerações).
CUSTO=$(awk -v t="$T_GRANDE" -v f="$IN_GRANDE" 'BEGIN {getline l < f; split(l, p, " "); print t / (p[5] * p[6] * p[4])}')
E1=$(awk -v r=$REPS_E1 -v s=$SOMA -v f=$FATOR -v n=${#MODOS[@]} 'BEGIN {printf "%d", r * s * (n * f + 1)}')
E2=$(awk -v r=$REPS_E2 -v s=$SOMA -v f=$FATOR -v c=$REPS_CRITICAL -v fc=$FATORC \
     'BEGIN {printf "%d", r * s * (4 * f + 1) + c * s * 10 * fc}')
FATOR5=$(echo $THREADS_E5 | tr ' ' '\n' | awk '{s += 1 / ($1 > 5 ? 5 : $1)} END {print s}')
E3=$(awk -v r=$REPS_E3 -v a=$T_GRANDE -v f=$FATOR3 'BEGIN {printf "%d", r * a * f * 4}')
E4=$(awk -v r=$REPS_E4 -v c=$CUSTO -v f=$FATOR 'BEGIN {
    forte = c * (640000 * 600 + 2560000 * 150); fraca = c * 1000 * (160000 + 320000 + 640000 + 1280000 + 2560000)
    printf "%d", r * (forte * (3.5 * f + 1) + fraca / 3) + 2 * (forte + fraca)}')   # 3.5: final + 3 versões
E5=$(awk -v r=$REPS_E5 -v a=$T_GRANDE -v c=$CUSTO -v f=$FATOR5 'BEGIN {printf "%d", r * (a + c * 640000 * 600) * f * 2.5}')
TOTAL=$((E1 + E2 + E3 + E4 + E5))
log "ESTIMATIVA (s): E1=$E1 E2=$E2 E3=$E3 E4=$E4 E5=$E5  TOTAL=$TOTAL (~$((TOTAL / 60)) min, ~$((TOTAL / 3600)) h)"
[ "$TOTAL" -gt 28800 ] && log "AVISO: acima de 8 h; baixa REPS_E1/REPS_E2/REPS_E4 na linha de comando."
{ scripts/hardware.sh; echo; date; } > "$DIR/hardware.txt" 2>&1

# ---------------------------------------------------------------- E0: custo de uma barreira
# Segundos. Explica porque é que as versões com mais barreiras por geração escalam pior.
log "===== E0: custo de uma barreira OpenMP ====="
if gcc -std=c99 -O2 -fopenmp scripts/custo_barreira.c -o "$DIR/custo_barreira" 2>> "$DIR/medir.log"; then
    for t in $THREADS; do
        for r in 1 2 3; do OMP_NUM_THREADS=$t "$DIR/custo_barreira"; done
    done | tee "$DIR/E0_custo_barreira.txt" >> "$LOG"
else
    log "AVISO: nao consegui compilar scripts/custo_barreira.c"
fi

# ---------------------------------------------------------------- E1: escalonamento da final
log "===== E1: escalonamento da versao final ====="
for input in $INPUTS_E1; do
    nome=$(basename "$input" .in); primeiro=1
    for modo in "${MODOS[@]}"; do
        sem=1; [ $primeiro == 1 ] && sem=0       # a sequencial só se mede no 1.º modo de cada input
        primeiro=0
        med "E1_${nome}_$(etiqueta "$modo")" "$input" ./ecosystem "$REPS_E1" "$THREADS" "$sem" "$modo"
    done
done

# Melhor modo (menor mediana com o máximo de threads) no input grande, para E2 a E4.
melhor=""; melhor_t=""
for modo in "${MODOS[@]}"; do
    csv="$DIR/E1_$(basename "$IN_GRANDE" .in)_$(etiqueta "$modo").csv"
    [ -f "$csv" ] || continue
    t=$(mediana_csv "$csv" paralela "$MAXT")
    [ -n "$t" ] || continue
    if [ -z "$melhor_t" ] || awk -v a="$t" -v b="$melhor_t" 'BEGIN {exit !(a < b)}'; then melhor=$modo; melhor_t=$t; fi
done
[ -n "$melhor" ] && MELHOR=$melhor
log "melhor modo em $(basename "$IN_GRANDE") com $MAXT threads: $MELHOR (mediana ${melhor_t:-?} ms)"

# ---------------------------------------------------------------- E2: escada de versões
log "===== E2: escada de versoes ====="
for input in $INPUTS_E2; do
    nome=$(basename "$input" .in)
    med "E2_${nome}_0seq" "$input" ./ecosystem_seq "$REPS_E2" 1 1
    for v in regioes critical faixas intencoes; do
        exe=versoes/ecosystem_$v
        if ! existe "$exe"; then log "AVISO: $exe nao existe (mingw32-make versoes); salto"; continue; fi
        if [ $v == critical ]; then
            LIMITE=$LIMITE_CRITICAL
            med "E2_${nome}_$v" "$input" "$exe" "$REPS_CRITICAL" "$THREADS_CRITICAL" 1 "$MELHOR"
            LIMITE=0
        else
            med "E2_${nome}_$v" "$input" "$exe" "$REPS_E2" "$THREADS" 1 "$MELHOR"
        fi
    done
    med "E2_${nome}_final" "$input" ./ecosystem "$REPS_E2" "$THREADS" 1 "$MELHOR"
done

# ---------------------------------------------------------------- E3: afinidade
log "===== E3: afinidade e politica de espera ====="
# O libgomp em Windows não suporta afinidade (escreve "Affinity not supported"): aí saltamos.
if OMP_PROC_BIND=close OMP_PLACES=cores ./ecosystem < "$TESTES/input5x5.in" 2>&1 >/dev/null | grep -q "Affinity not supported"; then
    log "AVISO: afinidade nao suportada neste sistema (normal em Windows); salto OMP_PROC_BIND/OMP_PLACES"
else
    for bind in close spread; do
        for places in cores threads; do
            med "E3_$(basename "$IN_GRANDE" .in)_${bind}_${places}" "$IN_GRANDE" ./ecosystem "$REPS_E3" "$THREADS_E3" 1 \
                "$MELHOR" "OMP_PROC_BIND=$bind" "OMP_PLACES=$places"
        done
    done
fi
# Política de espera: nas barreiras as threads esperam a "girar" (active) ou adormecem (passive).
for politica in active passive; do
    med "E3_$(basename "$IN_GRANDE" .in)_espera_${politica}" "$IN_GRANDE" ./ecosystem "$REPS_E3" "$THREADS_E3" 1 \
        "$MELHOR" "OMP_WAIT_POLICY=$politica"
done

# ---------------------------------------------------------------- E4: escalabilidade forte e fraca
log "===== E4: escalabilidade forte e fraca ====="
log "a gerar os mundos grandes e os outputs esperados (tests/grandes)..."
bash scripts/gerar_grandes.sh >> "$DIR/medir.log" 2>&1 || log "AVISO: gerar_grandes.sh falhou"
for input in "$GRANDES"/forte_*.in; do
    [ -f "$input" ] || { log "AVISO: nao ha mundos fortes em $GRANDES"; break; }
    med "E4_$(basename "$input" .in)" "$input" ./ecosystem "$REPS_E4" "$THREADS" 0 "$MELHOR"
    # As outras versões no mesmo mundo grande: com muito trabalho por geração as barreiras pesam
    # pouco, por isso aqui vê-se se a "faixas" (menos trabalho, mais barreiras) passa à frente.
    for v in $VERSOES_E4; do
        existe "versoes/ecosystem_$v" || continue
        med "E4_$(basename "$input" .in)_$v" "$input" "versoes/ecosystem_$v" "$REPS_E4" "$THREADS" 1 "$MELHOR"
    done
done
# Fraca: o mundo cresce com as threads (fraca_01t com 1 thread, fraca_02t com 2, ...).
for t in $THREADS; do
    input=$GRANDES/fraca_$(printf '%02d' "$t")t.in
    [ -f "$input" ] || { log "AVISO: $input nao existe (sem mundo fraco para $t threads); salto"; continue; }
    med "E4_fraca_$(printf '%02d' "$t")t" "$input" ./ecosystem "$REPS_E4" "$t" 1 "$MELHOR"
done

# ---------------------------------------------------------------- E5: curva de 1 a 16 threads
# Todas as contagens de threads, para o gráfico de speedup mostrar onde acabam os cores físicos
# (a partir daí há 2 threads por core, SMT) e onde o custo das barreiras passa a dominar.
log "===== E5: curva completa de threads ====="
E5_INPUTS="$IN_GRANDE"; [ -f "$GRANDES/forte_800x800.in" ] && E5_INPUTS="$E5_INPUTS $GRANDES/forte_800x800.in"
for input in $E5_INPUTS; do
    nome=$(basename "$input" .in)
    # sem sequencial: já foi medida em E2 (input do professor) e em E4 (mundo forte)
    med "E5_${nome}_final" "$input" ./ecosystem "$REPS_E5" "$THREADS_E5" 1 "$MELHOR"
    for v in $VERSOES_E5; do
        existe "versoes/ecosystem_$v" || continue
        med "E5_${nome}_$v" "$input" "versoes/ecosystem_$v" "$REPS_E5" "$THREADS_E5" 1 "$MELHOR"
    done
done

# ---------------------------------------------------------------- resumo único
log "===== resumo ====="
{
    echo "Resumo das medicoes ($DIR), gerado em $(date)"
    echo "Melhor escalonamento escolhido: $MELHOR"
    echo "Nota: em E1 a sequencial so esta no 1.o modo de cada input (speedup_vs_seq '-' nos outros: usar a sequencial desse input)."
    echo; cat "$DIR/hardware.txt"
    for csv in "$DIR"/*.csv; do
        [ -f "$csv" ] || continue
        echo; echo "######## $(basename "$csv" .csv)"
        scripts/resumir.sh "$csv" 2>&1
    done
    echo; echo "######## E2: escada de versoes (speedup vs sequencial do mesmo input)"
    for input in $INPUTS_E2; do
        nome=$(basename "$input" .in); s=$(mediana_csv "$DIR/E2_${nome}_0seq.csv" paralela 1)
        echo "-- $nome (sequencial: ${s:-?} ms)"
        echo "versao,threads,mediana_ms,speedup_vs_seq"
        for csv in "$DIR"/E2_${nome}_*.csv; do
            [ -f "$csv" ] || continue
            v=$(basename "$csv" .csv); v=${v#E2_${nome}_}; [ $v == 0seq ] && continue
            for t in $(awk -F, 'NR > 1 {print $6}' "$csv" | sort -un); do
                m=$(mediana_csv "$csv" paralela "$t")
                [ -n "$m" ] && awk -v v="$v" -v t="$t" -v m="$m" -v s="${s:-0}" \
                    'BEGIN {printf "%s,%d,%s,%s\n", v, t, m, (s > 0 ? sprintf("%.2f", s / m) : "-")}'
            done
        done
    done
    echo; echo "######## E4: escalabilidade fraca (eficiencia = T(1 thread) / T(N threads), mundo proporcional)"
    base=$(mediana_csv "$DIR/E4_fraca_01t.csv" paralela 1)
    echo "threads,mediana_ms,eficiencia"
    for t in $THREADS; do
        m=$(mediana_csv "$DIR/E4_fraca_$(printf '%02d' "$t")t.csv" paralela "$t")
        [ -n "$m" ] && [ -n "$base" ] && awk -v t="$t" -v m="$m" -v b="$base" 'BEGIN {printf "%d,%s,%.2f\n", t, m, (m > 0 ? b / m : 0)}'
    done
    echo; echo "######## correcao: corridas com output errado (coluna correto = 0)"
    grep -c ',0$' "$DIR"/*.csv | grep -v ':0$' || echo "nenhuma"
} > "$RESUMO" 2>&1
log "FIM. Resumo em $RESUMO; dados em $DIR"
