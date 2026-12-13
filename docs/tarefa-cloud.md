# Tarefa para a sessão na cloud (Linux)

Pedido a dar à sessão: **"Lê `docs/tarefa-cloud.md` no ramo `feat/simulacao-openmp` e faz o que lá está."**

## Contexto (o que precisas de saber)

- Projeto de Computação Paralela (FCUP): simulação de raposas e coelhos em C99 + OpenMP.
  Regras do projeto em `CLAUDE.md`; enunciado em `docs/enunciado.md`. **Entrega: 13 dez 2026.**
- Todo o desenvolvimento e as medições foram feitos em **Windows** (MSYS2 gcc 16), onde não há
  ThreadSanitizer, valgrind nem LaTeX. A máquina de avaliação do professor é Linux e não está
  acessível ao grupo. **Esta sessão é a única verificação em Linux antes da entrega.**
- Trabalha sempre no ramo **`feat/simulacao-openmp`** (não no `main`).

## O que NÃO fazer

- **Não alterar código C** (`ecosystem.c`, `versoes/*.c`), o `Makefile` nem os scripts.
  Se algo falhar, reporta com o output completo; a correção é feita noutra sessão.
- **Não alterar o conteúdo do relatório** (texto, tabelas, números). Só se permite corrigir
  erros de compilação puramente técnicos do LaTeX (pacote, sintaxe), dizendo exatamente o quê.
- Não fazer merge, não abrir nem fechar PRs, não fazer commit do PDF nem de ficheiros auxiliares
  (`.aux`, `.log`, `.out`), nem dos executáveis.
- Não correr `scripts/medir_noite.sh` (demora horas e uma VM partilhada dá tempos sem valor).

## Passo 0: preparar

```bash
git checkout feat/simulacao-openmp && git pull
sudo apt-get update
sudo apt-get install -y build-essential valgrind texlive-latex-recommended texlive-latex-extra \
     texlive-lang-portuguese texlive-fonts-recommended lmodern poppler-utils
gcc --version | head -1; nproc; lscpu | grep -E "Model name|^CPU\(s\)|Thread|Core"
```
(Se não houver `sudo`, tenta sem ele.)

## Passo 1: compilar e testar o código

```bash
make clean && make 2>&1 | tee /tmp/make.log      # tem de compilar SEM avisos (-Wall -Wextra)
make versoes 2>&1 | tee -a /tmp/make.log
grep -i warning /tmp/make.log || echo "sem avisos"
tests/correr_testes.sh                           # ecosystem: 8 casos x 1, 2, 4, 8, 16 threads
tests/correr_testes.sh ./ecosystem_seq
for v in regioes critical faixas intencoes; do tests/correr_testes.sh versoes/ecosystem_$v; done
PARTICAO=adaptativa tests/correr_testes.sh       # partição adaptativa
OMP_SCHEDULE=dynamic,1 tests/correr_testes.sh
```
Esperado: todos os testes OK (em Windows dá 40/40 por executável).

## Passo 2: ThreadSanitizer (data races)

```bash
scripts/verificar_corridas.sh 2>&1 | tee /tmp/tsan.log; echo "codigo de saida: $?"
```
- O libgomp do sistema não está instrumentado, por isso o TSan pode dar **falsos positivos**
  dentro do runtime do OpenMP (pilhas só com `libgomp`/`GOMP_*`). Não os tentes corrigir.
- Para cada aviso, copia o **output completo** e diz se a pilha passa por funções nossas
  (`new_cell`, `process_row`, `run_phase`, `simulate`, `first_row`, ...) ou só pelo libgomp.
- Se o script falhar logo por o TSan não ser suportado, reporta isso.

## Passo 3: valgrind (memória)

```bash
for t in 1 4; do
  OMP_NUM_THREADS=$t valgrind --leak-check=full --error-exitcode=1 \
      ./ecosystem < tests/casos/input20x20.in > /dev/null 2> /tmp/valgrind_$t.log
  echo "threads=$t codigo=$?"; grep -E "ERROR SUMMARY|definitely|indirectly|possibly|still reachable" /tmp/valgrind_$t.log
done
```
Esperado: `ERROR SUMMARY: 0 errors` e `definitely lost: 0`. Memória "still reachable" ou
"possibly lost" do próprio libgomp (threads do OpenMP) é normal: diz só de onde vem.

## Passo 4: compilar o relatório

```bash
cd relatorio
pdflatex -interaction=nonstopmode relatorio.tex > /dev/null
pdflatex -interaction=nonstopmode relatorio.tex | tail -5
pdfinfo relatorio.pdf | grep Pages
grep -nE "^! |Overfull|undefined" relatorio.log | head -30
cd ..
```
- **Limite: 5 páginas.** Se tiver mais, não cortes nada: diz quantas páginas a mais e onde está
  o espaço (que tabelas/figuras caem em que página, se há páginas com floats sozinhos).
- Os espaços reservados aparecem a vermelho como `[...]` (`\TBD`): conta quantos restam
  (`grep -c "\\\\TBD{" relatorio.tex`, menos a definição) e lista-os; não os preenchas.

## Passo 5 (opcional, segundos): custo de uma barreira em Linux

Interessa comparar com Windows (8,3 / 18,6 / 40,8 / 78,6 µs com 2 / 4 / 8 / 16 threads).
```bash
gcc -std=c99 -O3 -fopenmp scripts/custo_barreira.c -o /tmp/custo_barreira
for t in 2 4 8 16; do OMP_NUM_THREADS=$t /tmp/custo_barreira; done
```
Reporta junto com o `nproc` e o modelo do CPU. **É só indicativo** (VM partilhada); não entra
como resultado principal do relatório.

## Passo 6: relatório final

Escreve `resultados/verificacao_linux.md` com:

| Verificação | Resultado |
|---|---|
| Máquina (CPU, `nproc`, gcc) | ... |
| Avisos de compilação | nenhum / quais |
| Testes (por executável e modo) | x/y OK |
| ThreadSanitizer | sem avisos / avisos (só libgomp? funções nossas?) |
| valgrind (1 e 4 threads) | ERROR SUMMARY, definitely lost |
| Relatório PDF | compila? n.º de páginas, `\TBD` restantes |
| Barreira em Linux (opcional) | µs com 2 / 4 / 8 / 16 threads |

Depois, só esse ficheiro (e eventuais correções técnicas do LaTeX):
```bash
git add resultados/verificacao_linux.md
git commit -m "Verificação em Linux: testes, ThreadSanitizer, valgrind e compilação do relatório"
git push origin feat/simulacao-openmp
```
E resume o mesmo na tua resposta final, com o output completo de qualquer falha.
