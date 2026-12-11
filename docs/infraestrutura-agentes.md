# Infraestrutura de agentes

Tudo vive dentro do repositório (`.claude/`), por isso funciona em qualquer máquina com
Claude Code, sem instalar nada. Complementa o ECC (everything-claude-code) que já tens.

## A ideia

Um agente que escreve código e avalia o próprio trabalho tende a achar que está tudo bem.
Por isso separamos **quem produz** de **quem avalia** (o padrão gerador/avaliador do ECC,
`gan-style-harness`), e pomos uma verificação **objetiva** (testes, ThreadSanitizer) antes
da revisão humana-like, para que os revisores só olhem para código que já funciona.

```
            /ciclo <tarefa>
                  │
                  ▼
          ┌──────────────┐
   ┌────▶ │ implementador│  escreve/corrige o código
   │      └──────┬───────┘
   │             ▼
   │      ┌──────────────┐   make sem avisos, testes com N threads,
   │      │  verificador │   ThreadSanitizer, valgrind
   │      └──────┬───────┘
   │   FALHOU    │ PASSOU
   ├─────────────┤
   │             ▼
   │   ┌────────────────────┐  ┌────────────────────┐
   │   │revisor-simplicidade│  │revisor-paralelismo │   (em paralelo)
   │   └─────────┬──────────┘  └─────────┬──────────┘
   │  BLOQUEANTE │                       │
   └─────────────┴───────────────────────┘
                  │ APROVADO (ou 3 voltas)
                  ▼
          tu revês o git diff
```

## Os agentes (`.claude/agents/`)

| Agente | Papel | Altera código? | Modelo |
|---|---|---|---|
| `implementador` | Produção: escreve o C/OpenMP para uma tarefa ou corrige bloqueantes. | Sim | sonnet |
| `verificador` | Controlo de qualidade objetivo: compila, testes, data races, memória. | Não | haiku |
| `revisor-simplicidade` | "O professor": fidelidade ao enunciado, simplicidade, nada inventado, perguntas da defesa. | Não | opus |
| `revisor-paralelismo` | Races, barreiras, determinismo, divisão do trabalho, balanceamento. | Não | opus |
| `medidor-desempenho` | Tempos e speedups para os nºs de threads configurados, com o efeito da concorrência de outros utilizadores. | Não | sonnet |
| `explicador` | Explica o código, prepara a defesa oral e secções do relatório. | Só docs | sonnet |

Os modelos podem ser mudados no topo de cada ficheiro (`model:`). Os revisores usam o mais forte
porque é onde os erros custam mais.

## Comandos (`.claude/commands/`)

- `/ciclo <tarefa>`: o loop completo, no máximo 3 voltas. Ex.: `/ciclo versão sequencial`.
- `/verificar`: só o controlo de qualidade.
- `/rever`: só os revisores (projeto + ECC), sobre o código atual.
- `/decidir <decisão>`: conselho do ECC para decisões difíceis.
- `/defesa`: prepara a apresentação oral em `docs/defesa.md` e um code tour.

## Scripts (usados pelos agentes e por ti)

- `tests/correr_testes.sh [exe]`: compara com `tests/casos/*.out` para cada nº de threads configurado.
- `scripts/verificar_corridas.sh`: compila com `-fsanitize=thread` e corre os testes.
- `scripts/medir.sh <input> [exe] [exe_seq]`: 10 repetições intercaladas e em ordem aleatória;
  cada corrida regista a carga da máquina, os utilizadores ligados e os processos de outros a gastar
  CPU (o professor pediu para contar com a concorrência no Lab8). Grava o CSV em `resultados/`.
