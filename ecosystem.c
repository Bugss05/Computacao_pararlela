/*
 * ecosystem.c - Simulação de um ecossistema de coelhos e raposas (Computação Paralela, OpenMP).
 *
 * Ideia geral:
 *  - O mundo é uma grelha R x C guardada num array 1D: a célula (x,y) está na posição x*C + y.
 *  - Há dois buffers. Cada fase lê só do buffer atual ("cur") e escreve só no próximo ("next").
 *  - Formulação "pull" (padrão gather): cada célula do buffer próximo decide sozinha quem fica
 *    nela, olhando para si própria e para os 4 vizinhos no buffer atual. Cada célula é escrita
 *    por uma só thread e o buffer atual só é lido, por isso não há corridas nem locks.
 *  - Cada geração tem duas fases, por esta ordem: coelhos, depois raposas.
 *
 * Compilado com -fopenmp dá a versão paralela; sem -fopenmp os pragmas são ignorados e o mesmo
 * código dá a versão sequencial.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#ifdef _OPENMP
#include <omp.h>
#endif

enum { EMPTY, ROCK, RABBIT, FOX };   /* conteúdo de uma célula */
enum { STAY, MOVE, EAT, DIE };       /* o que um animal faz numa fase */

/* Custo de um animal na partição adaptativa, em "células": o destino de um animal é calculado
 * pela sua própria célula e pelas 4 vizinhas (pull), por isso pesa cerca de 5 células vazias.
 * É uma estimativa (não medida): o que importa é a proporção entre linhas cheias e vazias. */
enum { ANIMAL_COST = 5 };

typedef struct {
    char type;      /* EMPTY, ROCK, RABBIT ou FOX */
    int proc_age;   /* gerações desde que nasceu ou desde que procriou */
    int hunger;     /* só raposas: gerações desde que nasceu ou desde que comeu */
} Cell;

static const char *NAMES[] = {"EMPTY", "ROCK", "RABBIT", "FOX"};

/* Direções pela ordem do enunciado (sentido dos ponteiros do relógio): Norte, Este, Sul, Oeste. */
static const int DX[4] = {-1, 0, 1, 0};
static const int DY[4] = {0, 1, 0, -1};

/* Parâmetros do input. São escritos só na leitura e depois apenas lidos pelas threads. */
static int GEN_PROC_RABBITS, GEN_PROC_FOXES, GEN_FOOD_FOXES, N_GEN, R, C;

static int *row_cost;   /* custo estimado de cada linha (partição adaptativa) */
static double *busy;    /* tempo de trabalho de cada thread, sem contar as esperas */
static int adaptive;    /* 1 se PARTICAO=adaptativa, 0 para usar OMP_SCHEDULE */

/* ---------- Pequenas funções de apoio (funcionam com e sem OpenMP) ---------- */

/* Número da thread atual (0 na versão sequencial). */
static int thread_id(void)
{
#ifdef _OPENMP
    return omp_get_thread_num();
#else
    return 0;
#endif
}

/* Número de threads da equipa atual (1 na versão sequencial). */
static int team_size(void)
{
#ifdef _OPENMP
    return omp_get_num_threads();
#else
    return 1;
#endif
}

/* Número máximo de threads que uma região paralela vai usar (OMP_NUM_THREADS). */
static int max_threads(void)
{
#ifdef _OPENMP
    return omp_get_max_threads();
#else
    return 1;
#endif
}

/* Relógio em segundos (omp_get_wtime em OpenMP; clock na versão sequencial, que só tem 1 thread). */
static double now(void)
{
#ifdef _OPENMP
    return omp_get_wtime();
#else
    return (double)clock() / CLOCKS_PER_SEC;
#endif
}

/* 1 se (x,y) está dentro da grelha. */
static int inside(int x, int y)
{
    return x >= 0 && x < R && y >= 0 && y < C;
}

/* GEN_PROC da espécie: gerações até um coelho ou uma raposa poder procriar. */
static int gen_proc_of(char type)
{
    return type == RABBIT ? GEN_PROC_RABBITS : GEN_PROC_FOXES;
}

