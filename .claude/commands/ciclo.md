---
description: Loop produção → controlo de qualidade → revisão → correção para uma tarefa do trabalho
argument-hint: <tarefa, ex. "versão sequencial" ou "paralelizar a fase dos coelhos">
---

Tarefa: $ARGUMENTS

Orquestra o ciclo abaixo usando os subagentes do projeto e do ECC (plugin `ecc`).
Tu (orquestrador) não escreves código: delegas e decides. No máximo **3 voltas**; se à 3.ª ainda
houver bloqueantes, para e mostra-os ao utilizador.

0. **Plano** (só para tarefas grandes, como "versão sequencial" ou "versão paralela"):
   chama `ecc:planner` com a tarefa, `CLAUDE.md`, `docs/explicacao-e-decisoes.md` e
   `docs/tecnicas-das-aulas.md`. Pede um plano curto (funções a criar, ordem) que respeite a
   regra de simplicidade. Passa o plano ao implementador.
1. **Produção**: chama o agente `implementador` com a tarefa (e o plano; a partir da 2.ª volta,
   com a lista de pontos BLOQUEANTE dos relatórios anteriores). O hook do projeto compila e corre
   os testes depois de cada edição, por isso o implementador vê logo os erros.
2. **Controlo de qualidade**: chama o agente `verificador`. Se `VEREDICTO: FALHOU`, volta ao passo 1
   com o relatório do verificador (conta como uma volta).
3. **Revisão**: chama em paralelo:
   - `revisor-simplicidade` (sempre);
   - `revisor-paralelismo` (se a tarefa mexer na versão paralela);
   - `ecc:silent-failure-hunter` (input mal formado, `malloc`/`scanf`/`fopen` sem verificação);
   - `ecc:comment-analyzer` (comentários errados ou desatualizados são perigosos na oral).
   Os agentes do ECC não conhecem a regra de simplicidade: diz-lhes para lerem `CLAUDE.md` e
   trata o que sugerirem como SUGESTÃO, a não ser que seja um erro real.
4. **Decisão**: se os revisores do projeto derem `APROVADO` e o ECC não tiver encontrado erros
   reais, termina. Se houver BLOQUEANTE, volta ao passo 1 só com esses pontos. Ignora sugestões
   que acrescentem complexidade.
5. **Limpeza final** (opcional, só se o utilizador pedir): `ecc:code-simplifier`, seguido de nova
   passagem do `verificador`.

No fim mostra ao utilizador:
- o que foi feito e quantas voltas levou;
- o último veredicto de cada agente;
- dúvidas sobre o enunciado levantadas pelo implementador;
- as perguntas prováveis do professor (do revisor de simplicidade).

Não faças commit nem push: o utilizador revê o `git diff` primeiro.
