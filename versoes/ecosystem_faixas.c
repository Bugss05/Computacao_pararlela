/*
 * ecosystem_faixas.c - versão alternativa "push sem locks por faixas pares/ímpares"
 * (para comparar com ecosystem.c). Técnica do projeto MP3-Paralela (ver docs/pesquisa-tecnicas.md).
 *
 * Em que difere da versão final (ecosystem.c):
 *  - Na final (pull) cada célula olha para os vizinhos e recalcula o destino deles (até 5 vezes
 *    por animal). Aqui é "push": cada animal calcula o destino UMA vez e escreve-se lá.
 *  - Cada fase tem 3 passos, separados por barreiras:
 *      1. copiar cur para next, tirando os animais da espécie que se move;
 *      2. processar as faixas PARES (cada animal escreve o que deixa na sua célula e, se se
 *         mexe, escreve-se no destino, comparando com quem já lá está com wins());
 *      3. processar as faixas ÍMPARES, da mesma maneira.
 *  - As linhas são divididas em faixas de altura h >= 2 (h = max(2, R / (2 * nº de threads))).
 *
 * Porque não há corridas (e não há locks):
 *  - Um animal na linha x só escreve (e lê next) nas linhas x-1, x e x+1.
 *  - Uma faixa k tem as linhas [k*h, (k+1)*h), logo as suas escritas ficam em [k*h-1, (k+1)*h].
 *  - Duas faixas da mesma paridade, k e k+2, têm entre elas a faixa k+1, com h >= 2 linhas:
 *    as escritas de k acabam na linha (k+1)*h e as de k+2 começam em (k+2)*h-1 >= (k+1)*h+1.
 *    Por isso as zonas de escrita não se tocam e as faixas da mesma paridade podem correr
 *    em paralelo. Faixas pares e ímpares nunca correm ao mesmo tempo (barreira entre elas).
 *  - O resultado é igual ao da versão final porque wins() escolhe sempre o mesmo vencedor,
 *    seja qual for a ordem de chegada (num empate total os animais são iguais).
 *
 * Tudo o resto (regras, formato do input/output, "Tempo: ... ms" em stderr) é igual à final.
 * Também não tem a partição adaptativa nem o tempo por thread, para ficar simples.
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
static int H;           /* altura das faixas (>= 2), calculada uma vez antes da região paralela */

/* ---------- Pequenas funções de apoio (funcionam com e sem OpenMP) ---------- */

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

/* ---------- Push ---------- */

/* Copia a linha x de cur para next, deixando EMPTY onde havia um animal da espécie 'species'
 * (esses animais vão ser escritos de novo, já no sítio certo, pelo passo das faixas). */
static void copy_row(const Cell *cur, Cell *next, int x, char species)
{
    Cell empty = {EMPTY, 0, 0};
    for (int y = 0; y < C; y++)
        next[x * C + y] = (cur[x * C + y].type == species) ? empty : cur[x * C + y];
}

/* O animal em (x,y) age: escreve o que deixa na sua célula e, se se mexe, escreve-se no destino.
 * No destino pode já estar outro animal da mesma espécie (que chegou antes): fica o vencedor.
 * Se for uma raposa a chegar a um coelho, o coelho é comido (é simplesmente substituído). */
static void push_animal(const Cell *cur, Cell *next, int x, int y, int gen, char species)
{
    int dest, action = animal_action(cur, x, y, gen, &dest);
    Cell a = cur[x * C + y];
    next[x * C + y] = left_behind(a, action);
    if (action == MOVE || action == EAT) {
        Cell candidate = after_action(a, action);
        if (next[dest].type != species || wins(candidate, next[dest]))
            next[dest] = candidate;
    }
}

/* Processa os animais da espécie 'species' de todas as linhas da faixa f. */
static void push_strip(const Cell *cur, Cell *next, int f, int gen, char species)
{
    int last = (f + 1) * H < R ? (f + 1) * H : R;
    for (int x = f * H; x < last; x++)
        for (int y = 0; y < C; y++)
            if (cur[x * C + y].type == species)
                push_animal(cur, next, x, y, gen, species);
}

/* ---------- Divisão do trabalho entre threads ---------- */

/* Corre uma fase (coelhos ou raposas). Chamada por todas as threads dentro da região paralela
 * (os 'omp for' são "órfãos": ligam-se à região de simulate). */
static void run_phase(const Cell *cur, Cell *next, int gen, char species)
{
    int strips = (R + H - 1) / H;      /* número de faixas (a última pode ser mais baixa) */

    /* Cada thread escreve só nas suas linhas de next e lê cur; a barreira implícita garante que
       a cópia acaba antes de qualquer animal se escrever em next. */
    #pragma omp for schedule(runtime)
    for (int x = 0; x < R; x++)
        copy_row(cur, next, x, species);

    /* Faixas pares (0, 2, 4, ...): as zonas de escrita de duas faixas pares não se tocam
       (separadas por uma faixa de >= 2 linhas), por isso não há corridas. Barreira no fim. */
    #pragma omp for schedule(runtime)
    for (int k = 0; k < (strips + 1) / 2; k++)
        push_strip(cur, next, 2 * k, gen, species);

    /* Faixas ímpares (1, 3, 5, ...): idem. Só começam depois de as pares acabarem (barreira
       do 'omp for' anterior), por isso nunca tocam em zonas de escrita das pares. */
    #pragma omp for schedule(runtime)
    for (int k = 0; k < strips / 2; k++)
        push_strip(cur, next, 2 * k + 1, gen, species);
}

/* Simula N_GEN gerações. Há 2 trocas de buffers por geração, por isso no fim o estado final
 * está outra vez no buffer 'a'. */
static void simulate(Cell *a, Cell *b)
{
    H = R / (2 * max_threads());       /* faixas pequenas o bastante para haver trabalho para todos */
    if (H < 2)
        H = 2;                         /* com h < 2 as faixas da mesma paridade tocavam-se */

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
