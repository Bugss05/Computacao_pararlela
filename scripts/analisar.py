"""Análise das medições de scripts/medir_noite.sh: gráficos e tabelas LaTeX para o relatório.

Uso (na raiz do projeto):
    python scripts/analisar.py resultados/noite_20261213_0308 [resultados/desequilibrio_20261213.csv] [pasta_2]

pasta_2 (opcional): medições de uma segunda máquina (por exemplo
resultados/goncalo_ryzen7800x3d/noite_20261212_2119). Entra na tabela da final, na escada de
versões e na curva de speedup (a tracejado), para comparar as duas máquinas.

Escreve:
    relatorio/figuras/*.pdf (e .png para ver rapidamente)
    relatorio/tabelas/*.tex  (só as linhas das tabelas; as legendas estão no relatorio.tex)
    resultados/analise_<pasta>.txt (os números usados, para conferir)
Usa a mediana de cada configuração. Precisa de numpy e matplotlib.
"""
import csv
import glob
import os
import statistics
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

DIR = sys.argv[1].rstrip("/\\")
DESEQ = sys.argv[2] if len(sys.argv) > 2 else None
DIR2 = sys.argv[3].rstrip("/\\") if len(sys.argv) > 3 else None
FIG = "relatorio/figuras"
TAB = "relatorio/tabelas"
THREADS = [1, 2, 4, 8, 16]
INPUTS = ["input100x100", "input100x100_unbal01", "input100x100_unbal02", "input200x200"]
MODOS = ["static", "static-4", "dynamic-1", "dynamic-4", "guided", "part_adaptativa"]
NOME_MODO = {"static": "static", "static-4": "static,4", "dynamic-1": "dynamic,1",
             "dynamic-4": "dynamic,4", "guided": "guided", "part_adaptativa": "adaptativa"}
# Barreiras por geração de cada versão (ver o comentário no topo de cada ficheiro .c).
BARREIRAS = {"final": 2, "intencoes": 4, "faixas": 6}
# Uma cor fixa por versão (paleta categórica validada para daltonismo, pela mesma ordem em todas
# as figuras); cinzento para as referências (sequencial, ideal) e para as barreiras.
CORES = {"final": "#257de0", "faixas": "#f47230", "intencoes": "#00b894", "regioes": "#6a4ce2",
         "critical": "#8c8c8c", "seq": "#444444"}
CINZA = "#8c8c8c"

os.makedirs(FIG, exist_ok=True)
os.makedirs(TAB, exist_ok=True)
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3,
                     "figure.dpi": 150, "savefig.bbox": "tight"})
notas = []   # linhas do ficheiro de análise


def ler(nome, pasta=None):
    """Tempos de um CSV (da pasta DIR, ou de 'pasta'), agrupados por (executável, threads)."""
    dados = {}
    caminho = os.path.join(pasta or DIR, nome + ".csv")
    if not os.path.exists(caminho):
        return dados
    with open(caminho, newline="") as f:
        for r in csv.DictReader(f):
            if r["correto"] != "1":
                sys.exit(f"ERRO: output errado em {caminho}; nao analiso dados incorretos")
            dados.setdefault((r["executavel"], int(r["threads"])), []).append(float(r["tempo_ms"]))
    return dados


def med(nome, exe, p, pasta=None):
    """Mediana (ms) de um executável com p threads num CSV, ou None se não houver."""
    v = ler(nome, pasta).get((exe, p))
    return statistics.median(v) if v else None


def n_gen(entrada):
    """N_GEN de um ficheiro de input (4.º número da primeira linha)."""
    for pasta in ("tests/casos", "tests/grandes"):
        f = os.path.join(pasta, entrada + ".in")
        if os.path.exists(f):
            with open(f) as fh:
                return int(fh.readline().split()[3])
    return None


def guardar(fig, nome):
    fig.savefig(os.path.join(FIG, nome + ".pdf"))
    fig.savefig(os.path.join(FIG, nome + ".png"))
    plt.close(fig)


def virgula(texto):
    """Vírgula decimal (português) nos números de uma tabela LaTeX: 0.85 -> 0{,}85."""
    import re
    return re.sub(r"(\d)\.(\d)", r"\1{,}\2", texto)


