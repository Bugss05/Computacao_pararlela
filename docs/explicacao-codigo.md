# Explicação do código (para estudar e defender na oral)

Objetivo: perceber o programa pela ordem em que corre e saber responder a "porquê?" em cada decisão.
Todas as linhas citadas são de `ecosystem.c` (versão final), salvo indicação em contrário.
Os números de slides (p.NN) são os dos slides de OpenMP (ver `docs/tecnicas-das-aulas.md`).

---

## 1. Visão geral

1. O mundo é uma grelha R x C num array 1D de `Cell` (`x*C + y`), com `type`, `proc_age` e `hunger` (l.31-35).
2. Há **dois buffers**: `cur` (só se lê) e `next` (só se escreve). No fim de cada fase trocam de papel.
3. Cada geração tem duas fases, sempre pela ordem do enunciado: **coelhos**, depois **raposas** (l.289 e 291).
4. Formulação **pull**: cada célula de `next` decide sozinha o que lá fica, olhando para si e para os 4 vizinhos em `cur`.
5. Por isso cada célula de `next` é escrita por **uma só thread** e `cur` só é lido: sem locks, sem corridas.
6. Há **uma só região paralela** para toda a simulação (l.279). As threads nascem uma vez.
7. Dentro dela, cada fase é um `omp for` (órfão, em `run_phase`) com `nowait`, seguido de `omp barrier` explícita.
8. O escalonamento escolhe-se sem recompilar (`OMP_SCHEDULE`) ou com `PARTICAO=adaptativa`.
9. A versão sequencial é o **mesmo ficheiro** compilado sem `-fopenmp` (os pragmas são ignorados).
10. O programa mede o tempo só da simulação (l.374-376) e o tempo de trabalho de cada thread.

```
           threads 0..T-1 (todas correm este ciclo, região paralela única)

 geração g:
   buffers:      cur = a        next = b
                 +---------+    +---------+
                 |    a    |    |    b    |
                 +---------+    +---------+
   FASE COELHOS: cada thread calcula as suas linhas:  next[x][y] = new_cell(cur, ..., RABBIT)
        ---------------- barreira (l.270) ----------------   todas as linhas de b escritas
   troca:        cur = b        next = a        (l.290, ponteiros privados de cada thread)
   FASE RAPOSAS: cada thread calcula as suas linhas:  next[x][y] = new_cell(cur, ..., FOX)
        ---------------- barreira (l.270) ----------------
   troca:        cur = a        next = b        (l.292) -> o estado final de cada geração volta a estar em a
 geração g+1: repete
```

Duas trocas por geração: no fim o estado está sempre em `a` (comentário l.273-274), por isso `main` imprime `a` (l.380).

---

## 2. A versão final, função a função (pela ordem do ficheiro)

### 2.1 Tipos e globais (l.23-48)

| Linhas | O que é | Porquê |
|---|---|---|
| 23 | `EMPTY, ROCK, RABBIT, FOX` | tipo de célula |
| 24 | `STAY, MOVE, EAT, DIE` | o que um animal faz numa fase |
| 29 | `ANIMAL_COST = 5` | peso de um animal na partição adaptativa (ver 4b) |
| 31-35 | `Cell` | `proc_age` = gerações desde que nasceu/procriou; `hunger` = só raposas |
| 40-41 | `DX, DY` | ordem **Norte, Este, Sul, Oeste** (o "sentido dos ponteiros do relógio" do enunciado) |
| 44 | parâmetros do input | escritos só na leitura, depois só lidos pelas threads |
| 46-48 | `row_cost`, `busy`, `adaptive` | partição adaptativa e tempo de trabalho por thread |

Regra do enunciado: "start numbering from 0 the possible P cells ... clockwise order (north, east, south and west)". É `DX/DY`.

### 2.2 Funções de apoio (l.53-112)

- `thread_id`, `team_size`, `max_threads`, `now` (l.53-90): embrulham `omp_get_thread_num`, `omp_get_num_threads`, `omp_get_max_threads`, `omp_get_wtime`. Sem OpenMP devolvem 0, 1, 1 e `clock()`. É o que permite compilar o mesmo código sem `-fopenmp`.
- `inside(x,y)` (l.93): está dentro da grelha? Fora da grelha não há vizinho.
- `gen_proc_of(type)` (l.99): `GEN_PROC_RABBITS` ou `GEN_PROC_FOXES` conforme a espécie.
- `animals_in_row` (l.105): conta coelhos e raposas numa linha. Só serve para a partição adaptativa.

