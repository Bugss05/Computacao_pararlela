#!/bin/bash
# Compila com ThreadSanitizer e corre os testes com várias threads
# para detetar data races (acessos simultâneos à mesma memória sem sincronização).
# Nota: o ThreadSanitizer pode dar falsos positivos com o runtime do OpenMP (libgomp);
# um aviso deve ser analisado, não aceite às cegas.

gcc -std=c99 -Wall -Wextra -g -O1 -fopenmp -fsanitize=thread ecosystem.c -o ecosystem_tsan || exit 2
TSAN_OPTIONS="halt_on_error=1" tests/correr_testes.sh ./ecosystem_tsan
resultado=$?
rm -f ecosystem_tsan
exit $resultado