def fmt(x, casas=0):
    return "--" if x is None else f"{x:.{casas}f}"


# ------------------------------------------------------------------ custo de uma barreira (E0)
def ler_tbar(pasta):
    """Custo de uma barreira (us, mediana) por número de threads, de E0_custo_barreira.txt."""
    custos = {}
    with open(os.path.join(pasta, "E0_custo_barreira.txt")) as f:
        for linha in f:
            p, us = linha.split()
            custos.setdefault(int(p.split("=")[1]), []).append(float(us.split("=")[1]))
    return {p: statistics.median(v) for p, v in custos.items()}


def nome_maquina(pasta):
    """Nome curto da máquina para tabelas e legendas, por exemplo "5800X3D, Windows"."""
    cpu, so = os.path.basename(pasta), ""
    with open(os.path.join(pasta, "hardware.txt"), encoding="utf-8", errors="replace") as f:
        for linha in f:
            if linha.startswith("cpu:"):
                modelos = [w for w in linha.split() if w[:1].isdigit() and len(w) >= 4]   # "5800X3D"
                cpu = modelos[0] if modelos else cpu
            if linha.startswith("sistema:"):
                so = "Linux" if "Linux" in linha else "Windows"
    return f"{cpu}, {so}"


tbar = ler_tbar(DIR)
tbar2 = ler_tbar(DIR2) if DIR2 else None
ps_bar = sorted(tbar)


def seq_ms(entrada, pasta=None):
    """Tempo sequencial (ecosystem_seq) de um input: de E2 (inputs do professor) ou E4 (grandes)."""
    for nome in (f"E2_{entrada}_0seq", f"E4_{entrada}"):
        t = med(nome, "ecosystem_seq", 1, pasta)
        if t:
            return t
    return None


# ------------------------------------------------------------------ tabela: versão final
melhor = None
for linha in open(os.path.join(DIR, "progresso.log"), encoding="utf-8", errors="replace"):
    if "melhor modo" in linha:
        melhor = linha.split(": ", 1)[1].split(" (")[0]
G = n_gen("input200x200")


def celulas_final(pasta, custos, p):
    """Células da tabela da final para p threads numa máquina: T_p, S_seq, S_1, E, Karp-Flatt e
    a fração de T_p que custariam as 2 x N_GEN barreiras (ao custo medido nessa máquina)."""
    ts = seq_ms("input200x200", pasta)
    t1 = med("E2_input200x200_final", "ecosystem", 1, pasta)
    tp = med("E2_input200x200_final", "ecosystem", p, pasta)
    s1 = t1 / tp
    kf = (1 / s1 - 1 / p) / (1 - 1 / p) if p > 1 else None
    tb = float(np.interp(p, sorted(custos), [custos[q] for q in sorted(custos)]))
    peso_bar = 100 * 2 * G * tb / 1000 / tp if p > 1 else None
    notas.append(f"  {nome_maquina(pasta)} p={p:2d} Tseq={ts:.0f} T={tp:.0f} Sseq={ts / tp:.2f} "
                 f"S1={s1:.2f} E={s1 / p:.2f} KF={fmt(kf, 3)} barreiras%={fmt(peso_bar)}")
    # A percentagem das barreiras fica nas notas e na figura do modelo, não na tabela.
    return [f"{tp:.0f}", f"{ts / tp:.2f}", f"{s1:.2f}", f"{s1 / p:.2f}", fmt(kf, 3)]


linhas = []
notas.append(f"Final input200x200 ({melhor})")
for p in THREADS:
    c = celulas_final(DIR, tbar, p)
    if DIR2:
        c += celulas_final(DIR2, tbar2, p)
    linhas.append(f"{p} & " + " & ".join(c) + " \\\\")
open(os.path.join(TAB, "final.tex"), "w", encoding="utf-8").write(virgula("\n".join(linhas) + "\n"))

