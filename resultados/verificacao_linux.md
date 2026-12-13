# Verificação em Linux (sessão na cloud, 13 dez 2026)

Feita segundo `docs/tarefa-cloud.md`, no ramo `feat/simulacao-openmp` (commit de partida `11ac0fc`).
Não se alterou código C, `Makefile` nem scripts. Única alteração além deste ficheiro: uma correção
técnica no LaTeX (ver "Relatório PDF").

## Resumo

| Verificação | Resultado |
|---|---|
| Máquina (CPU, `nproc`, gcc) | VM Intel Xeon @ 2,30 GHz, `nproc` = 4 (4 cores, 1 thread/core), Ubuntu 24.04, gcc 13.3.0 |
| Avisos de compilação | **nenhum** (`make` e `make versoes`, com `-Wall -Wextra`) |
| Testes (por executável e modo) | **todos 40/40 OK** (8 casos × 1, 2, 4, 8, 16 threads): `ecosystem`, `ecosystem_seq`, `versoes/ecosystem_{regioes,critical,faixas,intencoes}`, `PARTICAO=adaptativa`, `OMP_SCHEDULE=dynamic,1` |
| ThreadSanitizer | script com **código de saída 1 (9/40)**: todas as corridas com ≥ 2 threads param no 1.º aviso. Os avisos passam por funções nossas (`process_row`, `new_cell`, `best_incoming`, `choose_neighbour`, `animal_action`, `print_load`, `main`), mas **todos** são pares de acessos separados por um `#pragma omp barrier` ou pelo fim da região paralela, que o TSan não vê porque o libgomp do sistema não está instrumentado. Um programa mínimo e correto (escrita, barreira, leitura) dá o mesmo aviso. Conclusão: falsos positivos, nenhuma race real encontrada (detalhe abaixo) |
| valgrind (1 e 4 threads) | **0 erros de memória**, `definitely lost: 0` nos dois. 1 thread: `ERROR SUMMARY: 0 errors`, código 0. 4 threads: `ERROR SUMMARY: 1 errors`, código 1, só por `possibly lost: 864 bytes in 3 blocks`, que é a TLS das threads criadas pelo libgomp (`pthread_create` ← `GOMP_parallel`). `still reachable` (296 B / 2608 B) também é todo do libgomp |
| Relatório PDF | **compila** (depois de uma correção técnica, ver abaixo), **5 páginas**, sem erros, sem `Overfull`, sem referências indefinidas. `\TBD` restantes: **6** (em 4 linhas) |
| Barreira em Linux (opcional) | 2 / 4 / 8 / 16 threads: **0,3–0,7 / 0,5–1,0 / 68–69 / 128–140 µs** (2 corridas). Só 4 cores: com 8 e 16 há sobresubscrição |

## Passo 1: compilação e testes

```
gcc -std=c99 -O3 -Wall -Wextra -fopenmp ecosystem.c -o ecosystem
gcc -std=c99 -O3 -Wall -Wextra -Wno-unknown-pragmas ecosystem.c -o ecosystem_seq
gcc -std=c99 -O3 -Wall -Wextra -fopenmp versoes/ecosystem_regioes.c -o versoes/ecosystem_regioes
gcc -std=c99 -O3 -Wall -Wextra -fopenmp versoes/ecosystem_critical.c -o versoes/ecosystem_critical
gcc -std=c99 -O3 -Wall -Wextra -fopenmp versoes/ecosystem_faixas.c -o versoes/ecosystem_faixas
gcc -std=c99 -O3 -Wall -Wextra -fopenmp versoes/ecosystem_intencoes.c -o versoes/ecosystem_intencoes
sem avisos
```

| Executável / modo | Resultado |
|---|---|
| `tests/correr_testes.sh` (`./ecosystem`) | 40/40 |
| `tests/correr_testes.sh ./ecosystem_seq` | 40/40 |
| `versoes/ecosystem_regioes` | 40/40 |
| `versoes/ecosystem_critical` | 40/40 (lento com 8 e 16 threads nesta VM de 4 cores: vários minutos) |
| `versoes/ecosystem_faixas` | 40/40 |
| `versoes/ecosystem_intencoes` | 40/40 |
| `PARTICAO=adaptativa` | 40/40 |
| `OMP_SCHEDULE=dynamic,1` | 40/40 |

## Passo 2: ThreadSanitizer

`scripts/verificar_corridas.sh` compilou sem problemas (o TSan é suportado). Resultado:

