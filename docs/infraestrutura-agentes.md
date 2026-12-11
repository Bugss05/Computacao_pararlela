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
   │      ┌──────────────┐   make sem avisos, testes com 1–16 threads,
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
| `medidor-desempenho` | Tempos e speedups para 1, 2, 4, 8, 16 threads, tabelas para o relatório. | Não | sonnet |
| `explicador` | Explica o código, prepara a defesa oral e secções do relatório. | Só docs | sonnet |

Os modelos podem ser mudados no topo de cada ficheiro (`model:`). Os revisores usam o mais forte
porque é onde os erros custam mais.

## Comandos (`.claude/commands/`)

- `/ciclo <tarefa>`: o loop completo, no máximo 3 voltas. Ex.: `/ciclo versão sequencial`.
- `/verificar`: só o controlo de qualidade.
- `/rever`: só os dois revisores, sobre o código atual.
- `/defesa`: prepara a apresentação oral em `docs/defesa.md`.

## Scripts (usados pelos agentes e por ti)

- `tests/correr_testes.sh [exe]`: compara com `tests/casos/*.out` para 1–16 threads.
- `scripts/verificar_corridas.sh`: compila com `-fsanitize=thread` e corre os testes.
- `scripts/medir.sh <input> [exe] [exe_seq]`: mediana de 5 corridas, CSV com speedups.

Para acrescentar testes basta pôr pares `nome.in` / `nome.out` em `tests/casos/`.

## O que reaproveitamos do ECC

O ECC não tem agentes para C nem para OpenMP (os mais próximos são `cpp-reviewer` e
`cpp-build-resolver`, focados em C++ moderno, que iriam sugerir `std::unique_ptr` e afins).
Por isso os agentes daqui são próprios, mas seguem ideias do ECC:

- `gan-style-harness`: separar gerador e avaliador.
- `verification-loop`: verificação por fases com veredicto PASSOU/FALHOU.
- `code-simplifier` e `refactor-cleaner`: podes chamá-los no fim como segunda opinião de limpeza.
- `benchmark-methodology`: repetir medições e usar a mediana.

## Ferramentas

Precisas só de `gcc` (com OpenMP, vem incluído), `make` e, opcionalmente, `valgrind`.
No Linux da faculdade normalmente já estão. Nada foi instalado.