/* Número de animais (coelhos e raposas) na linha x da grelha. */
static int animals_in_row(const Cell *grid, int x)
{
    int n = 0;
    for (int y = 0; y < C; y++)
        if (grid[x * C + y].type == RABBIT || grid[x * C + y].type == FOX)
            n++;
    return n;
}

/* ---------- Regras do enunciado ---------- */

/* Procura, entre os 4 vizinhos de (x,y), os que têm o tipo 'want' e escolhe um pelo critério
 * do enunciado: o de índice (gen + x + y) mod P. Devolve a posição escolhida, ou -1 se P = 0. */
static int choose_neighbour(const Cell *grid, int x, int y, int gen, char want)
{
    int options[4], p = 0;
    for (int d = 0; d < 4; d++) {
        int nx = x + DX[d], ny = y + DY[d];
        if (inside(nx, ny) && grid[nx * C + ny].type == want)
            options[p++] = nx * C + ny;
    }
    if (p == 0)
        return -1;
    return options[(gen + x + y) % p];
}

/* Decide o que faz o animal em (x,y) nesta fase e põe em *dest o destino (se se mexer).
 * Coelho: MOVE para uma célula vazia, ou STAY.
 * Raposa: EAT (come um coelho vizinho), DIE (fome, antes de tentar mexer-se), MOVE ou STAY. */
static int animal_action(const Cell *grid, int x, int y, int gen, int *dest)
{
    if (grid[x * C + y].type == FOX) {
        *dest = choose_neighbour(grid, x, y, gen, RABBIT);
        if (*dest >= 0)
            return EAT;
        if (grid[x * C + y].hunger + 1 >= GEN_FOOD_FOXES)
            return DIE;
    }
    *dest = choose_neighbour(grid, x, y, gen, EMPTY);
    return *dest < 0 ? STAY : MOVE;
}

/* Estado do animal 'a' depois de fazer 'action' (MOVE, EAT ou STAY).
 * Se se mexeu e já tinha idade para procriar, procria e a idade volta a 0; senão aumenta 1.
 * A fome das raposas volta a 0 se comeu, senão aumenta 1. */
static Cell after_action(Cell a, int action)
{
    int moved = (action == MOVE || action == EAT);
    if (moved && a.proc_age >= gen_proc_of(a.type))
        a.proc_age = 0;
    else
        a.proc_age++;
    if (a.type == FOX)
        a.hunger = (action == EAT) ? 0 : a.hunger + 1;
    return a;
}

/* O que fica na célula onde o animal 'a' estava: ele próprio (se ficou), um filho (se se
 * mexeu e procriou) ou nada (se se mexeu sem procriar, ou se morreu de fome). */
static Cell left_behind(Cell a, int action)
{
    Cell empty = {EMPTY, 0, 0};
    Cell baby = {a.type, 0, 0};
    if (action == STAY)
        return after_action(a, STAY);
    if (action == DIE || a.proc_age < gen_proc_of(a.type))
        return empty;
    return baby;
}

/* Conflito entre dois animais que querem a mesma célula: 1 se 'a' ganha a 'b'.
 * Ganha a maior idade de procriação; nas raposas, em empate, a que tem menos fome.
 * (Num empate total os dois animais são iguais, por isso tanto faz qual fica.) */
static int wins(Cell a, Cell b)
{
    if (a.proc_age != b.proc_age)
        return a.proc_age > b.proc_age;
    return a.hunger < b.hunger;
}

/* Pull: dos vizinhos de (x,y) da espécie 'species', quais escolheram vir para (x,y)?
 * Devolve o vencedor já com o estado atualizado, ou uma célula EMPTY se não vem nenhum. */
static Cell best_incoming(const Cell *cur, int x, int y, int gen, char species)
{
    Cell best = {EMPTY, 0, 0};
    for (int d = 0; d < 4; d++) {
        int nx = x + DX[d], ny = y + DY[d], dest;
        if (!inside(nx, ny) || cur[nx * C + ny].type != species)
            continue;
        int action = animal_action(cur, nx, ny, gen, &dest);
        if ((action == MOVE || action == EAT) && dest == x * C + y) {
            Cell candidate = after_action(cur[nx * C + ny], action);
            if (best.type == EMPTY || wins(candidate, best))
                best = candidate;
        }
    }
    return best;
}

