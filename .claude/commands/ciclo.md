---
description: Loop produção → controlo de qualidade → revisão → correção para uma tarefa do trabalho
argument-hint: <tarefa, ex. "versão sequencial" ou "paralelizar a fase dos coelhos">
---

Tarefa: $ARGUMENTS

Orquestra o ciclo abaixo usando os subagentes do projeto. Tu (orquestrador) não escreves código:
delegas e decides. No máximo **3 voltas**; se à 3.ª ainda houver bloqueantes, para e mostra-os ao utilizador.

1. **Produção** — chama o agente `implementador` com a tarefa (e, a partir da 2.ª volta, com a
   lista de pontos BLOQUEANTE dos relatórios anteriores).
2. **Controlo de qualidade** — chama o agente `verificador`. Se `VEREDICTO: FALHOU`, volta ao passo 1
   com o relatório do verificador (conta como uma volta).
3. **Revisão** — chama em paralelo o `revisor-simplicidade` e, se a tarefa mexer na versão paralela,
   o `revisor-paralelismo`.
4. **Decisão** — se ambos derem `APROVADO`, termina. Se houver BLOQUEANTE, volta ao passo 1 só com
   esses pontos. Ignora SUGESTÕES que acrescentem complexidade.

No fim mostra ao utilizador:
- o que foi feito e quantas voltas levou;
- o último veredicto de cada agente;
- dúvidas sobre o enunciado levantadas pelo implementador;
- as perguntas prováveis do professor (do revisor de simplicidade).

Não faças commit nem push: o utilizador revê o `git diff` primeiro.
