"""Itens do plano de analise (PROPOSTA.md, secao 9) que complementam analisar.py:
Shapiro-Wilk por celula, inclinacao da regressao do tempo sobre log2(empresas) (P2),
intervalo de confianca de 95% (bootstrap) da diferenca de medianas e boxplots.

Uso:
    python analise/complementar.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from graficos import COR, EMPRESAS, FUNDO, SAIDA as GRAFICOS, carregar, estilo, ms, plt, FuncFormatter

SAIDA = Path(__file__).resolve().parent / "resultados"
CELULA = ["estudo", "consulta_id", "variante", "condicao", "modo_plano", "estatistica_tenant",
          "empresas", "tamanho"]
REAMOSTRAS = 2000


def normalidade(df: pd.DataFrame) -> pd.DataFrame:
    linhas = []
    for chave, g in df.groupby(CELULA):
        x = g["tempo_exec_ms"].to_numpy()
        if len(x) < 3 or np.ptp(x) == 0:
            continue
        w, p = stats.shapiro(x)
        linhas.append({**dict(zip(CELULA, chave)), "n": len(x), "w": w, "p_valor": p,
                       "assimetria": stats.skew(x)})
    return pd.DataFrame(linhas)


def regressao(df: pd.DataFrame) -> pd.DataFrame:
    """tempo = a + b * log2(empresas): b e o acrescimo em ms a cada dobra de empresas."""
    chaves = ["consulta_id", "variante", "condicao", "modo_plano", "estatistica_tenant"]
    linhas = []
    for chave, g in df[df["estudo"] == "v2"].groupby(chaves):
        r = stats.linregress(np.log2(g["empresas"]), g["tempo_exec_ms"])
        margem = stats.t.ppf(0.975, len(g) - 2) * r.stderr
        linhas.append({**dict(zip(chaves, chave)), "ms_por_dobra": r.slope,
                       "ic95_inf": r.slope - margem, "ic95_sup": r.slope + margem,
                       "r2": r.rvalue ** 2, "n": len(g)})
    return pd.DataFrame(linhas)


def ic_mediana(a: np.ndarray, b: np.ndarray, rng) -> tuple[float, float, float]:
    """Diferenca das medianas (a - b) e IC95 percentil por bootstrap."""
    d = (np.median(rng.choice(a, (REAMOSTRAS, len(a))), axis=1)
         - np.median(rng.choice(b, (REAMOSTRAS, len(b))), axis=1))
    return float(np.median(a) - np.median(b)), *map(float, np.percentile(d, [2.5, 97.5]))


def intervalos(df: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    linhas = []

    def comparar(nome, base, coluna, a, b, chaves):
        for chave, g in base.groupby(chaves):
            x = g.loc[g[coluna] == a, "tempo_exec_ms"].to_numpy()
            y = g.loc[g[coluna] == b, "tempo_exec_ms"].to_numpy()
            if len(x) < 3 or len(y) < 3:
                continue
            dif, inf, sup = ic_mediana(x, y, rng)
            linhas.append({"comparacao": nome, **dict(zip(chaves, chave)), "dif_medianas_ms": dif,
                           "ic95_inf_ms": inf, "ic95_sup_ms": sup})

    v2 = df[df["estudo"] == "v2"]
    chaves = ["consulta_id", "variante", "condicao", "modo_plano", "empresas", "tamanho"]
    comparar("P1 ausente - atualizada", v2, "estatistica_tenant", "ausente", "atualizada", chaves)
    comparar("C atualizada - estendida", v2, "estatistica_tenant", "atualizada", "estendida", chaves)
    vis = df[df["estudo"] == "vistorias"]
    comparar("P3 sem_indice - com_indice", vis, "condicao", "sem_indice", "com_indice",
             ["consulta_id", "variante", "modo_plano", "empresas", "tamanho"])
    return pd.DataFrame(linhas)


def caixas(ax, grupos, series, titulo) -> None:
    """grupos: rotulos do eixo x; series: [(nome, cor, [amostra por grupo])]."""
    largura = 0.8 / len(series)
    for i, (nome, cor, amostras) in enumerate(series):
        pos = np.arange(len(grupos)) - 0.4 + largura * (i + 0.5)
        ax.boxplot(amostras, positions=pos, widths=largura * 0.8, patch_artist=True, label=nome,
                   boxprops={"facecolor": cor, "edgecolor": cor},
                   medianprops={"color": "#0b0b0b"}, whiskerprops={"color": cor},
                   capprops={"color": cor},
                   flierprops={"markersize": 3, "markeredgecolor": cor})
    ax.set_xticks(range(len(grupos)))
    ax.set_xticklabels(grupos)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(ms))
    ax.set_ylabel("Tempo de execução")
    ax.set_title(titulo)
    ax.legend(loc="upper left")


def boxplots(df: pd.DataFrame) -> None:
    def figura(nome, grupos, series, titulo, eixo_x, nota):
        fig, ax = plt.subplots(figsize=(8, 4.5))
        caixas(ax, grupos, series, titulo)
        ax.set_xlabel(eixo_x)
        ax.margins(y=0.2)
        fig.text(0.01, 0.01, nota, fontsize=8, color="#52514e")
        fig.tight_layout(rect=(0, 0.03, 1, 1))
        fig.savefig(GRAFICOS / nome, dpi=150)
        plt.close(fig)

    s = df[(df["consulta_id"] == "ocorrencias_unidade_data") & (df["variante"] == "u1|off0")
           & (df["condicao"] == "producao") & (df["modo_plano"] == "custom")]
    series = [(n, COR[c], [s.loc[(s["estatistica_tenant"] == e) & (s["empresas"] == k), "tempo_exec_ms"]
                           for k in EMPRESAS])
              for e, n, c in [("ausente", "Sem estatística", 1), ("atualizada", "Com estatística", 0),
                              ("estendida", "Estendida", 2)]]
    figura("boxplot_p1.png", [str(k) for k in EMPRESAS], series, "P1: distribuição dos tempos",
           "Empresas no banco", "Ocorrências da unidade 1, índices de produção, plano customizado.")

    v = df[(df["estudo"] == "vistorias") & (df["modo_plano"] == "custom") & (df["variante"] == "u1")]
    bancos = [(1, 350), (1, 1000), (1, 8000), (5, 40000)]
    series = [(n, COR[c], [v.loc[(v["consulta_id"] == q) & (v["condicao"] == k) & (v["empresas"] == e)
                                 & (v["tamanho"] == t), "tempo_exec_ms"] for e, t in bancos])
              for q, k, n, c in [("vistorias_alertas", "sem_indice", "Original, sem índice", 1),
                                 ("vistorias_alertas", "com_indice", "Original, com índice", 0),
                                 ("vistorias_alertas_reescrita", "sem_indice", "Reescrita, sem índice", 2)]]
    figura("boxplot_p3.png", ["350", "1.000", "8.000", "8.000 × 5"], series,
           "P3: distribuição dos tempos", "Vistorias no banco",
           "Consulta de alertas, unidade 1, plano customizado.")


def main() -> int:
    df = carregar(("A_", "B_", "C_"))
    estilo()
    for nome, tabela in [("normalidade", normalidade(df)), ("regressao_p2", regressao(df)),
                         ("intervalos", intervalos(df))]:
        tabela.to_csv(SAIDA / f"{nome}.csv", index=False)
        print(nome, len(tabela))
    boxplots(df)
    n = pd.read_csv(SAIDA / "normalidade.csv")
    print(f"Shapiro p<0,05: {(n.p_valor < 0.05).mean():.1%} de {len(n)}; assimetria mediana {n.assimetria.median():.2f}")
    r = pd.read_csv(SAIDA / "regressao_p2.csv")
    print(r[(r.consulta_id == "ocorrencias_unidade_data") & (r.variante == "u1|off0")].to_string(index=False))
    i = pd.read_csv(SAIDA / "intervalos.csv")
    q = i[(i.consulta_id == "ocorrencias_unidade_data") & (i.variante == "u1|off0") & (i.modo_plano == "custom") & (i.condicao == "producao")]
    print(q.to_string(index=False))
    p3 = i[(i.comparacao.str.startswith("P3")) & (i.consulta_id == "vistorias_alertas") & (i.variante == "u1") & (i.modo_plano == "custom")]
    print(p3.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