### 2.3 Regras do enunciado (l.116-218)

**`choose_neighbour`** (l.118-129). Percorre N, E, S, O; guarda em `options[]` os vizinhos dentro da grelha com o tipo `want`; se `p == 0` devolve -1; senão devolve `options[(gen + x + y) % p]`.
Enunciado: "the adjacent cell to be chosen is determined by (G+X+Y) mod P". O P é o número de opções válidas, e a numeração começa em 0 pela ordem do relógio.

**`animal_action`** (l.134-145). Decide a ação do animal em (x,y) com base **só em `grid` (= `cur`)**.
- Raposa (l.136-142): primeiro tenta um coelho vizinho -> `EAT`. Se não há, `hunger + 1 >= GEN_FOOD_FOXES` -> `DIE`.
- Depois (coelho ou raposa viva): tenta uma célula vazia -> `MOVE`, senão `STAY` (l.143-144).
- Enunciado: "Foxes die after not finding a rabbit to eat and before attempting to move themselves to an empty adjacent cell". É por isso que o `DIE` está **entre** o `EAT` e o `MOVE`.
- Rochas: nunca são `want`, por isso ninguém as escolhe ("no animal can occupy its space").

**`after_action`** (l.150-160). Estado do animal depois de agir.
- Se se mexeu (`MOVE` ou `EAT`) e `proc_age >= gen_proc_of(type)`: procria, `proc_age = 0`. Senão `proc_age++` (l.152-156).
- Raposa: `hunger = 0` se comeu, senão `hunger + 1` (l.157-158).
- Enunciado: "Whenever a rabbit reaches such age and makes a move, it leaves in its last position a new rabbit and both rabbits' procreation age is set to zero".

**`left_behind`** (l.164-173). O que fica na célula que o animal deixou.
- `STAY`: ele próprio, já envelhecido (l.168-169).
- `DIE`, ou mexeu-se sem idade para procriar: `EMPTY` (l.170-171).
- Mexeu-se e procriou: um filho `{type, 0, 0}` (l.172).

**`wins(a, b)`** (l.178-183). Conflito: ganha a maior `proc_age`; em empate ganha a menor `hunger`.
Enunciado: "only the one with the older procreation age is kept ... If there are two or more foxes with the same procreation age, we keep the least hungry fox". Para coelhos `hunger` é sempre 0, por isso o desempate nunca decide nada. Num empate total os dois animais são iguais, por isso tanto faz qual fica.
Atenção: comparam-se as idades **já atualizadas** (as de `after_action`), como no exemplo do enunciado (decisão verificada em `docs/explicacao-e-decisoes.md`, secção "Interpretação verificada").

**`best_incoming`** (l.187-202). O coração do pull. Para a célula (x,y): percorre os 4 vizinhos da espécie `species`; para cada um **recalcula** `animal_action` (l.194); se esse vizinho escolheu **esta** célula (`dest == x*C + y`, l.195), cria o candidato com `after_action` e fica com o melhor segundo `wins` (l.196-198).

**`new_cell`** (l.205-218). Novo conteúdo de (x,y) nesta fase. Três casos:
1. A célula tem um animal da espécie que se move (l.208): o animal age e deixa algo -> `left_behind`.
2. A célula está vazia, ou (fase das raposas) tem um coelho (l.212): pode chegar alguém -> `best_incoming`. Se chega uma raposa a um coelho, o coelho é comido (devolve-se a raposa, l.214-215).
3. Qualquer outro caso (rocha, a outra espécie, ninguém chegou): fica como estava (l.217).

#### Exemplo concreto do pull

Grelha 4x4, geração G = 0, `GEN_PROC_RABBITS = 5`. A célula (2,2) está vazia. Há dois coelhos vizinhos, **A** em (1,2) (a Norte) e **B** em (2,1) (a Oeste). Rochas em (0,2), (1,1), (1,3), (2,0), (3,1), de modo que cada coelho só tem **uma** opção de movimento: (2,2). Idades: A tem `proc_age = 3`, B tem `proc_age = 1`.

