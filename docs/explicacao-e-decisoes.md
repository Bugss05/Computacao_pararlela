# Trabalho II: Simulação de Ecossistema (raposas e coelhos)

Explicação do enunciado ([enunciado.md](enunciado.md)) e das decisões que temos de tomar, com uma recomendação para cada uma.
Recomendações alinhadas com os slides das teóricas (resumo em [tecnicas-das-aulas.md](tecnicas-das-aulas.md)).
Confirmadas por pesquisa de projetos parecidos e literatura em [pesquisa-tecnicas.md](pesquisa-tecnicas.md).
Critério para todas as recomendações: **código simples que se consegue explicar linha a linha na apresentação**.

---

## Decisões tomadas (Afonso, 11 dez 2026)

| # | Decisão | Estado |
|---|---|---|
| D1 | **OpenMP** (obrigatório) | Fechado |
| D2 | **C**, `makefile` com `gcc -O2 -fopenmp`, executável `ecosystem` | Fechado |
| D3 | Array 1D de `Cell` + **dois buffers** | Fechado (recomendação) |
| D4 | Formulação **pull**, sem locks | Fechado (recomendação) |
| D5 | Divisão por linhas. **Atualizado a 12 dez:** uma só região `parallel` para toda a simulação, `omp for` órfão por fase, `nowait` + `barrier` explícita para medir o trabalho por thread (a versão com dois `parallel for` por geração fica em `versoes/` para comparar) | Fechado |
| D10 | **Partição adaptativa** (`PARTICAO=adaptativa`): fronteiras de linhas escolhidas por custo estimado (C + 5 x animais por linha, da geração anterior), comparada com `static`/`dynamic`/`guided` | Fechado (12 dez) |
| D11 | **Tempo de trabalho por thread e desequilíbrio** (máx/média) em stderr, para explicar o balanceamento com números | Fechado (12 dez) |
| D12 | **Escada de versões** em `versoes/`: regioes, critical (push + `critical`), faixas (push sem locks), intencoes (pull em 2 passos); afinidade e escalabilidade forte/fraca só nas medições | Fechado (12 dez) |
| D13 | `-O3` em vez de `-O2` (~17% mais rápido no input200x200, medido) | Fechado (12 dez) |
| D6 | `schedule(runtime)` + `OMP_SCHEDULE` para comparar static / dynamic / guided | Fechado (recomendação) |
| D7 | Medição com registo da máquina e da carga, rondas intercaladas, mediana e dispersão; scripts configuráveis porque as máquinas ainda não estão confirmadas (hipótese: Lab8) | Fechado (recomendação) |
| D8, D9 | Testes por `diff` e seq = paralelo; relatório com S, E, Karp-Flatt e Foster | Fechado (recomendação) |

**Alternativas guardadas para as experiências de speedup** (versões intermédias que o enunciado convida a comparar com a final):
- versão **push com locks/`critical`**, para mostrar o custo da sincronização face ao pull (só se houver tempo, depois da versão final estar correta e medida);
- os vários **escalonamentos** (`static`, `static,k`, `dynamic,k`, `guided`), sem custo de código graças ao `schedule(runtime)`;
- **máquina calma vs carregada**, para mostrar o efeito do balanceamento dinâmico.

---

## 0. Atenção ao prazo

| Data | O quê |
|---|---|
| **Domingo, 13 dez 2026** | Entrega do ZIP (código + makefile + relatório PDF até 5 páginas) |
| 15 a 18 dez | Apresentação oral |

Faltam cerca de **2 dias**. Isto pesa em todas as decisões abaixo: preferir sempre a opção que dá menos código e menos risco.

---

## 1. O que é para fazer, em poucas palavras

1. Ler do `stdin` um mundo (grelha R x C) com rochas, coelhos e raposas.
2. Simular `N_GEN` gerações segundo regras fixas.
3. Escrever no `stdout` o estado final, no mesmo formato da entrada.
4. Fazer isto **primeiro em sequencial** e **depois em paralelo** para memória partilhada (Pthreads, OpenMP, ou processos com memória partilhada).
5. Medir tempos (em ms, sem contar I/O) com 1, 2, 4, 8 e 16 workers e calcular speedups.
6. Entregar: código, `makefile` que gera o executável `ecosystem`, e relatório PDF.

