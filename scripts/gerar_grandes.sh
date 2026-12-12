#!/bin/bash
# Gera os mundos grandes em tests/grandes/ (escalabilidade forte e fraca) e o output esperado
# de cada um com ./ecosystem_seq. Não refaz o que já existe. Demora uns minutos (corre a sequencial).
# Tamanhos pensados para ~10-20 s sequenciais (estimativa a partir do input200x200: ~1,6 ms/geração
# por 40000 células). Densidade 3,5% como no input200x200.
# Uso: scripts/gerar_grandes.sh   (ENSAIO=1 gera só mundos minúsculos em tests/grandes_ensaio/)

DIR=tests/grandes
G_FORTE_800=${G_FORTE_800:-600}      # 800x800: ~15 s
G_FORTE_1600=${G_FORTE_1600:-150}    # 1600x1600: ~15 s
G_FRACA=${G_FRACA:-1000}             # fraca: 400x400 ~6 s; cresce linearmente com o nº de threads

if [ -n "$ENSAIO" ]; then
    DIR=tests/grandes_ensaio; G_FORTE_800=5; G_FORTE_1600=3; G_FRACA=5
    ESC=(forte_20x20 forte_40x40 fraca_01t fraca_02t)
fi
mkdir -p "$DIR"

# gerar <nome> <R> <C> <N_GEN> <semente>
gerar() {
    local f="$DIR/$1.in"
    if [ ! -f "$f" ]; then
        scripts/gerar_mundo.sh "$2" "$3" "$4" 3.5 "$5" > "$f"
        echo "$(date +%H:%M:%S) gerado $f"
    fi
    if [ ! -f "${f%.in}.out" ]; then
        ./ecosystem_seq < "$f" 2>/dev/null > "${f%.in}.out"
        echo "$(date +%H:%M:%S) output esperado ${f%.in}.out"
    fi
}

if [ -n "$ENSAIO" ]; then
    gerar forte_20x20 20 20 "$G_FORTE_800" 1
    gerar forte_40x40 40 40 "$G_FORTE_1600" 2
    gerar fraca_01t 10 10 "$G_FRACA" 3
    gerar fraca_02t 10 20 "$G_FRACA" 4
    exit 0
fi

gerar forte_800x800   800  800  "$G_FORTE_800"  1
gerar forte_1600x1600 1600 1600 "$G_FORTE_1600" 2
# Fraca: trabalho por thread constante (o nº de células cresce com as threads).
gerar fraca_01t  400  400  "$G_FRACA" 11
gerar fraca_02t  400  800  "$G_FRACA" 12
gerar fraca_04t  800  800  "$G_FRACA" 13
gerar fraca_08t  800  1600 "$G_FRACA" 14
gerar fraca_16t  1600 1600 "$G_FRACA" 15
