#!/bin/bash
# Teste rápido em Linux (cerca de 5 minutos): compara a versão final (pull) com a faixas (push sem
# locks) no input200x200, e confirma que as duas dão o output certo.
# Uso (na raiz do projeto): scripts/teste_rapido_linux.sh
# Resultado: resultados/linux_rapido_<maquina>_<data>/resumo.txt (o resto da pasta são os detalhes).

REPS=${REPS:-3}
THREADS=${THREADS:-"1 2 4 8 16"}
ENTRADA=tests/casos/input200x200.in
DIR="resultados/linux_rapido_$(hostname)_$(date +%Y%m%d_%H%M)"
mkdir -p "$DIR"
RESUMO="$DIR/resumo.txt"

# Mediana de uma lista de números (um por linha).
mediana() { sort -n | awk '{v[NR]=$1} END {print (NR%2) ? v[(NR+1)/2] : (v[NR/2]+v[NR/2+1])/2}'; }

# Tempo (ms) de uma corrida: o programa escreve "Tempo: <ms> ms" em stderr.
tempo() { OMP_NUM_THREADS=$2 OMP_SCHEDULE=guided "$1" < "$ENTRADA" 2>&1 >/dev/null | awk '/^Tempo:/ {print $2}'; }

echo "== 1. Hardware" | tee "$RESUMO"
scripts/hardware.sh | tee -a "$RESUMO"

echo "== 2. Compilação (não pode haver avisos)" | tee -a "$RESUMO"
make clean > /dev/null 2>&1
{ make && make versoes
  # A faixas sem OpenMP: é o sequencial "push", a referência justa para o speedup da faixas.
  gcc -std=c99 -O3 -Wall -Wextra -Wno-unknown-pragmas versoes/ecosystem_faixas.c -o "$DIR/faixas_seq"
} > "$DIR/make.log" 2>&1
if grep -qi "warning\|error" "$DIR/make.log"; then echo "AVISOS OU ERROS: ver $DIR/make.log" | tee -a "$RESUMO"
else echo "sem avisos" | tee -a "$RESUMO"; fi

echo "== 3. Testes (8 casos x threads de scripts/config.sh)" | tee -a "$RESUMO"
for exe in ./ecosystem versoes/ecosystem_faixas "$DIR/faixas_seq"; do
    tests/correr_testes.sh "$exe" > "$DIR/testes_$(basename "$exe").log" 2>&1
    echo "$exe: $(tail -1 "$DIR/testes_$(basename "$exe").log")" | tee -a "$RESUMO"
done

echo "== 4. Custo de uma barreira OpenMP (us)" | tee -a "$RESUMO"
gcc -std=c99 -O2 -fopenmp scripts/custo_barreira.c -o "$DIR/custo_barreira"
for t in $THREADS; do OMP_NUM_THREADS=$t "$DIR/custo_barreira"; done | tee -a "$RESUMO"

echo "== 5. Tempos no input200x200 (mediana de $REPS, ms, OMP_SCHEDULE=guided)" | tee -a "$RESUMO"
for exe in ./ecosystem_seq "$DIR/faixas_seq"; do
    t=$(for r in $(seq $REPS); do tempo "$exe" 1; done | mediana)
    echo "sequencial $(basename "$exe"): $t" | tee -a "$RESUMO"
done
printf "%-8s %10s %10s\n" threads final faixas | tee -a "$RESUMO"
for p in $THREADS; do
    f=$(for r in $(seq $REPS); do tempo ./ecosystem "$p"; done | mediana)
    s=$(for r in $(seq $REPS); do tempo versoes/ecosystem_faixas "$p"; done | mediana)
    printf "%-8s %10s %10s\n" "$p" "$f" "$s" | tee -a "$RESUMO"
done

echo "== Fim. Resumo em $RESUMO" | tee -a "$RESUMO"
