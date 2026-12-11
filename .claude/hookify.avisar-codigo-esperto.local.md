---
name: avisar-codigo-esperto
enabled: true
event: file
action: warn
conditions:
  - field: file_path
    operator: regex_match
    pattern: \.(c|h)$
  - field: new_text
    operator: regex_match
    pattern: __builtin_|__attribute__|\bgoto\b|\bregister\b|asm\s*\(|#define\s+\w+\(
---

Isto é código "esperto" (builtins, atributos, goto, asm ou macros com argumentos).
O professor lê o código e o grupo tem de o explicar: usa uma função normal, a não ser que
haja uma razão forte e explicável.
