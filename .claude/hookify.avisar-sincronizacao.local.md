---
name: avisar-sincronizacao
enabled: true
event: file
action: warn
conditions:
  - field: file_path
    operator: regex_match
    pattern: \.(c|h)$
  - field: new_text
    operator: regex_match
    pattern: omp\s+critical|omp\s+atomic|omp_set_lock|pthread_mutex|pthread_create|nowait
---

Estás a usar sincronização que `docs/tecnicas-das-aulas.md` manda evitar (critical, atomic, locks,
Pthreads ou nowait). A estratégia escolhida (duas matrizes + "pull") não precisa disto.
Confirma que é mesmo necessário, que está nos slides e põe um comentário a justificar.
