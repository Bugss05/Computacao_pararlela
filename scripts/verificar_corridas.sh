#!/bin/bash
# Compila com ThreadSanitizer e corre os testes com várias threads
# para detetar data races (acessos simultâneos à mesma memória sem sincronização).
# Nota: o ThreadSanitizer pode dar falsos positivos com o runtime do OpenMP (libgomp);
# um aviso deve ser analisado, não aceite às cegas.
# Em Windows (MinGW) o ThreadSanitizer não existe: o script avisa e sai sem erro (código 3),
# e a verificação de races fica para a máquina Linux.

if ! echo 'int main(void){return 0;}' | gcc -x c -fsanitize=thread -fopenmp - -o /tmp/teste_tsan 2>/dev/null; then
    echo "AVISO: este gcc não suporta ThreadSanitizer (normal em Windows). Verificação de races SALTADA."
    echo "Corre este script numa máquina Linux antes de entregar."
    exit 3
fi
rm -f /tmp/teste_tsan

gcc -std=c99 -Wall -Wextra -g -O1 -fopenmp -fsanitize=thread ecosystem.c -o ecosystem_tsan || exit 2
TSAN_OPTIONS="halt_on_error=1" tests/correr_testes.sh ./ecosystem_tsan
resultado=$?
rm -f ecosystem_tsan
exit $resultado
