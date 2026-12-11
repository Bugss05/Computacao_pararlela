# Configuração das máquinas e das medições. É o ÚNICO sítio a mudar quando soubermos
# em que máquinas vamos correr. Os outros scripts fazem "source" deste ficheiro.
# Cada valor pode ser trocado na linha de comando, ex.: THREADS="1 2 4" scripts/medir.sh input.in

# Números de threads a testar e a medir (o enunciado pede pelo menos 1, 2, 4, 8 e 16).
THREADS=${THREADS:-"1 2 4 8 16"}

# Repetições de cada medição.
REPS=${REPS:-10}

# Máquinas candidatas para medir (nomes para ssh), separadas por espaços.
# Provável: Lab8 do DCC, l801 a l829 sem a l813. Vazio = só a máquina atual.
MAQUINAS=${MAQUINAS:-"$(seq -f 'l%g' 801 829 | grep -v l813 | tr '\n' ' ')"}

# Acima desta carga (load average de 1 min) consideramos a máquina "ocupada" no resumo.
# Por omissão: o número de threads de hardware da máquina atual.
LIMIAR_CARGA=${LIMIAR_CARGA:-$(nproc)}
