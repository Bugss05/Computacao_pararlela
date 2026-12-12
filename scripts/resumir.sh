#!/bin/bash
# Resume um CSV de scripts/medir.sh: por configuração, mediana, mínimo e intervalo interquartil
# do tempo, speedups (razões de medianas) e a carga média da máquina durante as corridas.
# Uso: scripts/resumir.sh <ficheiro.csv>

CSV=$1

# Para uma versão e nº de threads, escreve "mediana minimo q1 q3 carga_media".
estatisticas() {
    awk -F, -v v="$1" -v t="$2" 'NR > 1 && $5 == v && $6 == t {print $7, $8}' "$CSV" | sort -g |
    awk '{tempo[NR] = $1; carga += $2}
         END {n = NR; if (n == 0) exit; printf "%s %s %s %s %.2f\n", tempo[int((n + 1) / 2)], tempo[1],
              tempo[int((n + 3) / 4)], tempo[int((3 * n + 3) / 4)], carga / n}'
}

read -r seq_med _ <<< "$(estatisticas sequencial 1)"
read -r um_med _ <<< "$(estatisticas paralela 1)"

echo "versao,threads,mediana_ms,minimo_ms,q1_ms,q3_ms,speedup_vs_seq,speedup_vs_1thread,carga_media"
[ -n "$seq_med" ] && echo "sequencial,1,$(estatisticas sequencial 1 | awk -v s="$seq_med" '{printf "%s,%s,%s,%s,1.00,-,%s", $1, $2, $3, $4, $5}')"
source "$(dirname "$0")/config.sh"
# Os números de threads vêm do próprio CSV (podem ser diferentes da config atual).
for t in $(awk -F, 'NR > 1 && $5 == "paralela" {print $6}' "$CSV" | sort -un); do
    estatisticas paralela "$t" | awk -v t="$t" -v s="$seq_med" -v u="$um_med" \
        '{printf "paralela,%d,%s,%s,%s,%s,%s,%.2f,%s\n", t, $1, $2, $3, $4, (s > 0 ? sprintf("%.2f", s / $1) : "-"), u / $1, $5}'
done

# Quantas corridas apanharam a máquina ocupada (carga acima de LIMIAR_CARGA ou processos alheios).
awk -F, -v l="$LIMIAR_CARGA" 'NR > 1 {n++; if ($8 > l || $10 > 0) o++}
    END {printf "\ncorridas com a maquina ocupada (carga > %s ou processos alheios): %d de %d\n", l, o, n}' "$CSV"

# Corridas cujo output não coincide com o esperado (coluna "correto" = 0; "-" = sem ficheiro .out).
awk -F, 'NR > 1 && $15 != "" {if ($15 == 0) m++; if ($15 != "-") v++}
    END {printf "corridas verificadas: %d, com output ERRADO: %d\n", v, m}' "$CSV"
