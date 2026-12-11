---
name: lembrar-aprovacao-git
enabled: true
event: bash
action: warn
pattern: git\s+(commit|push)
---

Regra do projeto: commit e push só com aprovação explícita do utilizador nesta conversa.
Se ainda não a tens, pára e pergunta.