A nota valoriza explicitamente **legibilidade e estrutura do código**.

---

## 2. As regras, explicadas

### Cada geração tem duas fases, sempre por esta ordem
1. **Fase dos coelhos**: todos os coelhos mexem-se "ao mesmo tempo".
2. **Fase das raposas**: todas as raposas mexem-se "ao mesmo tempo", já a ver os coelhos nas posições novas.

"Ao mesmo tempo" é a frase mais importante do enunciado: o resultado **não pode depender da ordem** em que percorremos a grelha. Na prática isto quer dizer que cada fase **lê o estado antigo e escreve num estado novo** (dois buffers). É também isto que torna o problema paralelizável.

### Escolha da célula vizinha (igual para todos)
- Listam-se as células possíveis pela ordem **Norte, Este, Sul, Oeste**, só as que cumprem a condição (vazia, ou com coelho no caso da raposa que quer comer). Sejam P células.
- Escolhe-se a de índice `(G + X + Y) mod P`, onde G é a geração atual (começa em 0) e (X, Y) = (linha, coluna) do animal.
- Se P = 0, o animal fica parado.

### Coelhos
- Tentam ir para uma vizinha **vazia** (vazia no estado do início da fase).
- Se puderem procriar (idade de procriação ≥ `GEN_PROC_RABBITS`) **e se mexerem**, deixam um coelho novo na posição antiga e ambos ficam com idade 0.
- Caso contrário a idade de procriação aumenta 1.

### Raposas
1. Se há coelho vizinho: vai para lá e come-o (fome volta a 0).
2. Se não há: a fome aumenta 1 e, se chegou a `GEN_FOOD_FOXES`, **morre** (antes de tentar mexer-se).
3. Se não morreu: tenta ir para uma vizinha vazia; senão fica parada.
4. Procriação igual aos coelhos (só se se mexeu).

### Rochas
Nunca se mexem, ninguém entra.

### Conflitos (dois animais querem a mesma célula)
- **Coelhos**: fica o de maior idade de procriação, os outros morrem.
- **Raposas**: fica a de maior idade de procriação; em empate, a menos esfomeada. As outras morrem.
- Uma raposa que entra numa célula com coelho come-o (o coelho desaparece).

### Interpretação verificada
Escrevi um protótipo rápido (só para verificação, não é para entregar) com a interpretação acima, incluindo estes detalhes:
- a idade comparada nos conflitos é a **já atualizada** (0 se acabou de procriar, idade+1 caso contrário);
- a fome comparada também é a já atualizada (0 se comeu).

O protótipo reproduz **exatamente as 6 gerações do exemplo do enunciado** e o output final. Ainda assim, só há um exemplo no texto: **precisamos dos ficheiros de teste** ("click here" no enunciado) para confirmar casos que o exemplo não cobre, e para ver por que ordem os objetos devem ser impressos no output (no exemplo a ordem de varrimento linha a linha coincide com o esperado).

---

## 3. Decisões a tomar (com recomendação)

### D1. Modelo de programação: OpenMP, Pthreads ou processos?

| Opção | Prós | Contras |
|---|---|---|
| **OpenMP** | Paralelizar um ciclo é uma linha (`#pragma omp parallel for`); barreiras implícitas; fácil mudar o escalonamento (`static`, `dynamic`, `guided`) para estudar balanceamento de carga | Esconde parte do que acontece (é preciso saber explicar o que o pragma faz) |
| Pthreads | Controlo total, mostra que se percebe threads e barreiras | Muito mais código: criar threads, dividir trabalho à mão, `pthread_barrier_t`, passar argumentos |
| Processos + memória partilhada | | O mais complexo; sem vantagem aqui |

