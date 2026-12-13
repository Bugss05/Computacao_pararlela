# Plano de tratamento dos resultados e conclusões

Dados: `resultados/noite_20261213_0308/` (PC do Afonso, Ryzen 7 5800X3D, 8 cores / 16 threads,
Windows 11, gcc 16.2 MSYS2, `-O3`), 5 h 34 min, **0 outputs errados** em todas as corridas.
Desequilíbrio por thread: `resultados/desequilibrio_20261213.csv` (medido à parte, 3 repetições).

Tudo o que está abaixo sai de `python scripts/analisar.py <pasta> <csv do desequilíbrio>`, que gera
as figuras (`relatorio/figuras/`), as linhas das tabelas (`relatorio/tabelas/`) e os números usados
(`resultados/analise_<pasta>.txt`). **Para os dados do colega: correr o mesmo script na pasta dele**
e comparar os dois ficheiros `analise_*.txt` (ver secção 4).

## 1. Que pergunta responde cada experiência, e onde entra no relatório

| Exp. | Pergunta | Saída | No relatório |
|---|---|---|---|
| E0 | Quanto custa uma barreira OpenMP nesta máquina? | tabela `barreiras.tex` | Tab. barreiras (ou 1 frase) |
| E1 | Que escalonamento é melhor, e o desequilíbrio dos `unbal` é corrigido? | `escalonamentos.tex`, `escalonamentos.pdf` | Tab. escalonamentos |
| E2 | O que ganha/perde cada versão intermédia? | `escada.tex`, `modelo_barreiras.pdf` | Tab. escada + **Fig. modelo** |
| E3 | `OMP_WAIT_POLICY` muda alguma coisa? (afinidade não existe em Windows) | só números | 1 frase |
| E4 | Com mais trabalho por geração, escala melhor? (forte e fraca) | `escalabilidade.pdf`, coluna 800x800 da escada | Fig. escalabilidade (se couber) |
| E5 | Onde está o "joelho" da curva (cores físicos vs SMT)? | `speedup_curva.pdf` | **Fig. principal** |

Figuras por ordem de prioridade (cabem ~2 em 5 páginas): **speedup_curva** e **modelo_barreiras**;
`escalabilidade` e `escalonamentos` só se sobrar espaço (os números já estão nas tabelas).

## 2. Conclusões que os dados suportam (PC do Afonso, Windows)

**C1. O limite é o custo fixo por geração (barreiras), não o cálculo.**
- Uma barreira custa 8,3 µs (2 threads), 18,6 (4), 40,8 (8) e 78,6 µs (16): cresce ~linearmente com p.
- input200x200 tem 10000 gerações = 20000 barreiras na final. Com 16 threads isso dá até ~1,6 s,
  da ordem do tempo total medido (1,72 s). O modelo `T_p ≈ T_1/p + nº barreiras × N_GEN × t_bar(p)`
  acompanha os tempos medidos das três versões (Fig. `modelo_barreiras`); sobrestima um pouco com
  16 threads, porque a micro-medição é um limite superior (as threads chegam todas juntas).
- Karp-Flatt da final: 0,063 (p=4) e 0,062 (p=8), depois 0,107 (p=16): a fração "não paralela"
  cresce com p, o que indica overhead de sincronização e não uma parte sequencial fixa.

**C2. A versão final é a melhor nos inputs do professor.** input200x200: 10420 ms sequencial,
1889 ms com 8 threads (S=5,5) e 1721 ms com 16 (S=6,1). Nos 100x100 o melhor é com 8 threads
(S≈2,9–3,3): com 16 piora, porque há pouco trabalho por geração para pagar as barreiras.

**C3. `faixas` faz menos trabalho mas tem 3× mais barreiras.** Com 1 thread é 2,5× mais rápida
do que a sequencial (calcula cada destino uma vez; a final recalcula-o até 5 vezes). Nos inputs do
professor perde a partir de 8 threads (input200x200: 2596 ms vs 1889 com 8; 5566 vs 1721 com 16).
Nos mundos grandes ganha: 800x800 com 16 threads, 474 ms vs 997 ms da final.
**A melhor versão depende do trabalho por geração**: é a conclusão mais interessante do relatório.

**C4. `critical` (push + secção crítica) fica mais lenta com mais threads**: 4644 ms (1T) →
6133 (4T) → 9336 (8T). A secção crítica serializa os movimentos (slide do `critical`).

**C5. `intencoes`** (pull em 2 passos, 4 barreiras): mais rápida com 1 thread (8984 vs 10549 ms),
melhor do que a final até 4 threads, pior a partir de 8: o trabalho poupado não paga a barreira extra.

**C6. Escalonamento.** Com 8 threads nos casos desequilibrados, os dinâmicos ganham ao `static`:
unbal01 822 → 690 ms (guided, −16 %), unbal02 970 → 816 ms (dynamic,1, −16 %; os outros modos só −4 a −9 %). No 100x100
equilibrado ganha o `static` (984 ms). Com 16 threads o `static` volta a ganhar nos 100x100
(menos overhead por pedaço quando o tempo já é dominado pelas barreiras). A partição adaptativa
fica perto dos dinâmicos (unbal01 733 ms) sem os seus pedidos a meio da fase.
Desequilíbrio medido (trabalho acumulado por thread, máx/média, 8 threads, unbal01): static 1,05,
static,4 1,27, dynamic,1 1,02, dynamic,4 1,03, guided 1,03, adaptativa 1,07.
- O `static` parece quase equilibrado (1,05) e mesmo assim perde 16 %: **a métrica é acumulada**
  sobre as 10000 gerações, e as diferenças de carga mudam de geração para geração e compensam-se na
  soma. Cada barreira espera pela thread mais lenta *dessa* geração. Melhoria possível (não feita):
  medir o desequilíbrio por geração.