# ------------------------------------------------------------------ tabela: escalonamentos (E1)
deseq = {}
if DESEQ and os.path.exists(DESEQ):
    with open(DESEQ, newline="") as f:
        for r in csv.DictReader(f):
            modo = {"static,4": "static-4", "dynamic,1": "dynamic-1", "dynamic,4": "dynamic-4",
                    "adaptativa": "part_adaptativa"}.get(r["modo"], r["modo"])
            deseq.setdefault((r["input"], modo, int(r["threads"])), []).append(float(r["desequilibrio"]))
linhas = []
for p in (8, 16):
    bloco = [f"\\multicolumn{{7}}{{@{{}}l}}{{\\textit{{{p} threads: tempo (ms)}}}} \\\\"]
    for entrada in INPUTS:
        tempos = [med(f"E1_{entrada}_{m}", "ecosystem", p) for m in MODOS]
        m_min = min(tempos)
        celulas = [f"\\textbf{{{t:.0f}}}" if t == m_min else f"{t:.0f}" for t in tempos]
        bloco.append(f"\\texttt{{{entrada.replace('input', '').replace('_', chr(92) + '_')}}} & " + " & ".join(celulas) + " \\\\")
        notas.append(f"E1 {entrada} p={p}: " + ", ".join(f"{NOME_MODO[m]}={t:.0f}" for m, t in zip(MODOS, tempos)))
    if deseq:
        bloco.append(f"\\midrule\n\\textit{{desequilíbrio, unbal01}} & " + " & ".join(
            fmt(statistics.median(deseq.get(("input100x100_unbal01", m, p), [0])), 2) for m in MODOS) + " \\\\")
    if p == 8:   # o relatório só tem espaço para 8 threads; os valores com 16 ficam nas notas
        linhas += bloco[1:]   # sem a linha de título: o número de threads vai na legenda
open(os.path.join(TAB, "escalonamentos.tex"), "w", encoding="utf-8").write(virgula("\n".join(linhas) + "\n"))

# ------------------------------------------------------------------ tabela: escada de versões (E2 + E4)
VERSOES = ["regioes", "critical", "faixas", "intencoes", "final"]
exe_de = {v: ("ecosystem" if v == "final" else f"ecosystem_{v}") for v in VERSOES}
N_BAR = {"regioes": "2", "critical": "2", "faixas": "6", "intencoes": "4", "final": "2"}


def tempos_versao(pasta, v):
    """Tempos (ms) de uma versão numa máquina: input200x200 com 1, 8 e 16 threads e o melhor tempo
    no 800x800 (com qualquer p)."""
    t = [med(f"E2_input200x200_{v}", exe_de[v], p, pasta) for p in (1, 8, 16)]
    grande = "E4_forte_800x800" + ("" if v == "final" else f"_{v}")
    g = [x for x in (med(grande, exe_de[v], p, pasta) for p in THREADS) if x]
    return t + [min(g) if g else None]


# Uma linha por versão; colunas: A (1, 8, 16 threads, melhor 800x800) e, se houver, B (o mesmo).
# A negrito o melhor tempo de cada coluna com p > 1 (com 1 thread a comparação é de trabalho).
colunas = {v: tempos_versao(DIR, v) + (tempos_versao(DIR2, v) if DIR2 else []) for v in VERSOES}
seq_linha = [seq_ms("input200x200"), None, None, seq_ms("forte_800x800")]
if DIR2:
    seq_linha += [seq_ms("input200x200", DIR2), None, None, seq_ms("forte_800x800", DIR2)]
n_col = len(seq_linha)
minimos = [min(colunas[v][i] for v in VERSOES if colunas[v][i]) for i in range(n_col)]
linhas = ["sequencial & -- & " + " & ".join(fmt(x) if x else "" for x in seq_linha) + " \\\\", "\\midrule"]
for v in VERSOES:
    cel = []
    for i, t in enumerate(colunas[v]):
        negrito = t is not None and t == minimos[i] and i % 4 != 0
        cel.append(f"\\textbf{{{t:.0f}}}" if negrito else fmt(t))
    rot = f"\\textbf{{final}}" if v == "final" else f"\\texttt{{{v}}}"
    linhas.append(f"{rot} & {N_BAR[v]} & " + " & ".join(cel) + " \\\\")
    notas.append(f"Versões {v}: " + " ".join(fmt(t) for t in colunas[v]))
