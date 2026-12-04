"""Graficos do relatorio final (dashboard estatico, ver PROPOSTA.md, secao 9, item 7).

Le os CSV de dados/ (Matrizes A, B e, se existir, C) e grava PNG em analise/graficos/:
  1. p1_estatistica.png  - listagem de ocorrencias da unidade 1: tempo por numero de
                           empresas, com estatistica ausente, atualizada e estendida;
  2. p2_escala.png       - mesma consulta, plano generico, estatistica atualizada:
                           tempo por numero de empresas em cada configuracao de indices;
  3. erro_estimativa.png - linhas reais / estimadas por numero de empresas;
  4. p3_vistorias.png    - consulta de alertas de vistorias, original e reescrita,
                           sem e com indice, por tamanho do banco.

Os numeros de cada grafico ficam tambem em analise/graficos/dados_graficos.csv (visao em
tabela). Todos os eixos de tempo sao logaritmicos, porque os tempos vao de 0,05 ms a 1 s.

Uso:
    python analise/graficos.py
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = Path(__file__).resolve().parent / "graficos"

# Paleta categorica em ordem fixa (validada para daltonismo): azul, laranja, verde-agua, amarelo.
COR = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
TEXTO, TEXTO_2, GRADE, FUNDO = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
EMPRESAS = [1, 2, 5, 10, 50]


def estilo() -> None:
    plt.rcParams.update({
        "figure.facecolor": FUNDO, "axes.facecolor": FUNDO, "savefig.facecolor": FUNDO,
        "axes.edgecolor": GRADE, "axes.labelcolor": TEXTO_2, "axes.titlecolor": TEXTO,
        "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRADE, "grid.linewidth": 0.8,
        "xtick.color": TEXTO_2, "ytick.color": TEXTO_2, "font.size": 10,
        "legend.frameon": False, "lines.linewidth": 2, "lines.markersize": 7,
    })


def ms(valor, _pos=None) -> str:
    if valor >= 1:
        return f"{valor:g} ms".replace(".", ",")
    return f"{valor:.2f} ms".rstrip("0").replace(".", ",")


def eixo_empresas(ax) -> None:
    ax.set_xscale("log")
    ax.set_xticks(EMPRESAS)
    ax.set_xticklabels([str(e) for e in EMPRESAS])
    ax.minorticks_off()
    ax.set_xlabel("Empresas no banco (8.000 linhas por empresa)")


def carregar(prefixos: tuple[str, ...]) -> pd.DataFrame:
    arquivos = [p for pref in prefixos for p in sorted((RAIZ / "dados").glob(f"{pref}*.csv"))]
    df = pd.concat([pd.read_csv(p) for p in arquivos], ignore_index=True)
    return df[df["estourou_timeout"] != 1]


def linha(ax, x, y, rotulo, cor, marcador="o") -> None:
    ax.plot(x, y, marker=marcador, color=cor, label=rotulo,
            markeredgecolor=FUNDO, markeredgewidth=1.5)


def salvar(fig, nome: str, fonte: str) -> None:
    fig.text(0.01, 0.01, fonte, color=TEXTO_2, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(SAIDA / nome, dpi=150)
    plt.close(fig)
    print(f"analise/graficos/{nome}")


def grafico_p1(a: pd.DataFrame, tabela: list) -> None:
    sel = a[(a["consulta_id"] == "ocorrencias_unidade_data") & (a["variante"] == "u1|off0")
            & (a["condicao"] == "producao") & (a["modo_plano"] == "custom")]
    med = sel.groupby(["estatistica_tenant", "empresas"])["tempo_exec_ms"].median()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    estados = [("ausente", "Sem estatística (produção hoje)", COR[1]),
               ("atualizada", "Com estatística (ANALYZE)", COR[0]),
               ("estendida", "ANALYZE + estatística estendida", COR[2])]
    for estado, rotulo, cor in estados:
        if estado not in med.index.get_level_values(0):
            continue
        serie = med[estado].reindex(EMPRESAS).dropna()
        linha(ax, list(serie.index), list(serie.values), rotulo, cor)
        tabela += [{"grafico": "p1", "serie": estado, "x": e, "mediana_ms": v} for e, v in serie.items()]
    eixo_empresas(ax)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(ms))
    ax.set_ylabel("Tempo mediano de execução")
    ax.set_xlim(0.8, 65)
    ax.set_title("P1: sem estatística, a listagem fica até 37 vezes mais lenta")
    ax.legend(loc="upper left")
    salvar(fig, "p1_estatistica.png",
           "Listagem de ocorrências da unidade 1, primeira página, índices de produção, plano customizado. "
           "30 medições por ponto.")


def grafico_p2(a: pd.DataFrame, tabela: list) -> None:
    sel = a[(a["consulta_id"] == "ocorrencias_unidade_data") & (a["variante"] == "u1|off0")
            & (a["modo_plano"] == "generic") & (a["estatistica_tenant"] == "atualizada")]
    med = sel.groupby(["condicao", "empresas"])["tempo_exec_ms"].median()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    configs = [("sem_indice", "Sem índice", COR[1]),
               ("producao", "Produção (V2 + índice de tenant)", COR[0]),
               ("tenant_unidade_data", "(tenant, unidade, data)", COR[3]),
               ("tenant_data", "(tenant, data)", COR[2])]
    for cond, rotulo, cor in configs:
        serie = med[cond].reindex(EMPRESAS).dropna()
        linha(ax, list(serie.index), list(serie.values), rotulo, cor)
        tabela += [{"grafico": "p2", "serie": cond, "x": e, "mediana_ms": v} for e, v in serie.items()]
    eixo_empresas(ax)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(ms))
    ax.set_ylabel("Tempo mediano de execução")
    ax.set_xlim(0.8, 65)
    ax.set_title("P2: só (tenant_id, data) fica estável de 1 a 50 empresas")
    ax.legend(loc="upper left")
    salvar(fig, "p2_escala.png",
           "Listagem de ocorrências da unidade 1, primeira página, plano genérico (o do driver Java), "
           "estatística atualizada. 30 medições por ponto.")


def grafico_erro(a: pd.DataFrame, tabela: list) -> None:
    sel = a[(a["consulta_id"] == "ocorrencias_unidade_data") & (a["variante"] == "u1|off0")
            & (a["condicao"] == "sem_indice") & (a["modo_plano"] == "custom")
            & (a["linhas_estimadas"] > 0)].copy()
    sel["erro"] = sel["linhas_reais_no_scan"] / sel["linhas_estimadas"]
    med = sel.groupby(["estatistica_tenant", "empresas"])["erro"].median()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    estados = [("ausente", "Sem estatística", COR[1]),
               ("atualizada", "Com estatística", COR[0]),
               ("estendida", "Com estatística estendida", COR[2])]
    for estado, rotulo, cor in estados:
        if estado not in med.index.get_level_values(0):
            continue
        serie = med[estado].reindex(EMPRESAS).dropna()
        linha(ax, list(serie.index), list(serie.values), rotulo, cor)
        tabela += [{"grafico": "erro", "serie": estado, "x": e, "erro_mediano": v} for e, v in serie.items()]
    ax.axhline(1, color=TEXTO_2, linewidth=1, linestyle="--")
    ax.annotate("estimativa exata", (1, 1), xytext=(0, 4), textcoords="offset points",
                color=TEXTO_2, fontsize=8)
    eixo_empresas(ax)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{v:g}×".replace(".", ",")))
    ax.set_ylabel("Linhas reais ÷ linhas estimadas")
    ax.set_ylim(top=3000)
    ax.set_xlim(0.8, 65)
    ax.set_title("Erro de estimativa do planejador no primeiro nó de varredura")
    ax.legend(loc="upper left")
    salvar(fig, "erro_estimativa.png",
           "Ocorrências da unidade 1, sem índice (o Seq Scan lê todas as linhas, sem corte do LIMIT), "
           "plano customizado. Mediana de 30 medições.")


def grafico_p3(b: pd.DataFrame, tabela: list) -> None:
    sel = b[b["modo_plano"] == "custom"]
    med = sel.groupby(["consulta_id", "condicao", "empresas", "tamanho"])["tempo_exec_ms"].median()
    bancos = [(1, 350, "350\n(volume real)"), (1, 1000, "1.000"), (1, 8000, "8.000"),
              (5, 40000, "8.000 × 5\nempresas")]
    series = [("vistorias_alertas", "sem_indice", "Original, sem índice", COR[1], "o"),
              ("vistorias_alertas", "com_indice", "Original, com índice", COR[0], "s"),
              ("vistorias_alertas_reescrita", "sem_indice", "Reescrita, sem índice", COR[2], "^"),
              ("vistorias_alertas_reescrita", "com_indice", "Reescrita, com índice", COR[3], "D")]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    xs = list(range(len(bancos)))
    for consulta, cond, rotulo, cor, marcador in series:
        ys = [med.get((consulta, cond, emp, tam)) for emp, tam, _ in bancos]
        ax.plot(xs, ys, marker=marcador, color=cor, label=rotulo,
                markeredgecolor=FUNDO, markeredgewidth=1.5)
        tabela += [{"grafico": "p3", "serie": f"{consulta}|{cond}", "x": r.replace("\n", " "),
                    "mediana_ms": y} for (_, _, r), y in zip(bancos, ys)]
    ax.set_xticks(xs)
    ax.set_xticklabels([r for _, _, r in bancos])
    ax.minorticks_off()
    ax.set_xlabel("Vistorias no banco")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(ms))
    ax.set_ylabel("Tempo mediano de execução")
    ax.set_title("P3: sem índice, a consulta de alertas cresce quase ao quadrado")
    ax.legend(loc="upper left")
    salvar(fig, "p3_vistorias.png",
           "Consulta de alertas de vistorias, unidade 1, plano customizado, estatística de tenant_id ausente. "
           "30 medições por ponto.")


def main() -> int:
    estilo()
    SAIDA.mkdir(parents=True, exist_ok=True)
    tabela: list[dict] = []
    a = carregar(("A_", "C_"))
    b = carregar(("B_",))
    grafico_p1(a, tabela)
    grafico_p2(a, tabela)
    grafico_erro(a, tabela)
    grafico_p3(b, tabela)
    pd.DataFrame(tabela).to_csv(SAIDA / "dados_graficos.csv", index=False)
    print("analise/graficos/dados_graficos.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