**Recomendação: OpenMP.** Com 2 dias e um professor que lê o código, é a opção com menos linhas e menos bugs. **Os slides confirmam:** Pthreads é dado, mas não há barreira pronta nos slides, o que daria muito mais código para o mesmo resultado (ver [tecnicas-das-aulas.md](tecnicas-das-aulas.md)).

### D2. Linguagem e compilação
**Recomendação: C**, um ou dois ficheiros `.c`, `makefile` com `gcc -O2 -fopenmp -o ecosystem`. (O enunciado diz que pode ser só um ficheiro.)

### D3. Estruturas de dados
**Recomendação:** uma grelha guardada num array 1D de `struct`, indexada por `i * C + j`, e **dois buffers** (estado atual e estado seguinte) que trocam de papel no fim de cada fase:

```c
typedef struct {
    char type;      /* EMPTY, ROCK, RABBIT, FOX */
    int  proc_age;  /* gerações desde nascer ou procriar */
    int  hunger;    /* só raposas: gerações desde comer */
} Cell;
```

Porquê: simples de explicar, acesso contíguo à memória (bom para cache), e os dois buffers resolvem a regra do "todos ao mesmo tempo".

**Ligação às aulas:** é exatamente a técnica de remover a anti-dependência escrevendo num segundo array (openmp, slide 79). Sem dependências entre iterações, o ciclo é diretamente paralelizável, e paraleliza-se o ciclo exterior, ou seja, as linhas (openmp, slides 73 e 76).

### D4. Como garantir "todos ao mesmo tempo" e resolver conflitos sem locks (a decisão mais importante)

Há duas formas de escrever a fase de movimento:

**(a) "Empurrar" (push):** percorre-se cada animal e escreve-se na célula de destino. É a forma natural da versão sequencial. Em paralelo, dois threads podem escrever **na mesma célula de destino ao mesmo tempo** (corrida), sobretudo nas fronteiras entre blocos de linhas. Resolve-se com locks (`omp_lock_t` por célula ou por linha) ou com `critical`, o que acrescenta código, overhead e é mais difícil de justificar.

**(b) "Puxar" (pull):** percorre-se cada **célula de destino** e pergunta-se: "quais dos meus 4 vizinhos querem vir para aqui?". A própria célula escolhe o vencedor pelas regras de conflito. Cada célula só é escrita pelo thread que a processa, logo **não há corridas, não há locks e o resultado é determinístico**.

Validação: implementei as duas versões no protótipo e comparei-as em **300 mundos aleatórios** (tamanhos, populações e parâmetros variados): resultados **idênticos em todos**.

**Recomendação: (b) pull.** Vantagens para a apresentação:
- a versão paralela é a versão sequencial com `#pragma omp parallel for` nos dois ciclos (fase coelhos e fase raposas);
- a explicação de correção é uma frase: "cada thread só escreve nas suas células e só lê o buffer antigo";
- os únicos pontos de sincronização são as barreiras implícitas no fim de cada ciclo (entre fase coelhos e fase raposas, e entre gerações).

Argumento para a oral: a alternativa push precisa de `critical`/locks (openmp, slides 52 a 65), e o slide 56 avisa que `critical` pode serializar a execução. O pull evita isso por construção.

Custo: cada célula recalcula a escolha dos vizinhos (algum trabalho repetido, um fator constante). Se houver tempo, a versão (a) com locks pode entrar no relatório como "versão intermédia" para comparar, como o enunciado sugere.

### D5. Divisão do trabalho
- **Por linhas** (blocos de linhas contíguas por thread). É o que o `parallel for` sobre as linhas faz por defeito com `schedule(static)`.
- Com a abordagem pull, a "sincronização com workers vizinhos" que o enunciado menciona deixa de ser um passo separado: cada thread lê as linhas de fronteira do buffer antigo, que ninguém está a escrever.

**Recomendação:** ciclo exterior sobre as linhas, paralelizado. Cada geração tem **dois `parallel for`** (fase coelhos e fase raposas). A **barreira implícita** no fim de cada um (openmp, slide 23) é a sincronização de que precisamos. **Não usar `nowait`** nesses ciclos, porque a fase das raposas tem de ver os coelhos já mexidos.

