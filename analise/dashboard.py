"""Gera docs/dashboard.html: dashboard interativo, autocontido (abre sem internet).

Uso:
    python analise/dashboard.py
"""

import base64
import json
import sys

from graficos import RAIZ, carregar

CHAVE = ["estudo", "consulta_id", "variante", "modo_plano", "estatistica_tenant", "condicao",
         "empresas", "tamanho"]


def main() -> int:
    df = carregar(("A_", "B_", "C_"))
    df["no"] = df["nos"].str.split(">").map(lambda ns: next((n for n in ns if "Scan" in n), ns[0]))
    df["erro"] = df["linhas_reais_no_scan"] / df["linhas_estimadas"].where(df["linhas_estimadas"] > 0)
    g = df.groupby(CHAVE)
    t = g["tempo_exec_ms"].agg(med="median", p95=lambda s: s.quantile(0.95), n="count")
    t["erro"] = g["erro"].median()
    t["plano"] = g["no"].agg(lambda s: s.mode().iat[0])
    t = t.reset_index().round({"med": 4, "p95": 4, "erro": 3})
    dados = json.dumps(json.loads(t.to_json(orient="records")), separators=(",", ":"))
    destino = RAIZ / "docs" / "dashboard.html"
    modelo = (RAIZ / "analise" / "dashboard_modelo.html").read_text(encoding="utf-8")
    for nome in ("carga_limite.png", "carga_correcoes.png"):
        b64 = base64.b64encode((RAIZ / "analise" / "graficos" / nome).read_bytes()).decode()
        modelo = modelo.replace(f"../analise/graficos/{nome}", f"data:image/png;base64,{b64}")
    destino.write_text(modelo.replace("/*DADOS*/[]", dados), encoding="utf-8")
    print(destino, len(t), "linhas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