```
        col 0   1   2   3
 lin 0:   .     .   #   .
 lin 1:   .     #   A   #        # = rocha
 lin 2:   #     B   _   .        _ = a célula (2,2), vazia
 lin 3:   .     #   .   .
```

Quem decide é a célula (2,2), em `new_cell` (caso 2) -> `best_incoming`. Percorre N, E, S, O:

| Vizinho | `animal_action` | Escolhe (2,2)? | Candidato (`after_action`) |
|---|---|---|---|
| N = (1,2) = A | 1 opção (S), `(0+1+2) % 1 = 0` -> (2,2) | sim | A com `proc_age = 3+1 = 4` (3 < 5, não procria) |
| E = (2,3) | vazio | não conta | |
| S = (3,2) | vazio | não conta | |
| O = (2,1) = B | 1 opção (E), `(0+2+1) % 1 = 0` -> (2,2) | sim | B com `proc_age = 1+1 = 2` |

Primeiro candidato: `best` fica A (l.197, `best.type == EMPTY`). Segundo: `wins(B, A)` compara 2 com 4 -> falso, fica A (l.197-198). Resultado: `next[2][2] = A (idade 4)`. B "morreu" sem ninguém a matar: simplesmente nenhuma célula o escreve. As células (1,2) e (2,1) são calculadas por **outras** chamadas de `new_cell` (caso 1): `left_behind` devolve `EMPTY` (mexeram-se sem procriar).

Repare-se que nenhuma thread escreveu na célula de outra: cada uma só escreveu `next[x][y]` da sua célula.

Nota sobre a idade: se A tivesse `proc_age = 5`, `after_action` poria-a a 0 (procria, deixa um filho em (1,2)) e então B (idade 2) ganhava. Compara-se a idade **depois** de agir.

### 2.4 Divisão do trabalho (l.224-295)

**`process_row`** (l.224-230). Calcula a linha x inteira de `next` com `new_cell`. Na fase das raposas e em modo adaptativo, guarda o custo da linha: `row_cost[x] = C + 5 * animais_na_linha(next)` (l.228-229). É a última fase da geração, por isso o custo reflete o estado final dela.

**`first_row(part, parts)`** (l.235-246). Primeira linha da parte `part`. Soma o custo total, calcula `target = total * part / parts` e avança linhas até a soma acumulada chegar a `target`. `long long` porque `total * part` pode não caber em 32 bits (em Windows `long` tem 32).

**`run_phase`** (l.253-271). Uma fase, chamada por **todas** as threads.
- Modo adaptativo (l.256-258): cada thread faz as linhas `[first, last)`.
- Modo normal (l.259-265): `#pragma omp for schedule(runtime) nowait` reparte as linhas.
- `busy[thread_id()] += now() - start` (l.267): tempo de trabalho **sem** a espera.
- `#pragma omp barrier` (l.270): ninguém começa a fase seguinte antes de todas as linhas desta estarem escritas.

**`simulate`** (l.275-295). `#pragma omp parallel` (l.279). Dentro: `cur`, `next` e `tmp` são variáveis locais do bloco, logo **privadas** de cada thread (l.281). Todas fazem as mesmas trocas pela mesma ordem, por isso estão sempre de acordo sobre qual é `cur`. No modo adaptativo, no início de cada geração cada thread calcula as suas fronteiras (l.285-288) a partir de `row_cost`.

### 2.5 Entrada e saída (l.300-386)

- `type_from_name` (l.300): "ROCK/RABBIT/FOX" -> tipo; -1 se inválido.
- `read_world` (l.310-331): lê os 7 parâmetros (l.313-314), `calloc` dos dois buffers (tudo `EMPTY`, idades 0; l.316-317), lê os N objetos (l.321-327), e calcula o `row_cost` inicial (l.328-329) para a primeira geração adaptativa.
- `print_world` (l.334-345): escreve no formato do input com `N_GEN = 0` e só as células não vazias, por linha e coluna. Corresponde ao output do enunciado.
- `print_load` (l.349-360): em `stderr`, tempo de trabalho de cada thread e `max/média`.
- `main` (l.362-386): ler -> `PARTICAO` (l.369) -> `simulate` medido (l.374-376) -> `Tempo: ... ms` em stderr (l.378) -> `print_load` -> `print_world(a)`. Só a simulação é cronometrada ("excluding I/O" do enunciado).

