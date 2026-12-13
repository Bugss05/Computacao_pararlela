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
CORES = {"final": "#1f77b4", "faixas": "#d62728", "regioes": "#2ca02c",
         "intencoes": "#9467bd", "critical": "#7f7f7f", "seq": "black"}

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
    return [f"{tp:.0f}", f"{ts / tp:.2f}", f"{s1:.2f}", f"{s1 / p:.2f}", fmt(kf, 3), fmt(peso_bar)]


linhas = []
notas.append(f"Final input200x200 ({melhor})")
for p in THREADS:
    c = celulas_final(DIR, tbar, p)
    if DIR2:
        c += celulas_final(DIR2, tbar2, p)
    linhas.append(f"{p} & " + " & ".join(c) + " \\\\")
open(os.path.join(TAB, "final.tex"), "w").write("\n".join(linhas) + "\n")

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
        bloco.append(f"\\textit{{deseq.\\ unbal01}} & " + " & ".join(
            fmt(statistics.median(deseq.get(("input100x100_unbal01", m, p), [0])), 2) for m in MODOS) + " \\\\")
    if p == 8:   # o relatório só tem espaço para 8 threads; os valores com 16 ficam nas notas
        linhas += bloco
open(os.path.join(TAB, "escalonamentos.tex"), "w").write("\n".join(linhas) + "\n")

# ------------------------------------------------------------------ tabela: escada de versões (E2 + E4)
VERSOES = ["regioes", "critical", "faixas", "intencoes", "final"]
exe_de = {v: ("ecosystem" if v == "final" else f"ecosystem_{v}") for v in VERSOES}
def linhas_escada(pasta):
    """Linhas da escada de versões de uma máquina: tempo no input200x200 para cada p e, no 800x800,
    o tempo com 1 thread e o melhor tempo (com o p em que foi obtido)."""
    linhas = [f"sequencial & {seq_ms('input200x200', pasta):.0f} & & & & & "
              f"{seq_ms('forte_800x800', pasta):.0f} & \\\\"]
    for v in VERSOES:
        c = [fmt(med(f"E2_input200x200_{v}", exe_de[v], p, pasta)) for p in THREADS]
        grande = "E4_forte_800x800" + ("" if v == "final" else f"_{v}")
        g = [med(grande, exe_de[v], p, pasta) for p in THREADS]
        g_best = min((t, p) for t, p in zip(g, THREADS) if t) if any(g) else None
        rot = f"\\textbf{{{v}}}" if v == "final" else f"\\texttt{{{v}}}"
        linhas.append(f"{rot} & " + " & ".join(c) + f" & {fmt(g[0])} & "
                      + (f"{g_best[0]:.0f} ({g_best[1]})" if g_best else "--") + " \\\\")
        notas.append(f"E2/E4 {nome_maquina(pasta)} {v}: 200x200 " + " ".join(c)
                     + f" | 800x800 p1={fmt(g[0])} melhor={g_best}")
    return linhas


linhas = linhas_escada(DIR)
if DIR2:   # um bloco por máquina, cada um com o nome da máquina por cima
    titulo = "\\multicolumn{{8}}{{@{{}}l}}{{\\textit{{{}}}}} \\\\"
    linhas = ([titulo.format(nome_maquina(DIR))] + linhas + ["\\midrule", titulo.format(nome_maquina(DIR2))]
              + linhas_escada(DIR2))
open(os.path.join(TAB, "escada.tex"), "w").write("\n".join(linhas) + "\n")

# ------------------------------------------------------------------ tabela: barreiras
linhas = ["Barreira ($\\mu$s) & " + " & ".join(f"{tbar[p]:.1f}" for p in THREADS) + " \\\\"]
for v in ("final", "intencoes", "faixas"):
    pct = []
    for p in THREADS:
        tp = med(f"E2_input200x200_{v}", exe_de[v], p)
        pct.append("--" if p == 1 else f"{100 * BARREIRAS[v] * G * tbar[p] / 1000 / tp:.0f}")
    linhas.append(f"\\% de $T_p$ em barreiras, \\texttt{{{v}}} ({BARREIRAS[v]}/ger.) & " + " & ".join(pct) + " \\\\")