open(os.path.join(TAB, "escada.tex"), "w", encoding="utf-8").write("\n".join(linhas) + "\n")

# ------------------------------------------------------------------ tabela: barreiras
linhas = ["Barreira ($\\mu$s) & " + " & ".join(f"{tbar[p]:.1f}" for p in THREADS) + " \\\\"]
for v in ("final", "intencoes", "faixas"):
    pct = []
    for p in THREADS:
        tp = med(f"E2_input200x200_{v}", exe_de[v], p)
        pct.append("--" if p == 1 else f"{100 * BARREIRAS[v] * G * tbar[p] / 1000 / tp:.0f}")
    linhas.append(f"\\% de $T_p$ em barreiras, \\texttt{{{v}}} ({BARREIRAS[v]}/ger.) & " + " & ".join(pct) + " \\\\")
open(os.path.join(TAB, "barreiras.tex"), "w", encoding="utf-8").write("\n".join(linhas) + "\n")
notas.append("Barreira (us): " + ", ".join(f"p={p}:{tbar[p]:.1f}" for p in ps_bar))

# ------------------------------------------------------------------ figura 1: tempo por versão (E2)
# Tempo (escala log) em função de p, um painel por máquina, input200x200. Em escala log a reta
# ideal T_1/p é uma reta de declive -1, e a distância vertical entre curvas é uma razão de tempos.
maquinas = [(DIR, "A")] + ([(DIR2, "B")] if DIR2 else [])
fig, eixos = plt.subplots(1, len(maquinas), figsize=(7.2, 2.2), sharey=True, squeeze=False)
for ax, (pasta, letra) in zip(eixos[0], maquinas):
    ts = seq_ms("input200x200", pasta) / 1000
    ax.axhline(ts, color=CORES["seq"], ls="--", lw=1)
    ax.text(2.8, ts * 1.12, "sequencial", fontsize=7, color=CORES["seq"], ha="center")
    t1f = med("E2_input200x200_final", "ecosystem", 1, pasta) / 1000
    ax.plot(THREADS, [t1f / p for p in THREADS], ":", color=CINZA, lw=1)
    ax.text(18.5, t1f / 16, "ideal ($T_1/p$\nda final)", fontsize=6.5, color=CINZA, va="center")
    for v in ("regioes", "intencoes", "final", "faixas"):
        ys = [med(f"E2_input200x200_{v}", exe_de[v], p, pasta) / 1000 for p in THREADS]
        ax.plot(THREADS, ys, "o-", color=CORES[v], lw=2 if v in ("final", "faixas") else 1.2, ms=3.5)
    pc = [p for p in THREADS if med("E2_input200x200_critical", exe_de["critical"], p, pasta)]
    yc = [med("E2_input200x200_critical", exe_de["critical"], p, pasta) / 1000 for p in pc]
    ax.plot(pc, yc, "s--", color=CORES["critical"], lw=1.2, ms=3.5)
    ax.text(pc[-1] * 1.12, yc[-1], "critical", fontsize=7, color="#222222", va="center")
    # Rótulos diretos à direita (evitam a legenda); afastados à mão para não se sobreporem.
    fim = {v: med(f"E2_input200x200_{v}", exe_de[v], 16, pasta) / 1000 for v in ("regioes", "intencoes", "final", "faixas")}
    ordem = sorted(fim, key=fim.get)
    pos = []
    for v in ordem:
        y = fim[v]
        if pos and y < pos[-1] * 1.22:
            y = pos[-1] * 1.22
        pos.append(y)
        ax.text(18.5, y, v, fontsize=7, color="#222222", va="center")
        ax.plot([16.6, 18.2], [fim[v], y], color=CORES[v], lw=0.8)
    ax.set(xscale="log", yscale="log", xlim=(0.85, 30), ylim=(0.4, 18), xlabel="threads $p$",
           title=f"{letra}: {nome_maquina(pasta)}")
    ax.set_xticks(THREADS)
    ax.set_xticklabels(THREADS)
    ax.set_yticks([0.5, 1, 2, 5, 10])
    ax.set_yticklabels(["0,5", "1", "2", "5", "10"])
    ax.minorticks_off()
    ax.spines[["top", "right"]].set_visible(False)