```
OK     exemplo_enunciado.in (1 threads)   ... e os outros 7 casos com 1 thread
OK     input200x200.in (2 threads)
FALHOU <todos os outros casos com 2, 4, 8 e 16 threads>  (output vazio)
----
9/40 testes passaram.
codigo de saida: 1
```

O "FALHOU" com output vazio quer dizer que o TSan encontrou um aviso e parou (`halt_on_error=1`,
código 66). O `tests/correr_testes.sh` manda o stderr para `/dev/null`, por isso o aviso não aparece
no log do script. Para o ver, compilou-se o mesmo binário à parte (mesmos flags:
`-std=c99 -Wall -Wextra -g -O1 -fopenmp -fsanitize=thread`) e correu-se à mão.

### Primeiro aviso (output completo, `exemplo_enunciado.in`, 2 threads)

```
==================
WARNING: ThreadSanitizer: data race (pid=4989)
  Read of size 1 at 0x724400000000 by thread T1:
    #0 new_cell /home/user/Computacao_pararlela/ecosystem.c:207 (ecosystem_tsan+0x1bee)
    #1 process_row /home/user/Computacao_pararlela/ecosystem.c:227 (ecosystem_tsan+0x1bee)
    #2 run_phase /home/user/Computacao_pararlela/ecosystem.c:265 (ecosystem_tsan+0x1e8f)
    #3 simulate._omp_fn.0 /home/user/Computacao_pararlela/ecosystem.c:289 (ecosystem_tsan+0x1f74)
    #4 <null> <null> (libgomp.so.1+0x2279e)

  Previous write of size 1 at 0x724400000000 by main thread:
    #0 process_row /home/user/Computacao_pararlela/ecosystem.c:227 (ecosystem_tsan+0x1b84)
    #1 run_phase /home/user/Computacao_pararlela/ecosystem.c:265 (ecosystem_tsan+0x1e8f)
    #2 simulate._omp_fn.0 /home/user/Computacao_pararlela/ecosystem.c:291 (ecosystem_tsan+0x1f8c)
    #3 GOMP_parallel <null> (libgomp.so.1+0x18976)
    #4 __libc_start_call_main ../sysdeps/nptl/libc_start_call_main.h:58 (libc.so.6+0x2a1c9)

  Location is heap block of size 300 at 0x724400000000 allocated by main thread:
    #0 calloc ../../../../src/libsanitizer/tsan/tsan_interceptors_posix.cpp:685 (libtsan.so.2+0x54d0d)
    #1 read_world /home/user/Computacao_pararlela/ecosystem.c:316 (ecosystem_tsan+0x20a1)
    #2 main /home/user/Computacao_pararlela/ecosystem.c:365 (ecosystem_tsan+0x20a1)

  Thread T1 (tid=4991, running) created by main thread at:
    #0 pthread_create ../../../../src/libsanitizer/tsan/tsan_interceptors_posix.cpp:1022 (libtsan.so.2+0x5ac1a)
    #1 <null> <null> (libgomp.so.1+0x22e1e)
    #2 __libc_start_call_main ../sysdeps/nptl/libc_start_call_main.h:58 (libc.so.6+0x2a1c9)

SUMMARY: ThreadSanitizer: data race /home/user/Computacao_pararlela/ecosystem.c:207 in new_cell
==================
```
(Os `BuildId` foram retirados para encurtar as linhas; o resto está igual.)

Leitura: a thread principal escreveu a célula na **fase das raposas** (`simulate` linha 291,
`process_row` linha 227, buffer `next`). Depois a thread T1 leu-a na **fase dos coelhos da geração
seguinte** (`simulate` linha 289), onde esse buffer já é o `cur`. Entre as duas está o
`#pragma omp barrier` do fim de `run_phase` (linha 270), por isso não há race.

### Todos os avisos (sem parar no primeiro)

Corrida com `TSAN_OPTIONS=halt_on_error=0` em `input5x5`, `input10x10` e `input20x20`, com 2 e 4
threads. O output do programa foi igual ao esperado nas 6 corridas.

