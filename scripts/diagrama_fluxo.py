"""Diagrama do fluxo de dados de uma geração (figura do relatório).

Uso (na raiz do projeto):  python scripts/diagrama_fluxo.py
Escreve relatorio/figuras/fluxo.pdf (e .png). Não lê medições: só desenha o desenho do código.

Em cima: uma geração = duas fases (coelhos, raposas). Cada fase lê só o buffer atual (cur) e
escreve só no próximo (next); as linhas de next estão repartidas pelas threads (cores). Depois
de cada fase há uma barreira e os buffers trocam de papel.
Em baixo, à direita: o "pull" de uma célula: lê-se a cruz de 5 células em cur e escolhe-se um
único ocupante para a célula de next com wins().
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

THREAD_CORES = ["#257de0", "#f47230", "#00b894", "#6a4ce2"]   # T0..T3
TINTA = "#222222"
CINZA = "#8c8c8c"


def grelha(ax, x, y, n, lado, titulo, linhas_thread=False, destaque=None):
    """Grelha n x n com canto inferior esquerdo em (x, y). Se linhas_thread, cada bloco de
    linhas tem a cor da thread que o escreve. destaque: {(i, j): cor} para células pintadas."""
    c = lado / n
    for i in range(n):
        for j in range(n):
            cor = "white"
            if linhas_thread:
                cor = THREAD_CORES[i * len(THREAD_CORES) // n] + "40"   # cor da thread, clara
            if destaque and (i, j) in destaque:
                cor = destaque[(i, j)]
            ax.add_patch(Rectangle((x + j * c, y + lado - (i + 1) * c), c, c, facecolor=cor,
                                   edgecolor="#b0b0b0", lw=0.4))
    ax.add_patch(Rectangle((x, y), lado, lado, fill=False, edgecolor=TINTA, lw=0.8))
    ax.text(x + lado / 2, y + lado + 0.07, titulo, ha="center", va="bottom", fontsize=7.8, color=TINTA)


def seta(ax, x0, y0, x1, y1, texto=None, cor=TINTA, dy=0.06):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=8,
                                 color=cor, lw=0.9))
    if texto:
        ax.text((x0 + x1) / 2, max(y0, y1) + dy, texto, ha="center", va="bottom", fontsize=7.3,
                color=TINTA)


def barreira(ax, x, y0, y1):
    ax.add_patch(Rectangle((x - 0.035, y0), 0.07, y1 - y0, facecolor="#d9d9d9", hatch="////",
                           edgecolor=CINZA, lw=0.5))
    ax.text(x, y0 - 0.06, "barreira", ha="center", va="top", fontsize=7.3, color=TINTA)


fig, ax = plt.subplots(figsize=(7.4, 2.55))
ax.set_xlim(0, 11.2)
ax.set_ylim(0, 3.2)
ax.axis("off")

# --- em cima: uma geração -------------------------------------------------------------------
L, Y = 0.8, 1.85


def rotulo(x, cima, baixo):
    """Texto por cima e por baixo de uma seta horizontal da linha de cima."""
    ax.text(x, Y + L / 2 + 0.07, cima, ha="center", va="bottom", fontsize=7.6, color=TINTA)
    ax.text(x, Y + L / 2 - 0.07, baixo, ha="center", va="top", fontsize=7, color=CINZA)


grelha(ax, 0.1, Y, 8, L, "cur: geração $G$")
seta(ax, 1.0, Y + L / 2, 2.05, Y + L / 2)
rotulo(1.52, "fase coelhos", "pull")
grelha(ax, 2.1, Y, 8, L, "next", linhas_thread=True)
barreira(ax, 3.12, Y, Y + L)
seta(ax, 3.22, Y + L / 2, 4.05, Y + L / 2)
rotulo(3.63, "troca", "cur$\\leftrightarrow$next")
grelha(ax, 4.1, Y, 8, L, "cur")
seta(ax, 5.0, Y + L / 2, 6.05, Y + L / 2)
rotulo(5.52, "fase raposas", "pull")
grelha(ax, 6.1, Y, 8, L, "next", linhas_thread=True)
barreira(ax, 7.12, Y, Y + L)
seta(ax, 7.22, Y + L / 2, 7.85, Y + L / 2)
rotulo(7.53, "troca", "")
ax.text(7.92, Y + L / 2, "geração\n$G+1$", va="center", fontsize=7.8, color=TINTA)
ax.text(4.3, 3.12, "$\\circlearrowleft$ repete-se N_GEN vezes dentro de uma só região "
        "#pragma omp parallel (equipa de threads criada uma vez)", ha="center", va="top",
        fontsize=7.6, color=TINTA)

# legenda das threads
for t, cor in enumerate(THREAD_CORES):
    ax.add_patch(Rectangle((8.95, Y + L - 0.17 - t * 0.2), 0.16, 0.14, facecolor=cor + "40",
                           edgecolor="#b0b0b0", lw=0.4))
    ax.text(9.18, Y + L - 0.1 - t * 0.2, f"linhas da thread T{t}", va="center", fontsize=7.3,
            color=TINTA)
# (a forma de repartir as linhas, omp for ou partição adaptativa, está na legenda da figura)

# --- em baixo, à esquerda: o que cada thread pode tocar ----------------------------------------
ax.text(0.1, 1.35, "Regras de acesso em cada fase", fontsize=8.3, weight="bold", color=TINTA)
regras = ["lê: só cur (partilhado, ninguém o escreve nesta fase)",
          "escreve: só as suas linhas de next (um só escritor por célula)",
          "nada de locks, critical ou atómicos; o resultado não depende de $p$",
          "barreira: a fase seguinte só lê next depois de completo"]
for k, r in enumerate(regras):
    ax.text(0.15, 1.12 - k * 0.24, "•  " + r, fontsize=7.5, va="center", color=TINTA)

# --- em baixo, à direita: o pull de uma célula --------------------------------------------------
cruz = {(1, 2): "#bcd8f6", (2, 1): "#bcd8f6", (2, 2): "#bcd8f6", (2, 3): "#bcd8f6", (3, 2): "#bcd8f6"}
grelha(ax, 6.85, 0.15, 5, 0.85, "cur", destaque=cruz)
c = 0.85 / 5
for (i, j), rot in zip([(1, 2), (2, 1), (2, 3), (3, 2)], ["N", "O", "E", "S"]):
    ax.text(6.85 + (j + 0.5) * c, 0.15 + 0.85 - (i + 0.5) * c, rot, ha="center", va="center", fontsize=6.3)
grelha(ax, 9.45, 0.15, 5, 0.85, "next", destaque={(2, 2): "#257de0"})
seta(ax, 7.8, 0.5, 9.4, 0.5, "best_incoming()", dy=0.05)
ax.text(10.4, 0.575, "wins()\nescolhe 1", va="center", fontsize=7.3, color=TINTA)
ax.text(6.85, 1.35, "Pull de uma célula $(x,y)$", fontsize=8.3, weight="bold", color=TINTA)

fig.tight_layout(pad=0.1)
fig.savefig("relatorio/figuras/fluxo.pdf", bbox_inches="tight")
fig.savefig("relatorio/figuras/fluxo.png", dpi=170, bbox_inches="tight")
print("relatorio/figuras/fluxo.pdf")
