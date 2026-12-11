# Técnicas das aulas (slides de Computação Paralela 2026/27, FCUP)

Fonte: PDFs em `D:\aulas\Mestrado\Paralelismo\projeto2` (lidos em 11 Dez 2026). Nº = página/slide do PDF.
Regra para o código: usar apenas estas técnicas, de forma simples e explicável na oral.

## Usar no trabalho

| Técnica | Slides | Quando usar no trabalho |
|---|---|---|
| `#pragma omp parallel for` (work-sharing de um ciclo for canónico, sem break/return) | openmp 22–26, 46–47 | Ciclo sobre as linhas/células de cada subgeração (coelhos, depois raposas). |
| Barreira implícita no fim de `omp for` | openmp 23, 24 | Separa subgeração dos coelhos da das raposas e as gerações; não precisa de barrier explícita. |
| Remover dependências com cópia do array (anti-dependência → `a2[]`) | openmp 73–79 (sobretudo 79) | Justifica o double buffer: lê do buffer antigo, escreve no novo, sem dependências entre iterações. |
| Ciclos sem loop-carried dependencies são diretamente paralelizáveis | openmp 73, 76 | Formulação "pull": cada célula destino decide sozinha a partir dos vizinhos → sem locks. Paralelizar o ciclo exterior (linhas). |
| `schedule(static / static,C / dynamic,C / guided,C)` | openmp 31–33 | Comparar balanceamento: custo por linha não é constante (depende de quantos animais). |
| `schedule(runtime)` + `OMP_SCHEDULE` | openmp 32, 66 | Testar os vários schedules sem recompilar (bom para o script de medições). |
| `OMP_NUM_THREADS` / `omp_set_num_threads` | openmp 10, 13, 66 | Correr com 1, 2, 4, 8, 16 workers. |
| `omp_get_wtime()` | openmp 12 | Medir tempos. |
| `private` / `shared` / `default(none)` | openmp 15–17, 67–69 | Variáveis locais dentro do ciclo; `default(none)` opcional para mostrar rigor. |
| `reduction(+: x)` | openmp 19–21, 81 | Se for preciso contar animais (ex. verificação/estatísticas). Preferir a critical/atomic. |
| `#ifdef _OPENMP` | openmp 9 | Permite compilar a versão sequencial com o mesmo código (opcional). |
| Foster: partição, comunicação, aglomeração, mapeamento | foundations 39–52 | Estrutura do relatório: decomposição de domínio (grelha), comunicação local (vizinhos N/E/S/W, como Jacobi), aglomeração em linhas, mapeamento via schedule. |
| Decomposição de domínio / SPMD / data parallelism | foundations 41–42, 61; processes "Data Parallelism" | Nome do paradigma usado. |
| Granularidade e load balancing estático vs dinâmico | foundations 48–52 | Justificar o chunk e o schedule escolhido. |
| Speedup, eficiência | metrics 5–8 | Tabela/gráfico do relatório (1 a 16 workers). |
| Lei de Amdahl | metrics 9–14 | Estimar o limite com a fração sequencial (leitura/escrita, troca de buffers). |
| Métrica de Karp-Flatt (e experimental) | metrics 21–28 | Explicar porque a eficiência cai: e constante = pouco paralelismo; e a crescer = custo de sincronização. |
| Escalabilidade / eficiência vs tamanho do problema | metrics 29+ | Comparar grelhas pequenas vs grandes. |

## Existe mas evitar (e porquê)

| Técnica | Slides | Porquê evitar |
|---|---|---|
| `critical`, `atomic`, `omp_lock_t` | openmp 52–65 | Só necessários na formulação "push"; slide 56 avisa que critical pode serializar. "Pull" não precisa. |
| Pthreads (mutex, condition variables, task queue) | pthreads (todo) | Permitido, mas sem barreira pronta nos slides; dá muito mais código para o mesmo resultado. |
| `sections`, `threadprivate`, `nowait` | openmp 29–45, 59–61 | Não se aplicam; `nowait` entre subgerações seria um erro (raposas leem coelhos já movidos). |
| Processos/shm/semáforos, MPI, MPI+OpenMP | processes, mpi, mpi_openmp | Fora do âmbito (memória partilhada com threads). |