- O `static,4` mostra o efeito da granularidade: 100 linhas = 25 blocos de 4 para 8 threads, logo
  3 ou 4 blocos por thread → desequilíbrio ≈ 4 / 3,125 = 1,28 (medido 1,27). Boa pergunta de oral.
- A adaptativa tem desequilíbrio acumulado maior (1,07) mas tempo melhor do que o `static`: a
  estimativa de custo (C + 5 × animais) não é exata, mas segue a carga geração a geração.

**C7. Escalabilidade fraca (400² células por thread, 1000 gerações):** eficiência 0,98 até 4
threads, 0,89 com 8 e 0,55 com 16. A queda em 16 coincide com SMT (2 threads por core).
**Escalabilidade forte 800x800 / 1600x1600:** a final chega a ~8,5× e ~9× com 16 threads; com mais
trabalho por geração o speedup continua a subir depois dos 8 cores, ao contrário do input200x200.

**C8. SMT (8 → 16 threads):** no input200x200 a final só ganha 9 % (1889 → 1721 ms); no 800x800
ganha mais (S≈7 → 8,5). Os 8 cores extra lógicos ajudam pouco quando o trabalho por geração é pequeno.

**C9. `OMP_WAIT_POLICY` active/passive:** diferença < 3 % (1916 vs 1901 ms com 8; 1738 vs 1783 com
16). Não é a política de espera que torna as barreiras caras.

**Dispersão:** IQR relativo mediano 1,3 % (máximo 22,8 %) nas 355 configurações: as medianas são estáveis.

## 3. Cuidados antes de escrever as conclusões

- **Máquina:** Windows (libgomp do MinGW), não a hyrax64. Em Linux as barreiras devem ser mais
  baratas, o que pode mudar C2/C3 (a `faixas` poderia ganhar também nos inputs do professor).
  Dizê-lo no relatório e, se houver dados Linux (colega ou hyrax64), usá-los como principais.
- **Carga não registada:** em Windows não há `/proc/loadavg` (coluna sempre 0). O PC estava sem uso.
- **`regioes` com 1 thread é 31 % mais lenta do que a final** (13847 vs 10549 ms). Com 1 thread
  as 20000 regiões não custam 3 s, por isso parte da diferença é de compilação (código gerado
  diferente), não só do fork/join. **Comparar `regioes` vs final pelo speedup S_1** e não pelo tempo
  absoluto, ou investigar antes de afirmar o ganho da região única.
- **Speedup "superlinear" da `faixas`** em relação à sequencial: não é superlinear, é menos trabalho
  (a sequencial é pull). Dizer sempre contra que base se mede.
- A afinidade (E3) não foi medida (não suportada em Windows).

## 4. Comparação com o Gonçalo (máquina B, feita a 13 dez)

Dados em `resultados/goncalo_ryzen7800x3d/noite_20261212_2119` (Ryzen 7 7800X3D, 8 cores com SMT
desligado, Linux 6.18, gcc 16.2.0). Tudo regenerado com as duas máquinas:

    python scripts/analisar.py resultados/noite_20261213_0308 resultados/desequilibrio_20261213.csv resultados/goncalo_ryzen7800x3d/noite_20261212_2119

| | A: 5800X3D, Windows | B: 7800X3D, Linux |
|---|---|---|
| Barreira com 8 threads | 40,8 µs | 0,43 µs (100× menos) |
| Final, input200x200, 8 threads | 1889 ms, E = 0,70, Karp-Flatt 0,062 | 1508 ms, E = 0,85, Karp-Flatt 0,026 |
| Faixas, input200x200, 8 threads | 2596 ms (perde para a final) | **669 ms (2,25× mais rápida do que a final)** |
| Faixas / final com 1 thread | 2,5× mais rápida | 2,9× mais rápida |
| Escalabilidade fraca, E com 8 threads | 0,89 | 0,97 |
| 16 threads | SMT: a final ganha 9 % | sobre-subscrição: a final perde 16 %; espera passiva ajuda |

Conclusões:
- **C3 muda com o custo da barreira, como previsto.** Em B a `faixas` ganha com qualquer número de
  threads, nos inputs do professor e nos grandes. Isto confirma o modelo das barreiras com uma
  segunda máquina: quando a barreira é barata, ganha a versão que faz menos trabalho.
- **O sequencial pull é uma referência fraca.** A `faixas` sem OpenMP faz o input200x200 em ≈4,1 s
  em A, contra 10,4 s do pull. Face a essa referência, a final não passa de speedup ≈2,4.
- **ThreadSanitizer em B:** dá o mesmo tipo de aviso que na cloud (acessos em fases separadas por um
  `omp barrier`, que o TSan não vê). São falsos positivos.
- **E1 de B (escalonamentos) não serve:** entre as 22:00 e as 22:40 houve interferência (picos até
  2400 ms quando o normal é cerca de 1500). Por isso o relatório usa só A para os escalonamentos.

## 5. Decisão pendente: que versão entregar como `ecosystem`

Os dados de A diziam **a final**. Os de B (Linux, como a hyrax64) dizem **a faixas**, que é 2,25×
mais rápida com 8 threads nos inputs do professor. A decisão é do grupo. O
`scripts/teste_rapido_linux.sh` (cerca de 5 min) compara as duas versões noutro Linux (por exemplo o
dual-boot do Afonso, com SMT) antes de decidir.