/* Novo conteúdo da célula (x,y) na fase da espécie 'species' (coelhos ou raposas). */
static Cell new_cell(const Cell *cur, int x, int y, int gen, char species)
{
    Cell here = cur[x * C + y];
    if (here.type == species) {                 /* o animal daqui age e deixa algo para trás */
        int dest;
        return left_behind(here, animal_action(cur, x, y, gen, &dest));
    }
    if (here.type == EMPTY || (species == FOX && here.type == RABBIT)) {
        Cell winner = best_incoming(cur, x, y, gen, species);
        if (winner.type != EMPTY)
            return winner;                      /* uma raposa que chega come o coelho daqui */
    }
    return here;                                /* rocha, a outra espécie, ou não chegou ninguém */
}

/* ---------- Divisão do trabalho entre threads ---------- */

/* Calcula a linha x da fase 'species'. Em modo adaptativo, na fase das raposas (a última da
 * geração) guarda também o custo da linha, usado para repartir a geração seguinte. */
static void process_row(const Cell *cur, Cell *next, int x, int gen, char species)
{
    for (int y = 0; y < C; y++)
        next[x * C + y] = new_cell(cur, x, y, gen, species);
    if (species == FOX && adaptive)
        row_cost[x] = C + ANIMAL_COST * animals_in_row(next, x);
}

/* Partição adaptativa: primeira linha da parte 'part' (de 0 a 'parts'). As fronteiras são
 * escolhidas para que cada parte tenha aproximadamente o mesmo custo total (soma de row_cost),
 * em vez do mesmo número de linhas. first_row(parts, parts) dá R (fim da última parte). */
static int first_row(int part, int parts)
{
    /* long long: em mundos grandes total * part não cabe em 32 bits (e em Windows long tem 32). */
    long long total = 0, sum = 0;
    for (int x = 0; x < R; x++)
        total += row_cost[x];
    long long target = total * part / parts;
    int x = 0;
    while (x < R && sum < target)
        sum += row_cost[x++];
    return x;
}

/* Corre uma fase sobre todas as linhas, repartidas pelas threads. Chamada por todas as threads
 * dentro da região paralela. Em modo adaptativo cada thread faz as linhas [first, last);
 * no modo OMP_SCHEDULE first e last são ignorados.
 * 'adaptive' é igual para todas as threads, por isso todas seguem o mesmo ramo: o omp for e a
 * barreira são encontrados por todas as threads da equipa, como o OpenMP exige. */
static void run_phase(const Cell *cur, Cell *next, int gen, char species, int first, int last)
{
    double start = now();
    if (adaptive) {
        for (int x = first; x < last; x++)
            process_row(cur, next, x, gen, species);
    } else {
        /* omp for "órfão" (slides openmp p.70): reparte as linhas pela equipa criada em simulate,
           com o escalonamento de OMP_SCHEDULE. nowait (p.29-30) é seguro porque a espera é feita
           pela barreira explícita abaixo, depois de medirmos o tempo de trabalho. */
        #pragma omp for schedule(runtime) nowait
        for (int x = 0; x < R; x++)
            process_row(cur, next, x, gen, species);
    }
    busy[thread_id()] += now() - start;
    /* Barreira explícita (p.51): ninguém começa a fase seguinte antes de todas as linhas desta
       estarem escritas. */
    #pragma omp barrier
}

/* Simula N_GEN gerações. Há 2 trocas de buffers por geração, por isso no fim o estado final
 * está outra vez no buffer 'a'. */
static void simulate(Cell *a, Cell *b)
{
    /* Uma só região paralela para toda a simulação (slides openmp p.23): as threads são criadas
       uma vez e não 2 x N_GEN vezes. As variáveis declaradas lá dentro são privadas de cada thread. */
    #pragma omp parallel
    {
        Cell *cur = a, *next = b, *tmp;
        int t = thread_id(), threads = team_size();
        int first = 0, last = R;
        for (int gen = 0; gen < N_GEN; gen++) {
            if (adaptive) {
                first = first_row(t, threads);
                last = first_row(t + 1, threads);
            }
            run_phase(cur, next, gen, RABBIT, first, last);
            tmp = cur; cur = next; next = tmp;
            run_phase(cur, next, gen, FOX, first, last);
            tmp = cur; cur = next; next = tmp;
        }
    }
}