No relatório, descrever o desenho com a metodologia de Foster dada nas aulas (foundations, slides 39 a 52): partição = decomposição de domínio (a grelha); comunicação = local, só com os vizinhos N/E/S/O (como em Jacobi); aglomeração = blocos de linhas; mapeamento = o `schedule`.

### D6. Balanceamento de carga
Os animais não estão distribuídos uniformemente; zonas vazias custam pouco. O enunciado diz que soluções adaptativas são "mais eficientes".
**Recomendação:** usar `schedule(runtime)` no pragma e escolher o escalonamento pela variável de ambiente `OMP_SCHEDULE` (openmp, slides 32 e 66). Assim comparamos `static`, `static,k`, `dynamic,k` e `guided` **sem recompilar**. O slide 33 diz que `dynamic` serve para quando o custo por iteração não é constante, que é o nosso caso (linhas com mais animais custam mais). Escolher o melhor e mostrar a comparação no relatório.

### D7. Medição de desempenho
- Medir com `omp_get_wtime()` **só à volta do ciclo das gerações** (sem leitura nem escrita).
- Versão sequencial: o mesmo código compilado **sem** `-fopenmp` (os pragmas são ignorados), ou um binário separado. Isto dá o "tempo sequencial" que o enunciado pede.
- Correr com `OMP_NUM_THREADS` = 1, 2, 4, 8, 16, pelo menos 5 repetições cada, usar a mediana.
- Speedups: `T_seq / T_p` e `T_1 / T_p`. Acrescentar a **eficiência** `E(p) = S(p) / p` e a **métrica de Karp-Flatt** `e(p)`, que é dada nas aulas (metrics, slides 5 a 14 e 21 a 28). Se `e` se mantém constante, o limite é a parte sequencial; se `e` cresce com p, o limite é o custo de sincronização ou de memória. Também se pode comentar com a lei de Amdahl.
- Usar os maiores ficheiros de teste (com mundos pequenos o paralelismo não compensa).
- **Correr nas máquinas da faculdade** ("must compile and execute in the machines made available").

#### Máquinas: hipótese a confirmar
As máquinas de teste **ainda não estão confirmadas**. A hipótese de trabalho é o DCC Lab8 do trabalho anterior: 28 máquinas (l801 a l829, sem a l813), **AMD Ryzen 7 5700G, 8 cores físicos / 16 threads (SMT)**, L3 de 16 MB, gcc 12.2.0.

Por isso, **nada no código nem nos scripts pode assumir estes valores**:
- o código usa só `OMP_NUM_THREADS` e `OMP_SCHEDULE`, nunca um nº de cores fixo;
- os scripts de medição recebem por parâmetro a lista de threads, o nº de repetições, os escalonamentos e as máquinas;
- cada medição guarda automaticamente as características da máquina onde correu (`hostname`, `nproc`, `lscpu`, `gcc --version`, `/proc/loadavg`), e é daí que saem os números do relatório.

Se a hipótese do Lab8 se confirmar, as consequências a explicar no relatório são:
- até 8 threads cada thread tem um core físico; **com 16 threads há 2 threads por core** (SMT), que partilham unidades de execução e cache, por isso o speedup de 8 para 16 vai ser pequeno. É esperado e não é um erro;
- todas as threads partilham a L3 e a largura de banda da memória. Se a grelha (2 buffers) não couber nos 16 MB de L3, o limite passa a ser a memória e não o cálculo.

