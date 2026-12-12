/*
 * ecosystem_intencoes.c - versão alternativa "pull em dois passos" (para comparar com ecosystem.c).
 *
 * Em que difere da versão final (ecosystem.c):
 *  - Na final, o destino de cada animal (animal_action) é recalculado até 5 vezes por fase: pela
 *    própria célula e pelas 4 vizinhas, que o voltam a calcular ao fazer "pull". Mesmo com a grelha
 *    vazia isto custa cerca de 40% do tempo.
 *  - Aqui cada fase tem DOIS passos dentro da região paralela:
 *      (a) "intenções": cada animal da espécie que se move calcula UMA vez o seu destino e a sua
 *          ação e guarda-os em dest[] e action[] (um valor por célula);
 *      (b) "pull": como na final, cada célula decide quem fica nela, mas lê dest[] e action[]
 *          em vez de chamar animal_action outra vez.
 *  - Compromisso: menos cálculo repetido, mas há uma barreira extra por fase (entre (a) e (b))
 *    e mais memória (dois arrays do tamanho da grelha).
 *  - Para ficar simples, esta versão não tem a partição adaptativa nem o tempo por thread:
 *    as linhas são sempre repartidas com schedule(runtime).
 *
 * Tudo o resto (regras, formato do input/output, "Tempo: ... ms" em stderr) é igual à final.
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

static int *dest;       /* dest[i]: destino escolhido pelo animal da célula i (índice), se se mexe */
static char *action;    /* action[i]: ação (STAY, MOVE, EAT, DIE) do animal da célula i */

/* ---------- Pequenas funções de apoio (funcionam com e sem OpenMP) ---------- */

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

/* ---------- Regras do enunciado (iguais às da versão final) ---------- */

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

/* Decide o que faz o animal em (x,y) nesta fase e põe em *d o destino (se se mexer).
 * Coelho: MOVE para uma célula vazia, ou STAY.
 * Raposa: EAT (come um coelho vizinho), DIE (fome, antes de tentar mexer-se), MOVE ou STAY. */
static int animal_action(const Cell *grid, int x, int y, int gen, int *d)
{
    if (grid[x * C + y].type == FOX) {
        *d = choose_neighbour(grid, x, y, gen, RABBIT);
        if (*d >= 0)
            return EAT;
        if (grid[x * C + y].hunger + 1 >= GEN_FOOD_FOXES)
            return DIE;
    }
    *d = choose_neighbour(grid, x, y, gen, EMPTY);
    return *d < 0 ? STAY : MOVE;
}

/* Estado do animal 'a' depois de fazer 'act' (MOVE, EAT ou STAY).
 * Se se mexeu e já tinha idade para procriar, procria e a idade volta a 0; senão aumenta 1.
 * A fome das raposas volta a 0 se comeu, senão aumenta 1. */
static Cell after_action(Cell a, int act)
{
    int moved = (act == MOVE || act == EAT);
    if (moved && a.proc_age >= gen_proc_of(a.type))
        a.proc_age = 0;
    else
        a.proc_age++;
    if (a.type == FOX)
        a.hunger = (act == EAT) ? 0 : a.hunger + 1;
    return a;
}

/* O que fica na célula onde o animal 'a' estava: ele próprio (se ficou), um filho (se se
 * mexeu e procriou) ou nada (se se mexeu sem procriar, ou se morreu de fome). */