eixos[0][0].set_ylabel("tempo (s), input200x200")
fig.tight_layout(w_pad=1.5)
guardar(fig, "tempo_versoes")


# ------------------------------------------------------------------ tabela: final em todos os casos
# Duas tabelas com a mesma forma, uma grandeza cada: tempo (ms) e speedup face à sequencial.
# Linhas: casos fornecidos; colunas: A (T_seq, p = 1..16) e B (idem).
CASOS = [("input100x100", "100x100"), ("input100x100_unbal01", "100x100\\_unbal01"),
         ("input100x100_unbal02", "100x100\\_unbal02"), ("input200x200", "200x200")]
PASTAS = [DIR] + ([DIR2] if DIR2 else [])
tempos, speedups = [], []
for entrada, rot in CASOS:
    lt, ls = [f"\\texttt{{{rot}}}"], [f"\\texttt{{{rot}}}"]
    for pasta in PASTAS:
        ts = seq_ms(entrada, pasta)
        t = [med(f"E2_{entrada}_final", "ecosystem", p, pasta) for p in THREADS]
        lt += [f"{ts:.0f}"] + [f"{x:.0f}" for x in t]
        ls += [""] + [f"{ts / x:.2f}" for x in t]
    tempos.append(" & ".join(lt) + " \\\\")
    speedups.append(" & ".join(ls) + " \\\\")
open(os.path.join(TAB, "final_tempos.tex"), "w", encoding="utf-8").write("\n".join(tempos) + "\n")
open(os.path.join(TAB, "final_speedups.tex"), "w", encoding="utf-8").write(virgula("\n".join(speedups) + "\n"))

# ------------------------------------------------------------------ tabela: previsão faixas vs. final
# Pelo modelo T_p = T_1/p + b N_GEN t_bar(p): a faixas (b=6) ganha à final (b=2) se o trabalho que
# poupa, (T_1 - T_1^faixas)/p, for maior do que o custo das 4 barreiras a mais, 4 N_GEN t_bar(p).
linhas = []
acertos = 0
celulas = {}
for pasta, letra in [(DIR, "A")] + ([(DIR2, "B")] if DIR2 else []):
    tb = ler_tbar(pasta)
    t1f = med("E2_input200x200_final", "ecosystem", 1, pasta)
    t1x = med("E2_input200x200_faixas", exe_de["faixas"], 1, pasta)
    for p in (2, 4, 8, 16):
        poupa = (t1f - t1x) / p
        custa = 4 * n_gen("input200x200") * tb[p] / 1000
        prev = "faixas" if poupa > custa else "final"
        tf = med("E2_input200x200_final", "ecosystem", p, pasta)
        tx = med("E2_input200x200_faixas", exe_de["faixas"], p, pasta)
        ok = prev == ("faixas" if tx < tf else "final")
        acertos += ok
        celulas.setdefault(p, []).append(f"{poupa:.0f} & {custa:.0f} & \\texttt{{{prev}}} & {tf:.0f} & {tx:.0f} & "
                                         + ("\\checkmark" if ok else "$\\times$"))
linhas = [f"{p} & " + " & ".join(c) + " \\\\" for p, c in celulas.items()]
open(os.path.join(TAB, "previsao.tex"), "w", encoding="utf-8").write("\n".join(linhas) + "\n")
notas.append(f"Previsão faixas vs final pelo modelo: {acertos} acertos em {2 * len(linhas)}")

