# Gera o executável "ecosystem" (versão paralela, OpenMP) e "ecosystem_seq" (o mesmo código
# compilado sem OpenMP: os pragmas são ignorados e fica a versão sequencial, usada nos speedups).
# "make versoes" gera as versões intermédias (pasta versoes/), só para as medições do relatório.
# Funciona em Linux (make) e em Windows com MSYS2 (mingw32-make).

CC = gcc
# -O3: medido no input200x200, ~17% mais rápido do que -O2, sem mudar o código.
CFLAGS = -std=c99 -O3 -Wall -Wextra

all: ecosystem ecosystem_seq

ecosystem: ecosystem.c
	$(CC) $(CFLAGS) -fopenmp ecosystem.c -o ecosystem

# -Wno-unknown-pragmas: sem -fopenmp o gcc avisaria em cada "#pragma omp" (que é o que queremos ignorar).
ecosystem_seq: ecosystem.c
	$(CC) $(CFLAGS) -Wno-unknown-pragmas ecosystem.c -o ecosystem_seq

# Versões intermédias, para comparar com a final (ver docs/explicacao-codigo.md):
#  regioes   - dois "parallel for" por geração (uma região paralela por fase)
#  critical  - push: cada animal escreve no destino, conflitos resolvidos com "omp critical"
#  faixas    - push sem locks: faixas de linhas pares e depois ímpares
#  intencoes - pull em dois passos: cada animal calcula o destino uma vez, depois cada célula recolhe
VERSOES = versoes/ecosystem_regioes versoes/ecosystem_critical versoes/ecosystem_faixas versoes/ecosystem_intencoes

versoes: $(VERSOES)

versoes/%: versoes/%.c
	$(CC) $(CFLAGS) -fopenmp $< -o $@

clean:
	rm -f ecosystem ecosystem_seq ecosystem.exe ecosystem_seq.exe $(VERSOES) versoes/*.exe

.PHONY: all clean versoes