static Cell left_behind(Cell a, int act)
{
    Cell empty = {EMPTY, 0, 0};
    Cell baby = {a.type, 0, 0};
    if (act == STAY)
        return after_action(a, STAY);
    if (act == DIE || a.proc_age < gen_proc_of(a.type))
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

/* ---------- Passo (a): intenções ---------- */

/* Passo (a) para a linha x: cada animal da espécie 'species' calcula o seu destino e a sua ação
 * uma só vez. Só escreve dest[] e action[] nas posições da própria linha x. */
static void intents_row(const Cell *cur, int x, int gen, char species)
{
    for (int y = 0; y < C; y++) {
        int i = x * C + y;
        if (cur[i].type == species)
            action[i] = (char)animal_action(cur, x, y, gen, &dest[i]);
    }
}

/* ---------- Passo (b): pull, a ler as intenções ---------- */

/* Pull: dos vizinhos de (x,y) da espécie 'species', quais escolheram vir para (x,y)?
 * Devolve o vencedor já com o estado atualizado, ou uma célula EMPTY se não vem nenhum.
 * Em vez de recalcular o destino do vizinho, lê dest[] e action[]. */
static Cell best_incoming(const Cell *cur, int x, int y, char species)
{
    Cell best = {EMPTY, 0, 0};
    for (int d = 0; d < 4; d++) {
        int nx = x + DX[d], ny = y + DY[d];
        if (!inside(nx, ny) || cur[nx * C + ny].type != species)
            continue;
        int n = nx * C + ny;
        if ((action[n] == MOVE || action[n] == EAT) && dest[n] == x * C + y) {
            Cell candidate = after_action(cur[n], action[n]);
            if (best.type == EMPTY || wins(candidate, best))
                best = candidate;
        }
    }
    return best;
}

/* Novo conteúdo da célula (x,y) na fase da espécie 'species' (coelhos ou raposas). */
static Cell new_cell(const Cell *cur, int x, int y, char species)
{
    Cell here = cur[x * C + y];
    if (here.type == species)                   /* o animal daqui age e deixa algo para trás */
        return left_behind(here, action[x * C + y]);
    if (here.type == EMPTY || (species == FOX && here.type == RABBIT)) {
        Cell winner = best_incoming(cur, x, y, species);
        if (winner.type != EMPTY)
            return winner;                      /* uma raposa que chega come o coelho daqui */
    }
    return here;                                /* rocha, a outra espécie, ou não chegou ninguém */
}

/* Passo (b) para a linha x: calcula todas as células da linha no buffer próximo. */
static void pull_row(const Cell *cur, Cell *next, int x, char species)
{
    for (int y = 0; y < C; y++)
        next[x * C + y] = new_cell(cur, x, y, species);
}

/* ---------- Divisão do trabalho entre threads ---------- */

/* Corre uma fase (coelhos ou raposas) em dois passos. Chamada por todas as threads dentro da
 * região paralela (os 'omp for' são "órfãos": ligam-se à região de simulate). */
static void run_phase(const Cell *cur, Cell *next, int gen, char species)
{
    /* Passo (a): cada thread escreve dest[]/action[] só nas células das suas linhas e lê só cur,
       por isso não há corridas. A barreira implícita garante que (a) acaba antes de (b). */
    #pragma omp for schedule(runtime)
    for (int x = 0; x < R; x++)
        intents_row(cur, x, gen, species);

    /* Passo (b): cada thread escreve em next só as suas linhas e lê cur, dest[] e action[],
       que já ninguém escreve. A barreira implícita acaba a fase antes da seguinte. */
    #pragma omp for schedule(runtime)
    for (int x = 0; x < R; x++)
        pull_row(cur, next, x, species);
}

/* Simula N_GEN gerações. Há 2 trocas de buffers por geração, por isso no fim o estado final
 * está outra vez no buffer 'a'. */
static void simulate(Cell *a, Cell *b)
{
    /* Uma só região paralela para toda a simulação: as threads são criadas uma vez e não
       2 x N_GEN vezes. As variáveis declaradas lá dentro são privadas de cada thread. */
    #pragma omp parallel
    {
        Cell *cur = a, *next = b, *tmp;
        for (int gen = 0; gen < N_GEN; gen++) {
            run_phase(cur, next, gen, RABBIT);
            tmp = cur; cur = next; next = tmp;
            run_phase(cur, next, gen, FOX);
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

/* Lê os parâmetros e o mundo inicial do stdin para *a e reserva os buffers e os arrays de
 * intenções. Devolve 0 se o input for inválido ou faltar memória. */
static int read_world(Cell **a, Cell **b)
{
    int n;
    if (scanf("%d %d %d %d %d %d %d", &GEN_PROC_RABBITS, &GEN_PROC_FOXES, &GEN_FOOD_FOXES,
              &N_GEN, &R, &C, &n) != 7 || R <= 0 || C <= 0)
        return 0;
    *a = calloc((size_t)R * C, sizeof(Cell));   /* calloc: tudo EMPTY, idades a 0 */
    *b = calloc((size_t)R * C, sizeof(Cell));
    dest = calloc((size_t)R * C, sizeof(int));
    action = calloc((size_t)R * C, sizeof(char));
    if (*a == NULL || *b == NULL || dest == NULL || action == NULL)
        return 0;
    for (int i = 0; i < n; i++) {
        char name[16];
        int x, y;
        if (scanf("%15s %d %d", name, &x, &y) != 3 || !inside(x, y) || type_from_name(name) < 0)
            return 0;
        (*a)[x * C + y].type = (char)type_from_name(name);
    }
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

int main(void)
{
    Cell *a = NULL, *b = NULL;
    if (!read_world(&a, &b)) {
        fprintf(stderr, "Input invalido ou memoria insuficiente.\n");
        return 1;
    }

    double start = now();          /* mede só a simulação, sem leitura nem escrita */
    simulate(a, b);
    double end = now();

    fprintf(stderr, "Tempo: %.1f ms\n", (end - start) * 1000);
    print_world(a);
    free(a);
    free(b);
    free(dest);
    free(action);
    return 0;
}