# ------------------------------------------------------------------ figura: onde vai o tempo (A)
# Decomposição medida do tempo da versão final em A: T = W_med + (W_max - W_med) + (T - W_max).
# W_t é o tempo de trabalho de cada thread (escrito em stderr). (W_max - W_med): espera por
# desequilíbrio; (T - W_max): sincronização (barreiras e troca de buffers). Losango: 2 N_GEN t_bar.
ESP = "resultados/espera_20261213.csv"
if os.path.exists(ESP):
    dados = {}
    for r in csv.DictReader(open(ESP)):
        dados.setdefault((r["input"], int(r["threads"])), []).append(
            (float(r["tempo_ms"]), float(r["trabalho_medio_ms"]), float(r["trabalho_max_ms"])))
    tb = ler_tbar(DIR)
    fig, eixos = plt.subplots(1, 3, figsize=(7.2, 2.3), sharey=True)
    linhas = []
    for ax, (entrada, rot) in zip(eixos, [("input100x100_unbal01", "100x100_unbal01"),
                                          ("input100x100", "100x100"), ("input200x200", "200x200")]):
        xs = np.arange(4)
        for i, p in enumerate((2, 4, 8, 16)):
            t, wm, wx = (statistics.median(c) for c in zip(*dados[(entrada, p)]))
            partes = [wm / t, (wx - wm) / t, (t - wx) / t]
            base = 0
            for frac, cor, hatch in zip(partes, (CORES["final"], "#f2b134", "#d9d9d9"), ("", "", "////")):
                ax.bar(i, frac, bottom=base, color=cor, width=0.62, edgecolor="white", lw=0.8, hatch=hatch)
                base += frac
            modelo = 2 * n_gen(entrada) * tb[p] / 1000 / t
            ax.plot(i, 1 - modelo, "D", color="#222222", ms=4)
            linhas.append(f"{rot} & {p} & {t:.0f} & {100 * partes[0]:.0f} & {100 * partes[1]:.0f} & "
                          f"{100 * partes[2]:.0f} & {100 * modelo:.0f} \\\\")
        ax.set(xticks=xs, xticklabels=[2, 4, 8, 16], xlabel="threads $p$", ylim=(0, 1), title=rot)
        ax.title.set_fontsize(8.5)
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="x", visible=False)
    eixos[0].set_ylabel("fração do tempo total")
    eixos[0].set_yticks([0, 0.25, 0.5, 0.75, 1])
    eixos[0].set_yticklabels(["0", "25%", "50%", "75%", "100%"])
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    eixos[2].legend([Patch(color=CORES["final"]), Patch(color="#f2b134"),
                     Patch(facecolor="#d9d9d9", hatch="////", edgecolor="white"),
                     Line2D([], [], marker="D", ls="", color="#222222", ms=4)],
                    ["trabalho", "espera: desequilíbrio", "espera: sincronização", "modelo (6)"],
                    fontsize=6.5, frameon=True, framealpha=0.9, loc="upper right", bbox_to_anchor=(1.02, 1.02))
    fig.tight_layout(w_pad=1)
    guardar(fig, "espera")
    open(os.path.join(TAB, "espera.tex"), "w", encoding="utf-8").write("\n".join(linhas) + "\n")

# ------------------------------------------------------------------ tabela: política de espera (E3)
linhas = []
for pasta, letra in [(DIR, "A")] + ([(DIR2, "B")] if DIR2 else []):
    cel = [letra]
    for p in (8, 16):
        a_ = med("E3_input200x200_espera_active", "ecosystem", p, pasta)
        b_ = med("E3_input200x200_espera_passive", "ecosystem", p, pasta)
        cel += [f"{a_:.0f}", f"{b_:.0f}", f"{100 * (b_ - a_) / a_:+.0f}\\,\\%"]
    linhas.append(" & ".join(cel) + " \\\\")
open(os.path.join(TAB, "politica.tex"), "w", encoding="utf-8").write("\n".join(linhas) + "\n")

# ------------------------------------------------------------------ figura: eficiência vs. granularidade
# x = trabalho de uma thread numa fase = T_1 / (2 N_GEN p); modelo E = 1 / (1 + t_bar(p) / x)
# (a equação do modelo de barreiras reescrita: a eficiência é trabalho / (trabalho + barreira)).
GRANDES = [("E2_input100x100_final", "input100x100"), ("E2_input100x100_unbal01_final", "input100x100_unbal01"),
           ("E2_input100x100_unbal02_final", "input100x100_unbal02"), ("E2_input200x200_final", "input200x200"),
           ("E4_forte_800x800", "forte_800x800"), ("E4_forte_1600x1600", "forte_1600x1600")]