### 2.6 Ordem em que o programa corre (resumo)

`main` -> `read_world` -> `simulate` -> (região paralela) para cada geração: [`first_row` se adaptativo] -> `run_phase(RABBIT)` -> `process_row` -> `new_cell` -> `animal_action`/`best_incoming`... -> barreira -> troca -> `run_phase(FOX)` -> barreira -> troca -> fim da região -> `print_load` -> `print_world`.

---

## 3. A paralelização

| Peça | Onde | Slides | Porquê |
|---|---|---|---|
| Região paralela única | l.279 | p.23 | threads criadas uma vez, não 2 x N_GEN vezes |
| `omp for` órfão | l.263 (dentro de `run_phase`, chamada de dentro da região em l.289/291) | p.70 | o `omp for` liga-se à equipa criada em `simulate` |
| `nowait` | l.263 | p.29-30 | tira a barreira implícita para podermos medir o trabalho antes de esperar |
| `omp barrier` | l.270 | p.51 | repõe a sincronização |
| `schedule(runtime)` | l.263 | p.31-33, 66 | escolhe-se com `OMP_SCHEDULE`, sem recompilar |

### 3.1 `nowait` + `barrier` é equivalente à barreira implícita

Um `omp for` normal acaba com uma barreira implícita. Aqui: `omp for nowait` (sem barreira) -> medir `busy` -> `omp barrier` (a mesma barreira, depois). O resultado é o mesmo; a única diferença é que `now() - start` (l.267) fica **antes** da espera, por isso `busy` mede só trabalho.
Aviso das aulas (`docs/tecnicas-das-aulas.md`): `nowait` **sozinho** entre as fases seria um erro (as raposas leem os coelhos já movidos). Aqui nunca está sozinho: a barreira vem logo a seguir.

### 3.2 Porque não há corridas (data races)

| Dados | Quem escreve | Quem lê | Porque é seguro |
|---|---|---|---|
| `next[x*C+y]` | só a thread dona da linha x (cada linha tem um só dono em cada fase) | depois da barreira, serve de `cur` | duas threads nunca escrevem a mesma célula |
| `cur` | ninguém durante a fase | todas | só leituras; ninguém escreve |
| `row_cost[x]` | a thread dona da linha x, na fase das raposas (l.229) | todas, no início da geração seguinte (l.286-287, via `first_row`) | entre a escrita e a leitura há a barreira de l.270 |
| `busy[t]` | só a thread `t` | `main`, depois da região | cada thread só toca no seu índice |
| parâmetros globais | `read_world` | todas | escritos antes da região paralela |
| `cur`, `next`, `tmp` | cada thread, nos seus ponteiros privados | idem | são locais dentro do bloco `parallel` |

Em `cur` e `next` há uma dependência importante: a fase seguinte lê o que a anterior escreveu. A barreira de l.270 garante que está tudo escrito antes de alguém ler. Este é o argumento das aulas sobre remover a anti-dependência com um segundo array (p.73-79).

No modo adaptativo, todas as threads calculam `first_row(t)` e `first_row(t+1)` com o mesmo `row_cost` (ninguém o escreve nesse momento), por isso as partes são consecutivas e **não se sobrepõem**: o `last` da thread t é igual ao `first` da t+1.

### 3.3 Determinismo (o resultado não depende do número de threads)

- Cada célula de `next` é função **só** de `cur`, de `gen` e das coordenadas (x,y). Não depende de quem a calcula nem da ordem.
- O escalonamento só muda **quem** calcula cada linha, não **o que** calcula.
- Os conflitos resolvem-se com `wins`, que é uma ordem total sobre o estado do animal; a ordem de visita dos vizinhos (N, E, S, O) é fixa.
- Nada usa números aleatórios nem reduções de vírgula flutuante.
- Verificação: `tests/correr_testes.sh` compara o output com `tests/casos/*.out` para cada número de threads de `scripts/config.sh`; a sequencial dá o mesmo output.

---

## 4. As ideias "criativas" e como as defender

### (a) Região paralela única

