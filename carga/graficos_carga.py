"""Graficos do teste de carga: analise/graficos/carga_limite.png e carga_correcoes.png."""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "analise"))
from graficos import COR, FUNDO, SAIDA, FuncFormatter, estilo, plt  # noqa: E402

RES = Path(__file__).resolve().parent / "resultados"


def figura(series, titulo, nome) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for (rotulo, d), cor in zip(series, COR):
        ax.plot(d["usuarios"], d["p95_ms"] / 1000, marker="o", color=cor, label=rotulo,
                markeredgecolor=FUNDO)
        for _, r in d[d["erros"] > 0].iterrows():
            ax.annotate(f"{int(r.erros)} erros", (r.usuarios, r.p95_ms / 1000), fontsize=8,
                        xytext=(-45, 4), textcoords="offset points", color=cor)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g} s".replace(".", ",")))
    ax.set_xlabel("Usuários simultâneos (1 tela a cada 5 s)")
    ax.set_ylabel("p95 do tempo de resposta")
    ax.set_title(titulo)
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(SAIDA / nome, dpi=150)
    plt.close(fig)


def main() -> None:
    estilo()
    c = pd.read_csv(RES / "carga.csv").drop_duplicates(["cenario", "rotulo", "usuarios"], keep="last")
    c = c.sort_values("usuarios")

    def sel(cenario, rotulo="atual"):
        return c[(c.cenario == cenario) & (c.rotulo == rotulo)]

    figura([("2 estados, 1 ano", sel("02x1")), ("26 estados, 1 ano", sel("26x1")),
            ("26 estados, 5 anos", sel("26x5"))], "Onde o sistema atual chega ao limite", "carga_limite.png")
    figura([("Atual (10 conexões)", sel("26x5")), ("30 conexões", sel("26x5", "pool30")),
            ("Paginação", sel("26x5", "paginado")), ("Paginação + 30 conexões", sel("26x5", "paginado_pool30"))],
           "26 estados, 5 anos: efeito de cada correção", "carga_correcoes.png")


if __name__ == "__main__":
    main()
