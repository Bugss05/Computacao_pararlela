# Projeto: Simulação de Ecossistema (Computação Paralela)

Trabalho universitário. O enunciado completo está em `docs/enunciado.md`.
O guia do trabalho e as decisões tomadas estão em `docs/explicacao-e-decisoes.md`.
A pesquisa de técnicas de projetos parecidos (e os erros a evitar) está em `docs/pesquisa-tecnicas.md`.

## Regra n.º 1: código simples e explicável

O professor lê o código e o grupo tem de o explicar oralmente. Por isso:

- C99 simples, num só ficheiro `ecosystem.c` (ou poucos ficheiros, se ficar mais legível).
- Funções curtas (idealmente < 40 linhas), com nomes claros e um comentário a dizer o que fazem.
- Nada de macros complicadas, ponteiros para funções, truques de bits, otimizações "espertas",
  bibliotecas externas ou estruturas de dados que não sejam precisas.
- Não inventar regras nem funcionalidades que não estão no enunciado. Em caso de dúvida,
  o exemplo do enunciado e os ficheiros de teste mandam.
- Só usar técnicas de paralelismo dadas nas aulas teóricas (ver `docs/tecnicas-das-aulas.md`
  quando existir). Se uma técnica não estiver lá, perguntar antes de a usar.
- Cada `#pragma omp` (ou primitiva de sincronização) tem um comentário de uma linha a explicar
  porque está ali e porque é seguro.

## Desenho decidido (ver "Decisões tomadas" em `docs/explicacao-e-decisoes.md`)

- C + **OpenMP** (obrigatório). Array 1D de `Cell` com **dois buffers** (atual e próxima).
- Formulação **pull** sem locks: cada célula da próxima geração decide quem fica nela, lendo só
  a geração atual.
- Uma só região `parallel` para toda a simulação (as threads são criadas uma vez). Em cada fase
  (coelhos, depois raposas) as linhas repartem-se com um `omp for` órfão `schedule(runtime)`
  (escalonamento por `OMP_SCHEDULE`) ou, com `PARTICAO=adaptativa`, por uma partição própria pelo
  custo das linhas. `nowait` só seguido de `omp barrier` explícita (serve para medir o tempo de
  trabalho de cada thread sem contar a espera). Slides: openmp p.23, 29-30, 51 e 70.
- A versão **push com locks/`critical`** só se faz como experiência de speedup, num ficheiro à
  parte e depois de a versão final estar correta e medida. Nunca entra na versão final.

## Convenções técnicas

- Executável: `ecosystem`, gerado por `make` (Makefile na raiz).
- Lê o input de `stdin`, escreve o estado final em `stdout`, no mesmo formato do input.
- O tempo de execução (sem I/O) é escrito em `stderr` numa linha exatamente assim:
  `Tempo: <milissegundos> ms` (é o que `scripts/medir.sh` procura).
- Número de workers: variável de ambiente `OMP_NUM_THREADS` (não é argumento do programa).
- A versão paralela tem de dar **exatamente** o mesmo output que a sequencial, para qualquer
  número de threads.
- Compilar sempre com `-Wall -Wextra` sem avisos.
- O desenvolvimento pode ser em Windows (Git Bash + MinGW, ver `docs/instalar-windows.md`) e as
  medições finais em Linux. O `Makefile` tem de funcionar nos dois (só `gcc`, sem comandos
  específicos de um sistema). ThreadSanitizer e valgrind só correm em Linux.

## Como verificar

- `make && tests/correr_testes.sh` compara o output com todos os `tests/casos/*.out`,
  para cada número de threads de `scripts/config.sh`.
- `scripts/verificar_corridas.sh` compila com ThreadSanitizer para detetar data races.
- `scripts/medir.sh` mede tempos e speedups para o relatório.
- As máquinas ainda não estão confirmadas: threads, repetições e lista de máquinas estão só em
  `scripts/config.sh`, e o hardware é detetado com `scripts/hardware.sh`. Nada de valores fixos
  de máquinas ou de cores noutros sítios.

## Fluxo de trabalho com agentes

Ver `docs/infraestrutura-agentes.md`. Resumo: `/ciclo <tarefa>` corre
plano (ecc:planner) → implementador → verificador → revisores (projeto + ECC) → correções,
no máximo 3 voltas. Um hook compila e corre os testes depois de cada edição a `.c`/`Makefile`.
Nunca fazer commit, push ou instalar ferramentas sem o utilizador aprovar.