Antes (versão `regioes`): dois `parallel for` por geração, ou seja 2 x N_GEN criações/despertares de equipa. Agora: um `parallel` só. A comparação está em `versoes/ecosystem_regioes.c` (l.1-10 explicam). Resultado preliminar: `regioes` é mais lenta que a final (ver 5).
Defesa: "O trabalho é o mesmo; só tirámos o custo de abrir e fechar a região 20000 vezes."

### (b) Partição adaptativa

- Ideia: o custo de uma linha não é constante; linhas com animais custam mais. Em vez de dar o mesmo número de linhas a cada thread, dá-se o mesmo **custo**.
- Estimativa de custo: `C + 5 * animais` por linha (l.229; `ANIMAL_COST` l.29). A base `C` é o custo de examinar as células vazias; cada animal pesa cerca de 5 células porque o seu destino é calculado pela própria célula e pelos 4 vizinhos (pull). **É uma estimativa, não foi medida** (comentário l.26-28); importa a proporção entre linhas cheias e vazias.
- Usa o custo da geração anterior (a distribuição dos animais muda devagar).
- `first_row` (l.235-246): `target = total * part / parts`; avança até `sum >= target`. Cobre todas as linhas sem sobreposição porque (1) `first_row(0, T)` dá 0, (2) `first_row(T, T)` dá R (como cada linha custa pelo menos `C > 0`, a soma só atinge o total na última linha) e (3) o `last` da parte t e o `first` da parte t+1 são a **mesma chamada** `first_row(t+1, T)`.
- Custo: cada thread percorre as R linhas duas vezes por geração (O(R)), o que é pouco face a R x C.
- Resposta curta ao professor: "O enunciado diz que soluções adaptativas são mais eficientes; esta é adaptativa em tempo de execução e não precisa de locks."

### (c) Tempo de trabalho por thread e desequilíbrio

`busy[t]` acumula `now() - start` (l.255, 267) à volta do trabalho (sem a espera na barreira). `print_load` (l.349-360) imprime os tempos e `max / média`. 1.00 = perfeitamente equilibrado; 1.30 = a thread mais lenta fez 30% mais do que a média. Serve para **explicar com números** qual escalonamento equilibra melhor.

### (d) `-O3`

`Makefile` l.7-8: `-O3` foi medido como cerca de 17% mais rápido que `-O2` no input200x200, sem mudar o código. É só uma flag, não complica nada.

### (e) A escada de versões (`versoes/`)

Todas dão o mesmo output que a final. Cada uma muda **uma coisa**.

| Versão | O que muda | Barreiras por geração | O que mostra |
|---|---|---|---|
| `final` (`ecosystem.c`) | pull, região única, 1 barreira por fase | 2 | referência |
| `regioes` | dois `parallel for` por geração (sem região única) | 2 (implícitas), mais criar/fechar equipa | ganho da região única |
| `critical` | **push**: cada animal escreve-se no destino dentro de `omp critical` (l.166-167, `put_at_dest` l.149) | 2 passos por fase (cópia + animais) | custo de serializar com `critical` |
| `faixas` | push **sem locks**: faixas de altura `H >= 2`, primeiro as pares, depois as ímpares | 3 por fase = 6 | o outro caminho sem locks; cada animal calcula o destino 1 vez |
| `intencoes` | pull em dois passos: (a) cada animal calcula o destino uma vez em `dest[]/action[]`; (b) pull lê esses arrays | 2 por fase = 4 | menos cálculo repetido, mais barreiras e memória |

Pormenores a saber:
- `critical`: copia `cur` para `next` sem os animais da espécie; depois cada animal escreve a sua célula (só ele) e o destino dentro do `critical`. O `critical` serializa todos os movimentos (comentário l.1-13).
- `faixas`: um animal na linha x só escreve nas linhas x-1, x, x+1. Duas faixas da mesma paridade têm entre elas uma faixa com `H >= 2` linhas, por isso as zonas de escrita não se tocam. Pares e ímpares nunca correm ao mesmo tempo (barreira). Prova no comentário do ficheiro, l.15-23.
- `intencoes`: na final o destino de um animal calcula-se até 5 vezes por fase (a própria célula e as 4 vizinhas). Esta versão calcula 1 vez, e paga uma barreira extra (comentário l.5-14).
- Estas versões não têm partição adaptativa nem tempo por thread (para ficarem simples).

### (f) Afinidade, política de espera, escalabilidade forte e fraca

