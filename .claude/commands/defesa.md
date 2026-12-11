---
description: Prepara a apresentação oral - explicação do código, perguntas prováveis e code tour
---

1. Chama o agente `explicador` para preparar a defesa: explicação do código pela ordem de execução
   e 10 perguntas prováveis com respostas curtas. Grava em `docs/defesa.md`.
2. Usa a skill `ecc:code-tour` para criar `.tours/apresentacao.tour`: uma visita guiada ao código
   (ler input → gerações → coelhos → raposas → paralelização → output), com âncoras em
   ficheiro e linha, para mostrar no VS Code (extensão CodeTour) durante a apresentação.