| Contagem | `SUMMARY` (linha do 1.º acesso) | O que é |
|---:|---|---|
| 131 | `ecosystem.c:227 in process_row` | escrita de `next[...]` numa fase contra uma leitura ou escrita da mesma célula noutra fase |
| 41 | `ecosystem.c:207 in new_cell` | leitura de `cur[x*C+y]` contra a escrita de `process_row` na fase anterior |
| 15 | `ecosystem.c:123 in choose_neighbour` | leitura de um vizinho em `cur`, idem |
| 15 | `ecosystem.c:192 in best_incoming` | idem |
| 4 | `ecosystem.c:196 in best_incoming` | idem |
| 9 | `ecosystem.c:140 in animal_action` | idem |
| 3 | `ecosystem.c:354 in print_load` | a thread principal lê `busy[t]` **depois** da região paralela; foi escrito em `run_phase:267` pela thread `t` dentro da região |
| 4 + 3 | `ecosystem.c:381` / `:382 in main` | `free(a)` / `free(b)` depois da região paralela, contra escritas de `process_row` dentro da região |

Em todas as pilhas a entrada em `simulate` é a linha 289 (fase dos coelhos) ou 291 (fase das
raposas). Os dois acessos de cada aviso ficam sempre em fases diferentes, ou um dentro e outro
depois da região paralela. Em todos os casos há um `#pragma omp barrier` (fim de cada `run_phase`)
ou a barreira implícita do fim do `#pragma omp parallel` entre os dois acessos. Na mesma fase não há
conflito possível: cada thread escreve só as suas linhas de `next` e todas leem só `cur`.

### Porque são falsos positivos: programa mínimo

```c
int v[64];
int main(void)
{
    int soma = 0;
    #pragma omp parallel reduction(+:soma)
    {
        int t = omp_get_thread_num(), n = omp_get_num_threads();
        v[t] = t + 1;                 /* linha 11 */
        #pragma omp barrier
        soma += v[(t + 1) % n];       /* linha 13 */
    }
    printf("soma=%d\n", soma);
    return 0;
}
```
Este programa é correto, mas com `gcc -fopenmp -fsanitize=thread` e 4 threads o TSan dá
`WARNING: ThreadSanitizer: data race ... barreira_tsan.c:13` contra a escrita da linha 11. É o mesmo
padrão do `ecosystem.c`: o libgomp do Ubuntu não está compilado com TSan, por isso as barreiras do
OpenMP (feitas com atómicas e futex dentro do libgomp) são invisíveis para ele.

Para uma verificação sem estes falsos positivos seria preciso o clang com o runtime LLVM e o Archer
(`clang -fopenmp -fsanitize=thread`, pacote `libomp-18-dev`) ou um libgomp compilado com TSan. Nesta
sessão não foi possível instalar esse pacote, por isso essa verificação ficou por fazer.

## Passo 3: valgrind (`input20x20.in`)

```
threads=1 codigo=0
==4607==    definitely lost: 0 bytes in 0 blocks
==4607==    indirectly lost: 0 bytes in 0 blocks
==4607==      possibly lost: 0 bytes in 0 blocks
==4607==    still reachable: 296 bytes in 3 blocks
==4607== ERROR SUMMARY: 0 errors from 0 contexts (suppressed: 0 from 0)
threads=4 codigo=1
==4609== 864 bytes in 3 blocks are possibly lost in loss record 5 of 6
==4609==    definitely lost: 0 bytes in 0 blocks
==4609==    indirectly lost: 0 bytes in 0 blocks
==4609==      possibly lost: 864 bytes in 3 blocks
==4609==    still reachable: 2,608 bytes in 5 blocks
==4609== ERROR SUMMARY: 1 errors from 1 contexts (suppressed: 0 from 0)
```
O único "erro" com 4 threads é esse bloco `possibly lost`, e vem do libgomp:
```
==4609== 864 bytes in 3 blocks are possibly lost in loss record 5 of 6
==4609==    at 0x484D953: calloc (in /usr/libexec/valgrind/vgpreload_memcheck-amd64-linux.so)
==4609==    by 0x401459B: calloc (rtld-malloc.h:44)
==4609==    by 0x401459B: allocate_dtv (dl-tls.c:370)
==4609==    by 0x401459B: _dl_allocate_tls (dl-tls.c:629)
==4609==    by 0x49596D6: allocate_stack (allocatestack.c:429)
==4609==    by 0x49596D6: pthread_create@@GLIBC_2.34 (pthread_create.c:655)
==4609==    by 0x4888E1E: ??? (in /usr/lib/x86_64-linux-gnu/libgomp.so.1.0.0)
==4609==    by 0x487E971: GOMP_parallel (in /usr/lib/x86_64-linux-gnu/libgomp.so.1.0.0)
==4609==    by 0x109552: main (in /home/user/Computacao_pararlela/ecosystem)
```
É a TLS das 3 threads trabalhadoras que o libgomp cria e só liberta quando o processo termina.
O código de saída 1 deve-se ao `--error-exitcode=1` junto com `--leak-check=full`, que conta
`possibly lost` como erro. Os blocos `still reachable` (vistos com `--show-leak-kinds=reachable`)
foram todos alocados dentro do libgomp (inicialização e `GOMP_parallel`). Não há leituras/escritas
inválidas nem memória do programa por libertar.