Só nas medições, sem código (variáveis de ambiente):
- `OMP_PROC_BIND` / `OMP_PLACES`: onde ficam as threads (juntas `close`, espalhadas `spread`; em cores ou em threads de hardware). `medir_noite.sh` (E3) mede `close/spread x cores/threads` com 8 e 16 threads no input200x200. Não está nos slides (referência: OpenMP 5.2, secções 6.1 e 6.2).
- `OMP_WAIT_POLICY`: se as threads em espera dormem ou ficam a rodar. Neste PC `active` não mudou nada.
- Escalabilidade **forte**: o mesmo problema com mais threads (E4: 800x800 e 1600x1600). **Fraca**: o problema cresce com as threads (`tests/grandes/`). Ver `medir_noite.sh`, linhas 16-17 do cabeçalho.
- Neste PC (Windows, libgomp) a afinidade não é suportada; nas máquinas Linux deve ser testada.

---

## 5. Resultados preliminares (neste PC)

Máquina: Ryzen 7 5800X3D, 8 cores / 16 threads, Windows, MSYS2 gcc 16. **Uma corrida de cada.** Servem para perceber o comportamento; os definitivos vêm das medições da noite (`resultados/resumo_noite.txt`) e das máquinas Linux.

### 5.1 Versão final em input200x200 (segundos)

| Modo | 1T | 4T | 8T | 16T |
|---|---|---|---|---|
| `OMP_SCHEDULE=static` | 14.8 | 5.4 | 3.7 | 4.3 |
| `dynamic,1` | | 4.8 | 3.2 | 5.8 |
| adaptativa | | 4.8 | 3.5 | 3.9 |
| sequencial (`ecosystem_seq`) | ~14.9 | | | |

Com `static` (T1 = 14.8 s), calculado por nós a partir da tabela:

| p | S = T1/Tp | E = S/p | Karp-Flatt e = (1/S - 1/p) / (1 - 1/p) |
|---|---|---|---|
| 4 | 2.74 | 0.69 | 0.15 |
| 8 | 4.00 | 0.50 | 0.14 |
| 16 | 3.44 | 0.22 | 0.24 |

### 5.2 Versões em input200x200 (`dynamic,1`, segundos)

| Versão | 1T | 4T | 8T | 16T |
|---|---|---|---|---|
| `faixas` | 5.2 | 3.6 | 5.5 | 12.0 |
| `intencoes` | 12.4 | 4.8 | 4.5 | 10.0 |
| `regioes` | 19.2 | 6.6 | 4.8 | 5.3 |

`critical` em `input100x100_unbal01` com 8T: ~7.0 s, contra ~1.5 s da final.

### 5.3 Custo de uma barreira (`scripts/custo_barreira.c`)

| Threads | 2 | 4 | 8 | 16 |
|---|---|---|---|---|
| µs por barreira | 14 | 29 | 55 | 110 |

Cresce linearmente com as threads (libgomp em Windows). Em Linux costuma ser da ordem de 1-2 µs (a confirmar nas máquinas Linux). `OMP_WAIT_POLICY=active` não muda. O programa mede 50000 barreiras seguidas sem trabalho (l.14-23 do ficheiro) e divide.

### 5.4 Interpretação (o que explicar)

