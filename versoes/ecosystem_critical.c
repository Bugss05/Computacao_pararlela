/*
 * versoes/ecosystem_critical.c - versão intermédia da "escada de versões" do relatório.
 *
 * Diferença para a versão final (ecosystem.c): formulação PUSH (scatter) em vez de pull.
 * Em cada fase: (1) copia-se cur para next sem os animais da espécie que se move (barreira);
 * (2) cada animal escreve o que deixa para trás na sua própria célula e, se se mexe, escreve-se
 * a si próprio na célula de destino dentro de "#pragma omp critical", comparando com quem já
 * lá está (função wins). Duas threads podem querer o mesmo destino, daí a secção crítica.
 * Mantém a região paralela única, sem partição adaptativa nem tempo por thread.
 * Existe para mostrar o custo da sincronização: o critical serializa os movimentos.
 * O resultado é igual ao da versão final porque wins é uma ordem total (a ordem de chegada
 * não importa) e dois animais empatados em tudo são iguais.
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

/* ---------- Divisão do trabalho entre threads ---------- */

/* Passo 1 da fase: copia cur para next, deixando vazias as células da espécie que se move
 * (esses animais escrevem-se a si próprios no passo 2). */
static void copy_without(const Cell *cur, Cell *next, char species)
{
    Cell empty = {EMPTY, 0, 0};
    /* Cada índice de next é escrito por uma só thread; o "for" termina com barreira implícita,
       por isso o passo 2 só começa com next todo copiado. */
    #pragma omp for schedule(runtime)
    for (int i = 0; i < R * C; i++)
        next[i] = (cur[i].type == species) ? empty : cur[i];
}

/* Escreve o animal 'a' (já com o estado atualizado) na célula de destino 'dest' de next.
 * Se lá estava um coelho (comido) ou nada, fica o 'a'; se já lá chegou outro animal da
 * espécie, fica o que ganha em wins. Chamada só dentro do critical. */
static void put_at_dest(Cell *next, int dest, Cell a)
{
    if (next[dest].type != a.type || wins(a, next[dest]))
        next[dest] = a;
}

/* Passo 2 para o animal em (x,y): escreve o que fica na sua célula e, se se mexe, vai para o destino. */
static void push_animal(const Cell *cur, Cell *next, int x, int y, int gen)
{
    int dest;
    Cell a = cur[x * C + y];
    int action = animal_action(cur, x, y, gen, &dest);
    next[x * C + y] = left_behind(a, action);     /* célula própria: só esta thread a escreve */
    if (action == MOVE || action == EAT) {
        Cell moved = after_action(a, action);
        /* Várias threads podem escolher o mesmo destino: o critical garante que a leitura e a
           escrita de next[dest] são feitas por uma thread de cada vez. */
        #pragma omp critical
        put_at_dest(next, dest, moved);
    }
}

/* Corre uma fase completa (passos 1 e 2), chamada por todas as threads dentro da região paralela. */
static void run_phase(const Cell *cur, Cell *next, int gen, char species)
{
    copy_without(cur, next, species);
    /* Os destinos são células que não são da espécie em cur, e a célula própria de um animal é
       da espécie: nunca coincidem, por isso as escritas próprias não colidem com o critical.
       A barreira implícita no fim acaba a fase antes de a seguinte começar. */
    #pragma omp for schedule(runtime)
    for (int x = 0; x < R; x++)
        for (int y = 0; y < C; y++)
            if (cur[x * C + y].type == species)
                push_animal(cur, next, x, y, gen);
}

/* Simula N_GEN gerações. Há 2 trocas de buffers por geração, por isso no fim o estado final
 * está outra vez no buffer 'a'. */
static void simulate(Cell *a, Cell *b)
{
    /* Uma só região paralela para toda a simulação; cur e next são privados de cada thread. */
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
    if (*a == NULL || *b == NULL)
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
    return 0;
}