- `scripts/resumir.sh <csv>`: mediana, mínimo, intervalo interquartil, speedups e carga média.
- `scripts/maquinas_livres.sh`: carga das máquinas configuradas, da mais livre para a mais ocupada.
- `scripts/hardware.sh`: CPU, cores físicos, threads de hardware, L3, memória, gcc da máquina atual.
- `scripts/config.sh`: **o único sítio com valores das máquinas** (threads a testar, repetições,
  lista de máquinas, limiar de carga). As máquinas ainda não estão confirmadas; quando estiverem,
  muda-se só este ficheiro. Também dá para trocar na linha de comando:
  `THREADS="1 2 4 8 16 32" MAQUINAS="pc1 pc2" scripts/medir.sh input.in`.

Para acrescentar testes basta pôr pares `nome.in` / `nome.out` em `tests/casos/`.

## Como o ECC entra (plugin `ecc`)

Os agentes do projeto tratam do que é específico deste trabalho (C, OpenMP, regras do
enunciado, simplicidade). O ECC entra onde já tem algo bom e genérico:

| Peça do ECC | Tipo | Onde é usada | Para quê |
|---|---|---|---|
| `ecc:planner` | agente | `/ciclo`, passo 0 | Plano curto antes das tarefas grandes. |
| `ecc:silent-failure-hunter` | agente | `/ciclo` e `/rever` | Erros ignorados: `scanf`, `malloc`, input mal formado. |
| `ecc:comment-analyzer` | agente | `/ciclo` e `/rever` | Comentários errados ou desatualizados (perigosos na oral). |
| `ecc:code-simplifier` | agente | `/ciclo`, passo 5 (opcional) | Limpeza final, seguida de nova verificação. |
| `ecc:council` | skill | `/decidir` | Decisões difíceis com 3 vozes (cético, pragmático, crítico). |
| `ecc:code-tour` | skill | `/defesa` | Visita guiada ao código (`.tours/`) para a apresentação. |
| Hookify | hooks | `.claude/hookify.*.local.md` | Avisos automáticos (ver abaixo). |
| Hooks base do ECC | hooks | sempre ativos com o plugin | GateGuard, proteção de config, bloqueio de `--no-verify`, etc. |

Não usamos `ecc:cpp-reviewer` nem `ecc:cpp-coding-standards` (são para C++ moderno e iam sugerir
`std::unique_ptr`), nem `ecc:tdd-workflow` (os testes vêm do professor, com outputs esperados).
Os agentes do ECC não conhecem a regra de simplicidade, por isso o `/ciclo` trata o que dizem
como sugestão, salvo erros reais.

## Hooks

**Hook do projeto** (`.claude/settings.json` → `scripts/hook_compilar.js`): depois de cada edição a
um `.c`, `.h` ou `Makefile`, corre `make` e os testes. Erro ou aviso de compilação volta logo ao
Claude para corrigir; testes a falhar só informam (o código pode estar a meio).

**Regras Hookify** (correm no runtime de hooks do ECC):

| Regra | Quando | O que faz |
|---|---|---|
| `avisar-sincronizacao` | `critical`, `atomic`, locks, Pthreads, `nowait` em `.c` | Lembra que os slides mandam evitar; pede justificação. |
| `avisar-codigo-esperto` | builtins, `goto`, `asm`, macros com argumentos | Lembra a regra de código explicável. |
| `lembrar-aprovacao-git` | `git commit` / `git push` | Lembra que é preciso a tua aprovação. |
| `verificar-antes-de-terminar` | fim de cada resposta | Lembra de correr o verificador se o código mudou. |

O ECC desliga por omissão regras Hookify que estejam no git, por segurança. Como estas são nossas
e estão revistas, `.claude/settings.json` define `ECC_HOOKIFY_ALLOW_TRACKED=1` para as ativar.
Se preferires não o fazer, apaga essa linha e copia as regras para fora do git.

## Ferramentas

Precisas de `gcc` (com OpenMP, vem incluído), `make`, `bash`, `node` (já vem com o ECC) e,
opcionalmente, `valgrind`. Em Windows funciona com Git Bash + Node + MSYS2 (gcc com OpenMP),
ver `docs/instalar-windows.md`; aí o ThreadSanitizer e o valgrind são saltados e ficam para Linux.
Nada foi instalado.
