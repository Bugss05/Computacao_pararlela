# Simulação de Ecossistema (raposas e coelhos) em C + OpenMP

Trabalho II de Computação Paralela. Enunciado em [docs/enunciado.md](docs/enunciado.md).
**Para perceber o código, começa por [docs/explicacao-codigo.md](docs/explicacao-codigo.md).**

## O que é preciso instalar

| Ferramenta | Para quê | Linux (máquinas da faculdade) | Windows |
|---|---|---|---|
| `gcc` com OpenMP | compilar | já vem instalado | MSYS2 (ver abaixo) |
| `make` | `Makefile` | já vem instalado | MSYS2: `mingw32-make` |
| `bash` | testes e medições | já vem instalado | Git Bash (vem com o Git) |
| `node` | só o hook do Claude Code | opcional | `winget install OpenJS.NodeJS.LTS` |

**Windows** (passo a passo em [docs/instalar-windows.md](docs/instalar-windows.md)):

```powershell
winget install MSYS2.MSYS2
```

No terminal "MSYS2 UCRT64":

```bash
pacman -S --needed mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-make mingw-w64-ucrt-x86_64-libgomp
```

No fim de `~/.bashrc` do Git Bash:

```bash
export PATH="/c/msys64/ucrt64/bin:$PATH"
alias make=mingw32-make
```

Em Windows compila e corre **sempre no Git Bash** (no PowerShell as DLLs do Git podem fazer o gcc
falhar sem mensagem). ThreadSanitizer e valgrind só existem em Linux.

## Compilar e correr

```bash
make                 # gera ecosystem (OpenMP) e ecosystem_seq (o mesmo código sem OpenMP)
make versoes         # versões intermédias em versoes/ (só para as medições do relatório)

OMP_NUM_THREADS=8 ./ecosystem < tests/casos/input200x200.in > saida.txt
OMP_SCHEDULE=dynamic,1 OMP_NUM_THREADS=8 ./ecosystem < ...     # escolher o escalonamento
PARTICAO=adaptativa OMP_NUM_THREADS=8 ./ecosystem < ...        # partição adaptativa própria
```

O estado final sai no `stdout` (formato do input). Em `stderr` sai `Tempo: <ms> ms` (sem I/O), o
tempo de trabalho de cada thread e o desequilíbrio de carga.

## Testar e medir

```bash
tests/correr_testes.sh                 # compara com tests/casos/*.out, para 1, 2, 4, 8 e 16 threads
tests/correr_testes.sh ./ecosystem_seq # idem para outra versão
scripts/verificar_corridas.sh          # data races com ThreadSanitizer (só Linux)
scripts/medir_noite.sh                 # todas as medições do relatório (~7 h); ENSAIO=1 para um teste rápido
```

Threads, repetições e máquinas configuram-se só em [scripts/config.sh](scripts/config.sh).
Os resultados ficam em `resultados/` (resumo em `resultados/resumo_noite.txt`).

## Organização

| Caminho | Conteúdo |
|---|---|
| `ecosystem.c` | versão final (pull sem locks, região paralela única, partição adaptativa) |
| `versoes/` | versões intermédias para comparar: `regioes`, `critical`, `faixas`, `intencoes` |
| `tests/casos/` | testes do professor (`.in` / `.out`) |
| `tests/geracoes/` | estado de cada geração dos testes pequenos (para encontrar erros) |
| `scripts/` | testes, medições, gerador de mundos grandes, custo de uma barreira |
| `docs/` | enunciado, decisões, técnicas das aulas, pesquisa e explicação do código |
| `.claude/` | agentes e regras do Claude Code usados no desenvolvimento ([docs/infraestrutura-agentes.md](docs/infraestrutura-agentes.md)) |
