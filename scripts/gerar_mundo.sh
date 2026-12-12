#!/bin/bash
# Gera um mundo aleatório válido no stdout (formato do enunciado), reprodutível com a semente.
# Uso: scripts/gerar_mundo.sh <R> <C> <N_GEN> <densidade_%> <semente>
# A densidade é a percentagem de células ocupadas; dividida em 5/7 coelhos, 1/7 rochas, 1/7 raposas.
# Cabeçalho: GEN_PROC_COELHOS GEN_PROC_RAPOSAS GEN_COMIDA_RAPOSAS N_GEN R C N_OBJETOS (como no input200x200).

if [ $# -ne 5 ]; then
    echo "Uso: $0 <R> <C> <N_GEN> <densidade_%> <semente>" >&2
    exit 2
fi

awk -v R="$1" -v C="$2" -v G="$3" -v D="$4" -v S="$5" 'BEGIN {
    srand(S)
    n = int(R * C * D / 100)             # número total de objetos
    if (n > R * C) n = R * C
    rochas = int(n / 7); raposas = int(n / 7); coelhos = n - rochas - raposas
    print "3 20 10 " G " " R " " C " " n
    # Sorteia posições até ter n diferentes (rejeição; ok com densidades baixas).
    for (i = 0; i < n; i++) {
        do { l = int(rand() * R); c = int(rand() * C); k = l * C + c } while (k in usada)
        usada[k] = 1
        tipo = (i < rochas) ? "ROCK" : (i < rochas + coelhos ? "RABBIT" : "FOX")
        print tipo, l, c
    }
}'
