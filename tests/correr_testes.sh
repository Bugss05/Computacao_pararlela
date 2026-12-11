#!/bin/bash
# Corre todos os casos de teste (tests/casos/*.in) e compara o output
# com o esperado (*.out), para cada número de threads de scripts/config.sh.
# Uso: tests/correr_testes.sh [executavel]   (por omissão ./ecosystem)

EXE=${1:-./ecosystem}
source "$(dirname "$0")/../scripts/config.sh"
falhas=0
total=0

if [ ! -x "$EXE" ]; then
    echo "Executável '$EXE' não existe. Corre 'make' primeiro."
    exit 2
fi

for entrada in tests/casos/*.in; do
    esperado="${entrada%.in}.out"
    [ -f "$esperado" ] || continue
    for t in $THREADS; do
        total=$((total + 1))
        obtido=$(OMP_NUM_THREADS=$t "$EXE" < "$entrada" 2>/dev/null)
        if [ "$obtido" == "$(cat "$esperado")" ]; then
            echo "OK     $(basename "$entrada") ($t threads)"
        else
            echo "FALHOU $(basename "$entrada") ($t threads)"
            diff <(echo "$obtido") "$esperado" | head -10
            falhas=$((falhas + 1))
        fi
    done
done

echo "----"
echo "$((total - falhas))/$total testes passaram."
[ "$falhas" -eq 0 ]
