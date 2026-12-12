# Pesquisa: técnicas usadas em projetos parecidos (11 dez 2026)

Objetivo: confirmar, antes de escrever código, que o desenho decidido (dois buffers + "pull" +
`parallel for` por linhas) é uma técnica conhecida e provada, e aprender com os erros de outros.
Critério de sempre: **só o que for simples de explicar na oral**.

## 1. O que outros fizeram com o mesmo enunciado

Há repositórios públicos com exatamente este enunciado (mesmo formato de input, rochas, `N_GEN`).
Li o código e os READMEs, mas não os compilei: os números são os que os próprios autores dizem.

| Projeto | Como resolve conflitos em paralelo | Resultado |
|---|---|---|
| [MP3-Paralela](https://github.com/marialuciacastillog/MP3-Paralela) (C++) | Dois buffers trocados por *swap*. Grelha dividida em **faixas de linhas**; primeiro processam-se as faixas pares, depois as ímpares (como um "xadrez" de faixas), para que dois threads nunca escrevam na mesma célula. Sem locks. | Output igual ao sequencial de 1 a 32 threads. 1000x1000: speedup ~7 com 8 threads face ao sequencial, ~4,4 face a 1 thread. |
| [Microproyecto-3](https://github.com/Steban-Rivera/Microproyecto-3-Ecosystem-Simulation) (C++17) | Cada animal "propõe" um destino; cada célula guarda o melhor candidato com uma variável **atómica** (compare-and-swap) e uma chave de prioridade empacotada em bits. | Determinístico, mas escala mal (piora a partir de 2 threads) e é difícil de explicar. |
| [OpenMP-Ecosystem](https://github.com/FinixGameDev/OpenMP-Ecosystem) (C) | Escreve diretamente na grelha partilhada, sem proteção. | **Resultados diferentes com 1 e 4 threads**, crashes. Serve como lista do que não fazer. |

## 2. O que a literatura diz

- **"Converter scatter em gather"** ([McCool, Reinders e Robison, *Structured Parallel Programming*, cap. 6](https://shop.elsevier.com/books/structured-parallel-programming/mccool/978-0-12-415993-8);
  [slides de McCool, HotPar'10](https://www.usenix.org/events/hotpar10/tech/slides/mccool.pdf)).
  O *scatter* (cada animal escreve no destino) precisa de atómicos ou locks quando há colisões.
  O *gather* (cada célula de destino lê os vizinhos e decide) faz com que cada posição seja escrita
  por um só thread, por isso **não há corridas por construção** e o resultado é determinístico.
  **É exatamente a nossa formulação "pull"**, com nome e referência para citar no relatório.
- **Resolução de conflitos em simulações de agentes** ([Yang e Andelfinger](https://www.tum-create.edu.sg/sites/default/files/files/yang2018evaluationAIDA.pdf)):
  o problema é escolher exatamente um vencedor por célula, e o método escolhido pesa muito no desempenho.
  Os métodos com atómicos são os mais caros, o que bate com o projeto Microproyecto-3.
- **Escalonamento** ([OpenMP Loop Scheduling Revisited](https://arxiv.org/pdf/1809.03188);
  [slides NTNU](https://folk.idi.ntnu.no/janchris/tdt4200-au23/slides/slides23.pdf)):
  - `static` é o clássico para *stencils* (vizinhos N/E/S/O) com custo uniforme;
  - `dynamic` e `guided` compensam quando o custo por iteração varia (o nosso caso: linhas com mais
    animais custam mais), mas têm mais overhead. `guided` é o que precisa de menos sincronizações.
  - Conclusão: medir os três com `schedule(runtime)`, como já estava decidido (D6).
- **False sharing** (slides NTNU): acontece quando threads diferentes escrevem na mesma linha de
  cache. Com blocos de **linhas inteiras** isto só ocorre nas fronteiras entre blocos, que é pouco.
  Não é preciso fazer nada, só saber explicar.
- **Dois buffers com troca de ponteiros** ([estudo de autómatos celulares em OpenMP](https://arxiv.org/pdf/1804.07981)):
  copiar o buffer novo para o antigo em cada passo custa tempo; trocar os ponteiros é grátis.
  Em ambos os casos é preciso a barreira entre passos (no nosso caso, a implícita do `parallel for`).

## 3. Conclusões para o nosso código

**Mantém-se o desenho decidido.** A pesquisa confirma-o: o "pull" é o padrão *gather*, conhecido e
sem locks, e os projetos que usaram locks, atómicos ou escrita direta ficaram mais complexos, mais
lentos ou errados.

Regras práticas que tiramos dos erros dos outros:

1. **Alocar os dois buffers uma só vez** e trocar ponteiros no fim de cada fase. Nada de
   `malloc`/`calloc`/`memcpy`/`free` dentro do ciclo das gerações (OpenMP-Ecosystem perdia tempo
   e tinha *use-after-free* por isso).
2. **Nenhuma variável partilhada escrita dentro dos ciclos paralelos** (contadores de animais, etc.).
   Se for preciso contar, usar `reduction(+: n)` ou contar só no fim, em sequencial.
3. **Nada de `printf` dentro da parte medida.** O tempo mede só o ciclo das gerações.
4. **Número de threads só por `OMP_NUM_THREADS`** (já é a convenção do projeto).
5. **Base sequencial justa:** o tempo sequencial tem de ser o **mesmo código** compilado sem
   `-fopenmp`. Em MP3-Paralela a versão paralela com 1 thread era mais rápida do que a "sequencial"
   porque o algoritmo era diferente, o que estraga os speedups.
6. **Grelhas pequenas com muitas gerações não escalam** (o overhead domina). Para o relatório,
   medir com os maiores testes e explicar isto com Amdahl e Karp-Flatt.
7. **`#pragma omp barrier` só dentro de uma região paralela.** Fora dela não faz nada
   (erro do OpenMP-Ecosystem). No nosso desenho nem precisamos dele: usamos as barreiras implícitas.

### Alternativas que ficam para versões intermédias (só depois da final estar correta e medida)

- **Faixas pares/ímpares sem locks** (técnica do MP3-Paralela): é o "push" natural da versão
  sequencial, sem locks, com speedups bons. É mais difícil de explicar do que o "pull" (tamanho
  mínimo das faixas, porque é que pares e ímpares não colidem), por isso só como comparação.
- **Push com `critical`/locks**, para mostrar o custo da sincronização (já previsto).
- **Uma só região `parallel` à volta das gerações** com `omp for` lá dentro, para poupar o custo de
  criar a equipa de threads em cada fase. Só se as medições mostrarem que esse custo pesa.

### O que não vamos usar

- Atómicos com chaves empacotadas em bits (Microproyecto-3): difícil de explicar e mais lento.
- *First touch*/NUMA: só interessa em máquinas com vários sockets. Se as máquinas forem de um só
  processador (como a hipótese do Lab8), não tem efeito.