## Passo 4: relatório

**Sem correção, o relatório não compilava:**
```
(./tabelas/final.tex)
! Misplaced \noalign.
\bottomrule ->\noalign
l.238 \bottomrule
...
(That makes 100 errors; please try again.)
!  ==> Fatal error occurred, no output PDF file produced!
```
Causa (técnica): desde o LaTeX 2020-10, o `\input` do LaTeX tem hooks de ficheiro e deixa de ser
expansível. Dentro de um `tabular`, depois do fim do ficheiro incluído já começou uma nova célula,
e o `\bottomrule` seguinte deixa de aparecer logo a seguir a um `\cr`. Isto acontece com o TeX Live
2023 (o desta máquina) e também deve acontecer no Overleaf, que usa um TeX Live recente.

**Correção feita** (só em `relatorio/relatorio.tex`, sem tocar no texto, nas tabelas nem nos números):
- no preâmbulo, antes do comentário e da definição de `\TBD`, uma macro que lê o ficheiro com o `\input` primitivo do TeX:
  ```latex
  \makeatletter\newcommand{\inputtabela}[1]{\@@input #1 }\makeatother
  ```
- as 3 tabelas incluídas dentro de `tabular` passam a usar essa macro:
  `\input{tabelas/final.tex}`, `\input{tabelas/escalonamentos.tex}` e `\input{tabelas/escada.tex}`
  passam a `\inputtabela{tabelas/final.tex}`, etc.

Resultado depois da correção:
```
Output written on relatorio.pdf (5 pages, 464200 bytes).
Pages:           5
```
- `grep -nE "^! |Overfull|undefined" relatorio.log`: nada.
- Avisos que restam: 6 × "`h' float specifier changed to `ht'" (inofensivos).
- **5 páginas: dentro do limite.** Distribuição: p.1 Tabela 1; p.2 Tabela 2; p.3 Tabelas 3 e 4;
  p.4 Tabelas 5 e 6; p.5 Figuras 1 e 2 (a p.5 está quase toda ocupada pelas duas figuras).

`\TBD` restantes: `grep -c "\\TBD{"` dá 5 linhas, menos a definição = 4 linhas com **6 espaços
reservados**:
1. linha 52 (`\author`): `\TBD{Nome 1, up...}`, `\TBD{Nome 2, up...}`, `\TBD{Nome 3, up...}`
2. linha 177: `\TBD{resultado do scripts/verificar\_corridas.sh}` (ThreadSanitizer)
3. linha 177: `\TBD{resultado}` (valgrind)
4. linha 224: `\TBD{máquina do colega, se entrar}`
5. linha 317: `\TBD{comparação com a máquina do colega.}`

(Numeração das linhas já com as 4 linhas acrescentadas no preâmbulo.) Os n.º 2 e 3 podem ser
preenchidos com o que está neste ficheiro. Não foram preenchidos aqui.

Nota sem alteração: as tabelas geradas (`tabelas/*.tex`) usam ponto decimal (`0.99`), e o texto
usa vírgula (`8{,}3`).

## Passo 5: custo de uma barreira (indicativo)

`gcc -std=c99 -O3 -fopenmp scripts/custo_barreira.c`, VM partilhada com 4 cores, duas corridas:

| threads | corrida 1 (µs) | corrida 2 (µs) | Windows (µs) |
|---:|---:|---:|---:|
| 2 | 0,71 | 0,33 | 8,3 |
| 4 | 0,98 | 0,50 | 18,6 |
| 8 | 69,10 | 68,09 | 40,8 |
| 16 | 139,91 | 127,51 | 78,6 |

Com até 4 threads (≤ cores) a barreira do libgomp em Linux custa menos de 1 µs, 10 a 35 vezes menos
do que em Windows. Com 8 e 16 threads há mais threads do que cores nesta VM e o custo sobe para
~70 e ~130 µs (as threads têm de esperar pela sua vez no CPU). Não é comparável com uma máquina com
16 cores; serve só de indicação.
