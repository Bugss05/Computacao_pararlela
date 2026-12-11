---
description: Revisão do código atual por todos os revisores (projeto + ECC), sem alterar nada
---

Chama em paralelo os agentes `revisor-simplicidade`, `revisor-paralelismo`,
`ecc:silent-failure-hunter` e `ecc:comment-analyzer` sobre o código atual (diz aos do ECC para
lerem `CLAUDE.md` primeiro). Junta os relatórios numa só lista, sem repetidos, ordenada por
BLOQUEANTE primeiro. Não alteres código.