#### Concorrência nas máquinas partilhadas (pedido do professor)
O professor disse no trabalho anterior que é preciso contar com outros alunos a usar as mesmas máquinas, aproveitar isso e reportá-lo nos resultados. Proposta:
1. **Registar a carga em cada medição**: antes de cada execução guardar `cat /proc/loadavg` (e `who | wc -l`) junto com o tempo. No relatório indicar a carga média durante as medições.
2. **Escolher a máquina menos carregada** para a série principal (ver `uptime` em várias máquinas antes de começar) e nunca correr duas medições nossas ao mesmo tempo. No trabalho anterior, duas execuções simultâneas invalidaram uma ronda inteira.
3. **Intercalar as configurações**: em vez de 5 execuções seguidas com 1 thread, depois 5 com 2, etc., fazer rondas 1, 2, 4, 8, 16, 1, 2, ... Assim um pico de carga afeta todas as configurações por igual e não estraga uma só.
4. **Mais repetições e estatística robusta**: pelo menos 5 (idealmente 10), reportar a **mediana** e a dispersão (mínimo e máximo, ou IC 95% bootstrap como no trabalho anterior). Speedups como razão de medianas.
5. **Aproveitar a concorrência como experiência**: carga externa faz com que alguns cores fiquem mais lentos do que outros, que é exatamente o desequilíbrio que o `schedule(dynamic)` resolve e o `static` não. Medir `static` vs `dynamic` numa máquina calma e numa máquina carregada (com a carga registada) mostra no relatório **porque** o balanceamento dinâmico interessa. Com 16 threads numa máquina já ocupada, o efeito deve ser ainda maior.

### D8. Testes de correção
- Comparar o output com os ficheiros esperados (`diff`).
- Verificar que **sequencial e paralelo dão exatamente o mesmo output** para 1, 2, 4, 8 e 16 threads.

### D9. Relatório (até 5 páginas, PDF)
Estrutura sugerida: (1) ideia do algoritmo e estruturas de dados; (2) paralelização: divisão do trabalho, pontos de sincronização, porque não há corridas, balanceamento; (3) resultados: tabela com T(p), S(p), E(p) e e(p) de Karp-Flatt, e gráfico de speedup; (4) discussão (porque não escala linearmente: largura de banda de memória, trabalho repetido do pull, nº de cores); (5) dificuldades.

---

## 4. A infraestrutura de agentes (produção, revisão, controlo de qualidade)

Ideia proposta, **sem instalar nada novo**: o Claude Code permite definir subagentes como simples ficheiros Markdown em `.claude/agents/`. Cada um tem um papel e instruções:

| Agente | Papel |
|---|---|
| **implementador** | Escreve o código seguindo as decisões deste documento. Regra: só C simples, sem truques, funções curtas, comentários a explicar o porquê. |
| **revisor** | Lê o código como o professor: está legível? Há alguma linha que não se consiga explicar oralmente? Há corridas de dados? |
| **qa / testes** | Compila, corre os ficheiros de teste, faz `diff` com o esperado, compara sequencial vs paralelo para 1 a 16 threads. |
| **benchmark** | Corre as medições e gera a tabela e o gráfico para o relatório. |

O loop é: implementador produz, qa testa, revisor revê, volta ao implementador até tudo passar.

**ECC (Everything Claude Code):** já tens; traz agentes prontos que encaixam aqui, como o `planner`, o `code-reviewer` e o `tdd-guide` ([repositório](https://github.com/affaan-m/everything-claude-code)). Proposta: usar o `code-reviewer` do ECC como base do revisor e criar só os dois agentes específicos deste trabalho (qa e benchmark), que precisam de saber o formato dos testes e do output.

Dois avisos honestos:
1. Com 2 dias, a infraestrutura de agentes deve ser **leve**. O que é avaliado é o simulador, o relatório e a apresentação.
2. Confirma a política da cadeira sobre uso de IA. Na apresentação têm de saber explicar **cada linha**; por isso a regra "código simples" vale também para o que os agentes escreverem.

---

## 5. O que preciso de ti

1. **Ficheiros de teste** do enunciado ("click here"): sem eles não consigo validar além do exemplo.
2. **Grupo**: quantos são (para dividir trabalho e a apresentação).

## 6. O que seria preciso instalar

Nada é obrigatório para o simulador: `gcc` (com OpenMP) e `make` já existem em qualquer Linux normal e estão no ambiente onde estou a trabalhar. Opcional, só se quiseres:
- `python3` + `matplotlib`, para gerar os gráficos de speedup do relatório (alternativa: fazer o gráfico em Excel/Sheets).
- O ECC já está do teu lado; não vou instalar nada sem perguntar.
