/*
 * custo_barreira.c - Micro-medição: quanto custa uma barreira OpenMP nesta máquina?
 *
 * A simulação faz 2 barreiras por geração (e as versões intermédias mais), com 10000 gerações
 * nos testes do professor. Se uma barreira custar dezenas de microssegundos, só as barreiras
 * somam segundos: é isso que explica porque é que mais threads pode ficar mais lento.
 * Uso: OMP_NUM_THREADS=8 ./custo_barreira   (o medir_noite.sh corre-o para cada nº de threads)
 */
#include <stdio.h>
#include <omp.h>

int main(void)
{
    const int n = 50000;            /* número de barreiras a medir */
    double inicio = omp_get_wtime();
    /* Todas as threads passam n vezes pela barreira, sem mais nenhum trabalho. */
    #pragma omp parallel
    {
        for (int i = 0; i < n; i++) {
            /* A barreira é o que estamos a medir. */
            #pragma omp barrier
        }
    }
    double us = (omp_get_wtime() - inicio) / n * 1e6;
    printf("threads=%d custo_barreira_us=%.2f\n", omp_get_max_threads(), us);
    return 0;
}
