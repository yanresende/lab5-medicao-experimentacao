"""Gera docs/apresentacao.html: o dashboard usado na apresentacao (autocontido, sem internet).

    python analise/apresentacao.py
"""

import json

import pandas as pd

from graficos import RAIZ, carregar

EMP = [1, 2, 5, 10, 50]


def quartis(s: pd.Series) -> list[float]:
    """[p5, q1, mediana, q3, p95]"""
    return [round(float(v), 4) for v in s.quantile([0.05, 0.25, 0.5, 0.75, 0.95])]


def main() -> None:
    a = carregar(("A_", "C_"))
    b = carregar(("B_",))
    base = a[(a.consulta_id == "ocorrencias_unidade_data") & (a.variante == "u1|off0")]
    prod = base[(base.condicao == "producao") & (base.modo_plano == "custom")]
    d = {"emp": EMP}
    d["caixas"] = {e: [quartis(prod[(prod.estatistica_tenant == e) & (prod.empresas == n)].tempo_exec_ms)
                       for n in EMP] for e in ("ausente", "atualizada", "estendida")}
    blocos = prod.groupby(["estatistica_tenant", "empresas"]).shared_hit.median()
    d["blocos"] = {e: [float(blocos[e][n]) for n in EMP] for e in ("ausente", "atualizada", "estendida")}

    # mapa de calor: quantas vezes mais lento sem estatistica (indices de producao, plano customizado)
    m = a[(a.condicao == "producao") & (a.modo_plano == "custom") & (a.estatistica_tenant != "estendida")]
    g = m.groupby(["consulta_id", "variante", "empresas", "estatistica_tenant"]).tempo_exec_ms.median().unstack()
    r = g.ausente / g.atualizada
    d["calor"] = []
    # estatistica comum dividida pela estendida; None quando o plano e o mesmo (diferenca e so ruido de sessao)
    e = a[(a.condicao == "producao") & (a.modo_plano == "custom")]
    ge = e.groupby(["consulta_id", "variante", "empresas", "estatistica_tenant"])
    te, planos = ge.tempo_exec_ms.median().unstack(), ge.nos.first().unstack()
    d["calor_est"] = []
    for consulta, variante, nome in [("ocorrencias_unidade_data", "u1|off0", "Ocorrências, 1ª página"),
                                     ("ocorrencias_unidade_data", "u1|off500", "Ocorrências, página distante"),
                                     ("fichas_data_sem_foto", "u1", "Fichas sem foto"),
                                     ("fichas_nome", "u1", "Fichas por nome (controle)")]:
        variantes = m[m.consulta_id == consulta].variante.unique()
        v = variante if variante in variantes else sorted(x for x in variantes if x.startswith("u1"))[0]
        d["calor"].append([nome, [round(float(r[(consulta, v, n)]), 1) for n in EMP]])
        d["calor_est"].append([nome, [None if planos.atualizada[(consulta, v, n)] == planos.estendida[(consulta, v, n)]
                                      else round(float(te.atualizada[(consulta, v, n)] / te.estendida[(consulta, v, n)]), 1)
                                      for n in EMP]])

    gen = base[(base.modo_plano == "generic") & (base.estatistica_tenant == "atualizada")]
    med = gen.groupby(["condicao", "empresas"]).tempo_exec_ms.median()
    d["p2"] = {c: [round(float(med[c][n]), 4) for n in EMP]
               for c in ("sem_indice", "producao", "tenant_unidade_data", "tenant_data")}
    cus = base[(base.modo_plano == "custom") & (base.estatistica_tenant == "atualizada")]
    med_c = cus.groupby(["condicao", "empresas"]).tempo_exec_ms.median()
    d["p2c"] = {c: [round(float(med_c[c][n]), 4) for n in EMP] for c in d["p2"]}

    sem = base[(base.condicao == "sem_indice") & (base.modo_plano == "custom") & (base.linhas_estimadas > 0)].copy()
    sem["erro"] = sem.linhas_reais_no_scan / sem.linhas_estimadas
    err = sem.groupby(["estatistica_tenant", "empresas"]).erro.median()
    d["erro"] = {e: [round(float(err[e][n]), 2) for n in EMP] for e in ("ausente", "atualizada", "estendida")}

    v = b[(b.modo_plano == "custom") & (b.variante == "u1")]
    bancos = [(1, 350), (1, 1000), (1, 8000), (5, 40000)]
    d["p3"] = [[round(float(v[(v.consulta_id == q) & (v.condicao == c) & (v.empresas == e)
                              & (v.tamanho == t)].tempo_exec_ms.median()), 3) for e, t in bancos]
               for q, c in [("vistorias_alertas", "sem_indice"), ("vistorias_alertas", "com_indice"),
                            ("vistorias_alertas_reescrita", "sem_indice")]]

    res = RAIZ / "carga" / "resultados"
    c = pd.read_csv(res / "carga.csv").drop_duplicates(["cenario", "rotulo", "usuarios"], keep="last")
    d["carga"] = {f"{k[0]}|{k[1]}": g.sort_values("usuarios")[
        ["usuarios", "req_por_s", "mediana_ms", "p95_ms", "erros"]].to_dict("records")
        for k, g in c.groupby(["cenario", "rotulo"])}
    t = pd.read_csv(res / "telas.csv").drop_duplicates(["cenario", "tela"], keep="last")
    d["telas"] = {f"{r.cenario}|{r.tela}": [r.mediana_ms, r.kb] for r in t.itertuples()}

    modelo = (RAIZ / "analise" / "apresentacao_modelo.html").read_text(encoding="utf-8")
    destino = RAIZ / "docs" / "apresentacao.html"
    destino.write_text(modelo.replace("/*DADOS*/{}", json.dumps(d, separators=(",", ":"))), encoding="utf-8")
    print(destino)


if __name__ == "__main__":
    main()