fig, eixos = plt.subplots(1, len(maquinas), figsize=(7.2, 2.2), sharey=True, squeeze=False)
for ax, (pasta, letra) in zip(eixos[0], maquinas):
    custos = ler_tbar(pasta)
    for p, marca, cor in ((2, "s", "#9ecbf5"), (4, "^", "#5aa5ef"), (8, "o", "#257de0"), (16, "D", "#0b4f9c")):
        if letra == "B" and p == 16:
            continue   # em B, 16 threads são sobressubscrição (8 threads de hardware)
        xs, ys = [], []
        for nome, entrada in GRANDES:
            t1 = med(nome, "ecosystem", 1, pasta)
            tp = med(nome, "ecosystem", p, pasta)
            if t1 and tp:
                xs.append(1000 * t1 / (2 * n_gen(entrada) * p))   # microssegundos
                ys.append(t1 / (p * tp))
        ax.plot(xs, ys, marca, color=cor, ms=5, label=f"$p={p}$", ls="")
        xm = np.logspace(0.5, 4, 100)
        ax.plot(xm, 1 / (1 + custos[p] / xm), "-", color=cor, lw=1, alpha=0.8)
    ax.set(xscale="log", ylim=(0, 1.05), xlim=(5, 6000), xlabel="trabalho por thread e por fase, $x$ ($\\mu$s)",
           title=f"{letra}: {nome_maquina(pasta)}")
    ax.title.set_fontsize(9)
    ax.spines[["top", "right"]].set_visible(False)
eixos[0][0].set_ylabel("eficiência $E$")
eixos[0][0].legend(fontsize=7, frameon=False, loc="lower right")
fig.tight_layout(w_pad=1.5)
guardar(fig, "eficiencia_granularidade")

# ------------------------------------------------------------------ figura 2: modelo de barreiras
# T_p ~ T_1/p + (barreiras por geração) x N_GEN x t_barreira(p): trabalho dividido + custo fixo.
fig, eixos = plt.subplots(1, 3, figsize=(7.2, 2.3), sharey=True)
for ax, v in zip(eixos, ("final", "intencoes", "faixas")):
    nome = f"E2_input200x200_{v}"
    t1v = med(nome, exe_de[v], 1) / 1000
    medido = [med(nome, exe_de[v], p) / 1000 for p in THREADS]
    trabalho = [t1v / p for p in THREADS]
    barreira = [BARREIRAS[v] * G * tbar[p] / 1e6 for p in THREADS]
    x = np.arange(len(THREADS))
    ax.bar(x, trabalho, 0.7, color=CORES[v], alpha=0.85, label="$T_1/p$ (trabalho)",
           edgecolor="white", linewidth=1)
    ax.bar(x, barreira, 0.7, bottom=trabalho, color="#d9d9d9", hatch="///", edgecolor="#8c8c8c",
           linewidth=0.5, label="barreiras (modelo)")
    ax.plot(x, medido, "kD", ms=4, label="medido")
    ax.set(xticks=x, xticklabels=THREADS, xlabel="threads $p$",
           title=f"{v}: {BARREIRAS[v]} barreiras/geração", ylim=(0, 11.5))
    ax.title.set_fontsize(8.5)
    ax.spines[["top", "right"]].set_visible(False)
eixos[0].set_ylabel("tempo (s), A, input200x200")
legenda = [matplotlib.patches.Patch(color="#9a9a9a", label="$T_1/p$: trabalho dividido"),
           matplotlib.patches.Patch(facecolor="#d9d9d9", hatch="///", edgecolor="#8c8c8c",
                                    label="barreiras: $b\\cdot N_{GEN}\\cdot t_{bar}(p)$"),
           plt.Line2D([], [], color="k", marker="D", ls="", ms=4, label="tempo medido")]
eixos[2].legend(handles=legenda, fontsize=6.5, frameon=False, loc="upper right")
fig.tight_layout()
guardar(fig, "modelo_barreiras")

# ------------------------------------------------------------------ figura 3: escalonamentos
fig, eixos = plt.subplots(1, 2, figsize=(7.2, 2.5))
x = np.arange(len(INPUTS))
largura = 0.13
for i, m in enumerate(MODOS):
    t8 = [med(f"E1_{e}_{m}", "ecosystem", 8) for e in INPUTS]
    eixos[0].bar(x + (i - 2.5) * largura, t8, largura, label=NOME_MODO[m])