open(os.path.join(TAB, "barreiras.tex"), "w").write("\n".join(linhas) + "\n")
notas.append("Barreira (us): " + ", ".join(f"p={p}:{tbar[p]:.1f}" for p in ps_bar))

# ------------------------------------------------------------------ figura 1: curva de speedup 1..16 (E5)
fig, eixos = plt.subplots(1, 2, figsize=(7.2, 2.7))
for ax, entrada in zip(eixos, ["input200x200", "forte_800x800"]):
    # Cada máquina em relação à sua própria sequencial; a 2.ª máquina (se houver) a tracejado.
    for pasta, estilo in ((DIR, "o-"), (DIR2, "s--")):
        if not pasta:
            continue
        s = seq_ms(entrada, pasta)
        for v in ("final", "faixas", "regioes"):
            nome = f"E5_{entrada}_{v}"
            exe = exe_de[v]
            ps = sorted(p for (e, p) in ler(nome, pasta) if e == exe)
            ax.plot(ps, [s / med(nome, exe, p, pasta) for p in ps], estilo, ms=2.5, lw=1,
                    color=CORES[v])
    ax.plot([1, 16], [1, 16], ":", color="gray", lw=0.8)
    ax.axvline(8, color="gray", ls=":", lw=0.8)
    ax.text(8.2, 0.5, "8 cores\nfísicos", fontsize=7, color="gray")
    ax.set(title=f"{entrada.replace('forte_', '')} ({n_gen(entrada)} gerações)", xlabel="threads $p$",
           xticks=[1, 2, 4, 6, 8, 10, 12, 14, 16], ylim=(0, None))
eixos[0].set_ylabel("speedup vs. sequencial (pull)")
# Legenda por baixo dos dois painéis: a cor diz a versão e o estilo da linha diz a máquina.
legenda = [plt.Line2D([], [], color=CORES[v], lw=1.5, label=v) for v in ("final", "faixas", "regioes")]
legenda += [plt.Line2D([], [], color="black", ls="-", marker="o", ms=2.5, lw=1, label=nome_maquina(DIR))]
if DIR2:
    legenda += [plt.Line2D([], [], color="black", ls="--", marker="s", ms=2.5, lw=1, label=nome_maquina(DIR2))]
legenda += [plt.Line2D([], [], color="gray", ls=":", lw=0.8, label="ideal")]
fig.legend(handles=legenda, loc="lower center", ncol=len(legenda), fontsize=7, frameon=False)
fig.tight_layout(rect=(0, 0.07, 1, 1))
guardar(fig, "speedup_curva")

# ------------------------------------------------------------------ figura 2: modelo de barreiras
# T_p ~ T_1/p + (barreiras por geração) x N_GEN x t_barreira(p): trabalho dividido + custo fixo.
fig, eixos = plt.subplots(1, 3, figsize=(7.2, 2.4), sharey=True)
for ax, v in zip(eixos, ("final", "intencoes", "faixas")):
    nome = f"E2_input200x200_{v}"
    t1v = med(nome, exe_de[v], 1) / 1000
    medido = [med(nome, exe_de[v], p) / 1000 for p in THREADS]
    trabalho = [t1v / p for p in THREADS]
    barreira = [BARREIRAS[v] * G * tbar[p] / 1e6 for p in THREADS]
    x = np.arange(len(THREADS))
    ax.bar(x, trabalho, color=CORES[v], alpha=0.55, label="$T_1/p$ (trabalho)")
    ax.bar(x, barreira, bottom=trabalho, color="orange", alpha=0.8, label="barreiras")
    ax.plot(x, medido, "kD", ms=4, label="medido")
    ax.set(xticks=x, xticklabels=THREADS, xlabel="threads $p$",
           title=f"{v}: {BARREIRAS[v]} barreiras/ger.")
eixos[0].set_ylabel("tempo (s), input200x200")
eixos[0].legend(fontsize=7)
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