1. Os testes têm **10000 gerações** em grelhas pequenas. Cada geração tem pouco trabalho, por isso o **custo fixo das barreiras domina** quando há muitas threads.
2. Conta simples com 16 threads: 110 µs x 2 barreiras x 10000 gerações = **2.2 s** só em barreiras da versão final. É mais de metade do tempo de 4.3 s.
3. Por isso 16T é pior que 8T: não é um erro, é custo de sincronização. Há ainda o SMT (16 threads em 8 cores físicos). O Karp-Flatt acompanha: `e` ~0.15 até 8T (constante) e sobe para 0.24 em 16T -> cresce o custo de sincronização, não é só "pouco paralelismo".
4. **Amdahl:** dentro do tempo medido não há uma parte sequencial grande (só `first_row` no modo adaptativo, que é O(R)). A leitura e a escrita ficam fora do cronómetro. O que limita é custo de barreiras, desequilíbrio entre threads, memória e SMT, não a fração sequencial clássica. Mesmo assim uma fração `e` ~0.15 equivale a um teto de speedup perto de 1/0.15 ~ 6.7 (leitura de Amdahl, para explicar a ordem de grandeza).
5. **Barreiras por geração:** final 2, `intencoes` 4, `faixas` 6. Com 16T e só o custo das barreiras: final ~2.2 s, `intencoes` ~4.4 s, `faixas` ~6.6 s (110 µs x nº x 10000). Isto bate com a ordem pela qual as versões pioram aos 16T (4.3, 10.0, 12.0 s). São contas de ordem de grandeza.
6. `faixas` faz ~3x **menos trabalho** (push: só os animais trabalham; no pull cada célula vazia examina os 4 vizinhos e o destino de um animal é calculado até 5 vezes). Com **1 thread** ganha (5.2 s contra 14.8 s da final). Com muitas threads perde, porque tem 3x mais barreiras. Neste PC as barreiras são caras; em Linux, com barreiras baratas, pode ser diferente. **A versão final escolhe-se com os dados das máquinas Linux** (decisão ainda por tomar).
7. `regioes` (uma região por fase, 2 por geração) é mais lenta que a final, o que mostra o ganho da região única.
8. `critical` ~7.0 s contra ~1.5 s da final (8T, unbal01): o `critical` serializa os movimentos.

---

## 6. Perguntas prováveis (resposta curta)

**1. Porque não há data races?**
Cada célula de `next` é escrita por uma só thread; `cur` só é lido durante a fase. Entre fases há barreira (l.270). `row_cost` e `busy` têm um dono cada. Ver tabela em 3.2.

**2. Onde estão as barreiras?**
Uma no fim de cada fase (`omp barrier`, l.270), logo 2 por geração. Mais o fim implícito da região paralela (l.279-294). Não há mais pontos de sincronização.

**3. Porque o resultado não depende do número de threads?**
O valor de cada célula só depende de `cur`, `gen` e (x,y), não de quem a calcula nem da ordem. O escalonamento muda quem calcula, não o quê. Os conflitos resolvem-se com `wins`, que é determinística. Os testes confirmam, para todos os `OMP_NUM_THREADS`.

**4. Porque esta divisão do trabalho (por linhas)?**
Decomposição de domínio em linhas contíguas: acesso contíguo à memória, e a comunicação é só com os vizinhos N/S (e E/O dentro da própria linha). Com pull, as linhas de fronteira leem-se de `cur`, que ninguém escreve, por isso não é preciso "sincronizar com workers vizinhos" além da barreira.

**5. O que limita o speedup?**
Em grelhas pequenas com 10000 gerações, o custo das barreiras (2 por geração) cresce com as threads (14 a 110 µs, de 2 a 16T, neste PC). Há também desequilíbrio de carga, memória partilhada e SMT. Karp-Flatt: `e` sobe com p -> custo de sincronização.

**6. Porque `nowait` seguido de `barrier`? Não é o mesmo que sem `nowait`?**
É equivalente quanto à sincronização. A diferença é só medir o tempo de trabalho antes de esperar (l.267). `nowait` sozinho seria um erro; aqui a barreira vem logo a seguir.

**7. O que é um `omp for` órfão?**
Um `omp for` que está numa função (`run_phase`) chamada de dentro de uma região paralela (p.70). Liga-se à equipa dessa região. Se `run_phase` fosse chamada fora de uma região, correria sem paralelismo.

**8. Porque não usam locks nem `critical`?**
Porque o pull torna-os desnecessários: cada célula escreve só a si própria. Fizemos a versão `critical` só para comparar e é muito mais lenta (~7.0 s contra ~1.5 s, 8T, unbal01).

**9. O que é a partição adaptativa e como cobre as linhas sem sobreposição?**
Fronteiras escolhidas por custo estimado (`C + 5 x animais`), não por número de linhas. Cobre tudo sem sobrepor porque o fim da parte t e o início da parte t+1 são a mesma chamada `first_row(t+1, T)`, e `first_row(0)=0` e `first_row(T)=R`. Os 5 são uma estimativa, não medida.

**10. Porque 16 threads é pior que 8?**
Barreiras mais caras (110 µs a 16T contra 55 µs a 8T, medido) e 16 threads em 8 cores físicos (SMT). Só as barreiras da final somam ~2.2 s a 16T, num total de 4.3 s. Em Linux pode ser diferente (a confirmar).