/* ---------- Entrada e saída ---------- */

/* Converte "ROCK", "RABBIT" ou "FOX" no tipo da célula; -1 se o nome não for válido. */
static int type_from_name(const char *name)
{
    for (int t = ROCK; t <= FOX; t++)
        if (strcmp(name, NAMES[t]) == 0)
            return t;
    return -1;
}

/* Lê os parâmetros e o mundo inicial do stdin para *a e reserva os buffers.
 * Devolve 0 se o input for inválido ou faltar memória. */
static int read_world(Cell **a, Cell **b)
{
    int n;
    if (scanf("%d %d %d %d %d %d %d", &GEN_PROC_RABBITS, &GEN_PROC_FOXES, &GEN_FOOD_FOXES,
              &N_GEN, &R, &C, &n) != 7 || R <= 0 || C <= 0)
        return 0;
    *a = calloc((size_t)R * C, sizeof(Cell));   /* calloc: tudo EMPTY, idades a 0 */
    *b = calloc((size_t)R * C, sizeof(Cell));
    row_cost = malloc(R * sizeof(int));
    if (*a == NULL || *b == NULL || row_cost == NULL)
        return 0;
    for (int i = 0; i < n; i++) {
        char name[16];
        int x, y;
        if (scanf("%15s %d %d", name, &x, &y) != 3 || !inside(x, y) || type_from_name(name) < 0)
            return 0;
        (*a)[x * C + y].type = (char)type_from_name(name);
    }
    for (int x = 0; x < R; x++)
        row_cost[x] = C + ANIMAL_COST * animals_in_row(*a, x);
    return 1;
}

/* Escreve o mundo no stdout, no formato do input (N_GEN passa a 0: não faltam gerações). */
static void print_world(const Cell *grid)
{
    int n = 0;
    for (int i = 0; i < R * C; i++)
        if (grid[i].type != EMPTY)
            n++;
    printf("%d %d %d 0 %d %d %d\n", GEN_PROC_RABBITS, GEN_PROC_FOXES, GEN_FOOD_FOXES, R, C, n);
    for (int x = 0; x < R; x++)
        for (int y = 0; y < C; y++)
            if (grid[x * C + y].type != EMPTY)
                printf("%s %d %d\n", NAMES[(int)grid[x * C + y].type], x, y);
}

/* Escreve em stderr o tempo de trabalho de cada thread e o desequilíbrio de carga
 * (tempo da thread mais ocupada / tempo médio; 1.00 = perfeitamente equilibrado). */
static void print_load(int threads)
{
    double max = 0, sum = 0;
    fprintf(stderr, "Trabalho por thread (ms):");
    for (int t = 0; t < threads; t++) {
        fprintf(stderr, " %.1f", busy[t] * 1000);
        sum += busy[t];
        if (busy[t] > max)
            max = busy[t];
    }
    fprintf(stderr, "\nDesequilibrio (max/media): %.2f\n", sum > 0 ? max / (sum / threads) : 1.0);
}

int main(void)
{
    Cell *a = NULL, *b = NULL;
    if (!read_world(&a, &b)) {
        fprintf(stderr, "Input invalido ou memoria insuficiente.\n");
        return 1;
    }
    adaptive = getenv("PARTICAO") != NULL && strcmp(getenv("PARTICAO"), "adaptativa") == 0;
    busy = calloc(max_threads(), sizeof(double));
    if (busy == NULL)
        return 1;

    double start = now();          /* mede só a simulação, sem leitura nem escrita */
    simulate(a, b);
    double end = now();

    fprintf(stderr, "Tempo: %.1f ms\n", (end - start) * 1000);
    print_load(max_threads());
    print_world(a);
    free(a);
    free(b);
    free(row_cost);
    free(busy);
    return 0;
}