eixos[0].set(xticks=x, xticklabels=[e.replace("input100x100_", "").replace("input", "") for e in INPUTS], ylabel="tempo (ms), 8 threads")
eixos[0].tick_params(axis="x", labelsize=7)
eixos[0].legend(fontsize=6, ncol=2)
if deseq:
    for i, m in enumerate(MODOS):
        d = [statistics.median(deseq.get((e, m, 8), [np.nan])) for e in INPUTS[1:]]
        eixos[1].bar(np.arange(3) + (i - 2.5) * largura, d, largura, label=NOME_MODO[m])
    eixos[1].axhline(1, color="gray", ls="--", lw=0.8)
    eixos[1].set(xticks=np.arange(3), xticklabels=[e.replace("input100x100_", "").replace("input", "") for e in INPUTS[1:]],
                 ylabel="desequilíbrio (máx/média)", ylim=(0.9, None))
    eixos[1].tick_params(axis="x", labelsize=7)
fig.tight_layout(w_pad=2.5)
guardar(fig, "escalonamentos")

# ------------------------------------------------------------------ figura 4: escalabilidade forte e fraca (E4)
fig, eixos = plt.subplots(1, 2, figsize=(7.2, 2.5))
for v in ("final", "faixas", "intencoes", "regioes"):
    for entrada, estilo in (("forte_800x800", "o-"), ("forte_1600x1600", "s--")):
        nome = f"E4_{entrada}" + ("" if v == "final" else f"_{v}")
        s = seq_ms(entrada)
        ys = [s / med(nome, exe_de[v], p) if med(nome, exe_de[v], p) else np.nan for p in THREADS]
        eixos[0].plot(THREADS, ys, estilo, ms=3, color=CORES[v],
                      label=v if entrada == "forte_800x800" else None)
eixos[0].plot([1, 16], [1, 16], ":", color="gray", lw=0.8)
eixos[0].set(xlabel="threads $p$", ylabel="speedup vs. sequencial", xticks=THREADS,
             title="forte: 800² (—) e 1600² (- -)")
eixos[0].legend(fontsize=7)
fraca = [med(f"E4_fraca_{p:02d}t", "ecosystem", p) for p in THREADS]
eixos[1].plot(THREADS, [fraca[0] / t for t in fraca], "o-", color=CORES["final"])
eixos[1].axhline(1, color="gray", ls=":", lw=0.8)
eixos[1].set(xlabel="threads $p$ (mundo cresce com $p$)", ylabel="eficiência $T_1/T_p$",
             xticks=THREADS, ylim=(0, 1.1), title="fraca: final, ~400² células/thread")
fig.tight_layout(w_pad=2.5)
guardar(fig, "escalabilidade")
notas.append("Fraca (final): " + ", ".join(f"p={p}:{t:.0f}" for p, t in zip(THREADS, fraca)))

# ------------------------------------------------------------------ política de espera (E3)
for pol in ("active", "passive"):
    nome = f"E3_input200x200_espera_{pol}"
    notas.append(f"E3 {pol}: " + ", ".join(f"p={p}:{fmt(med(nome, 'ecosystem', p))}" for p in (8, 16)))

# ------------------------------------------------------------------ dispersão (para a metodologia)
disp = []
for f in glob.glob(os.path.join(DIR, "E*.csv")):
    for (e, p), v in ler(os.path.basename(f)[:-4]).items():
        if len(v) >= 5:
            q1, _, q3 = statistics.quantiles(v, n=4)
            disp.append(100 * (q3 - q1) / statistics.median(v))
notas.append(f"IQR relativo: mediana {statistics.median(disp):.1f}%, máximo {max(disp):.1f}% ({len(disp)} configurações)")

saida = os.path.join("resultados", f"analise_{os.path.basename(DIR)}.txt")
open(saida, "w", encoding="utf-8").write("\n".join(notas) + "\n")
print("\n".join(notas))
print(f"\nFiguras em {FIG}/, tabelas em {TAB}/, notas em {saida}")