**11. Porque a sequencial é o mesmo código sem `-fopenmp`?**
Os pragmas são ignorados (o `Makefile` usa `-Wno-unknown-pragmas`, l.17) e as funções de apoio (l.53-90) devolvem 0/1/1 e `clock()`. Assim o speedup compara exatamente o mesmo algoritmo e não há risco de a sequencial ser outra coisa.

**12. Pull ou push? Qual o compromisso?**
Pull: sem locks e determinístico, mas há trabalho repetido (o destino de um animal calcula-se até 5 vezes) e cada célula vazia olha para 4 vizinhos. Push: cada animal calcula o destino 1 vez e só os animais trabalham, mas dois animais podem escrever a mesma célula, o que pede `critical`/locks (lento) ou faixas pares/ímpares (mais barreiras). Medimos as duas.

**13. Porque uma região paralela só?**
Criar a equipa 2 x N_GEN vezes tem custo. Uma só região cria as threads uma vez. Medido contra `regioes`: a final é mais rápida.

**14. Porque os ponteiros `cur`/`next` são privados e não há problema?**
Estão declarados dentro do bloco paralelo (l.281), por isso cada thread tem os seus. Todas fazem as mesmas trocas na mesma ordem, e a barreira impede que uma avance uma fase à frente das outras.

**15. E o `schedule(runtime)`?**
Deixa escolher `static`, `static,k`, `dynamic,k`, `guided` por `OMP_SCHEDULE`, sem recompilar. `dynamic` ajuda quando o custo por linha varia (p.33). O modo adaptativo é alternativo (`PARTICAO=adaptativa`, sem `omp for`).

**16. Porque o `omp for` não aparece no modo adaptativo?**
Cada thread calcula a sua faixa de linhas à mão (l.257-258). Como `adaptive` é igual em todas as threads, todas seguem o mesmo ramo, e a barreira (l.270) é encontrada por todas, como o OpenMP exige.

**17. Porque comparam as idades depois de `after_action`?**
É a interpretação que reproduz o exemplo do enunciado e os ficheiros de teste (`docs/explicacao-e-decisoes.md`, "Interpretação verificada").

---

## 7. Como correr

Em Linux: `make`. Em Windows (Git Bash + MSYS2): `mingw32-make`. Gera `ecosystem` (paralelo) e `ecosystem_seq` (sem OpenMP). `make versoes` gera as versões de `versoes/`. Compila com `-std=c99 -O3 -Wall -Wextra` sem avisos.

```
# correr um input (stdin -> stdout; tempo e carga em stderr)
OMP_NUM_THREADS=8 ./ecosystem < tests/casos/input200x200.in > saida.txt

# escalonamento
OMP_SCHEDULE=dynamic,1 OMP_NUM_THREADS=8 ./ecosystem < tests/casos/input200x200.in > saida.txt

# partição adaptativa (ignora OMP_SCHEDULE)
PARTICAO=adaptativa OMP_NUM_THREADS=8 ./ecosystem < tests/casos/input200x200.in > saida.txt

# testes de correção (compara com tests/casos/*.out, para cada nº de threads de scripts/config.sh)
make && tests/correr_testes.sh

# data races (só Linux, ThreadSanitizer)
scripts/verificar_corridas.sh

# medições da noite (Git Bash, PC livre)
mingw32-make && mingw32-make versoes && scripts/medir_noite.sh
```

- `stderr` mostra `Tempo: <ms> ms`, `Trabalho por thread (ms): ...` e `Desequilibrio (max/media): ...`.
- `scripts/medir_noite.sh` corre as experiências E1 (escalonamentos), E2 (escada de versões), E3 (afinidade), E4 (escalabilidade forte e fraca). Ensaio rápido: `ENSAIO=1 scripts/medir_noite.sh`.
- Resultados: pasta `resultados/noite_<data>/` (um CSV por configuração) e o resumo em `resultados/resumo_noite.txt`.
- Medir o custo de uma barreira: compilar `scripts/custo_barreira.c` com `-fopenmp` e correr com `OMP_NUM_THREADS=N` (o `medir_noite.sh` já o faz).
- Número de threads: sempre por `OMP_NUM_THREADS`, nunca por argumento do programa.
