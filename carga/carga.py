"""Teste de carga do Sentinela rodando localmente (nunca contra producao).

Dois modos:
  tela   - um usuario por vez: tempo e tamanho de resposta de cada endpoint;
  carga  - N usuarios simultaneos, cada um pedindo as telas em ordem sorteada.

Credenciais pelas variaveis SEED_ADMIN_EMAIL e SEED_ADMIN_PASSWORD (as do banco local).

    python carga/carga.py tela  --cenario 10x1
    python carga/carga.py carga --cenario 10x1 --usuarios 1 10 25 50 --duracao 30
"""

import argparse
import csv
import json
import os
import random
import statistics
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8089"
SAIDA = Path(__file__).resolve().parent / "resultados"
TELAS = {
    "alertas": "/api/alertas",
    "dashboard": "/api/dashboard/stats",
    "fichas": "/api/fichas",
    "ocorrencias": "/api/ocorrencias",
    "sites": "/api/vistorias/sites",
    "vistorias_todas": "/api/vistorias",
    "visitas_todas": "/api/vistorias/visitas",
}
TIMEOUT = 60


def entrar() -> str:
    corpo = json.dumps({"email": os.environ["SEED_ADMIN_EMAIL"], "senha": os.environ["SEED_ADMIN_PASSWORD"]})
    req = urllib.request.Request(BASE + "/api/auth/login", corpo.encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.load(r)["token"]


def pedir(token: str, caminho: str) -> tuple[float, int, int]:
    """(ms, status HTTP ou 0 se estourou/caiu, bytes)."""
    req = urllib.request.Request(BASE + caminho, headers={"Authorization": f"Bearer {token}"})
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            corpo, status = r.read(), r.status
    except urllib.error.HTTPError as e:
        corpo, status = b"", e.code
    except Exception:
        corpo, status = b"", 0
    return (time.perf_counter() - inicio) * 1000, status, len(corpo)


def p95(v: list[float]) -> float:
    return sorted(v)[max(0, int(round(0.95 * len(v))) - 1)]


def gravar(nome: str, linhas: list[dict]) -> None:
    SAIDA.mkdir(exist_ok=True)
    caminho = SAIDA / nome
    novo = not caminho.exists()
    with caminho.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        if novo:
            w.writeheader()
        w.writerows(linhas)


def modo_tela(args, token) -> None:
    for nome, caminho in TELAS.items():
        frio = pedir(token, caminho)
        quentes = [pedir(token, caminho) for _ in range(args.repeticoes)]
        ms = [q[0] for q in quentes]
        linha = {"cenario": args.cenario, "tela": nome, "status": frio[1], "primeira_ms": round(frio[0], 1),
                 "mediana_ms": round(statistics.median(ms), 1), "p95_ms": round(p95(ms), 1),
                 "kb": round(frio[2] / 1024, 1)}
        print(linha, flush=True)
        gravar("telas.csv", [linha])


def modo_carga(args, token) -> None:
    for n in args.usuarios:
        medidas: list[tuple[str, float, int]] = []
        fim = time.time() + args.duracao

        def usuario(semente: int) -> None:
            rng = random.Random(semente)
            while time.time() < fim:
                nome = rng.choice(args.telas)
                ms, status, _ = pedir(token, TELAS[nome])
                medidas.append((nome, ms, status))
                time.sleep(rng.uniform(0.5, 1.5) * args.pausa)

        inicio = time.time()
        threads = [threading.Thread(target=usuario, args=(42 + i,)) for i in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        tempo = time.time() - inicio
        ms = [m[1] for m in medidas]
        linha = {"cenario": args.cenario, "rotulo": args.rotulo, "usuarios": n, "requisicoes": len(medidas),
                 "req_por_s": round(len(medidas) / tempo, 1), "mediana_ms": round(statistics.median(ms), 1),
                 "p95_ms": round(p95(ms), 1), "max_ms": round(max(ms), 1),
                 "erros": sum(1 for m in medidas if m[2] != 200)}
        print(linha, flush=True)
        gravar("carga.csv", [linha])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=("tela", "carga"))
    ap.add_argument("--cenario", required=True)
    ap.add_argument("--rotulo", default="atual")
    ap.add_argument("--repeticoes", type=int, default=10)
    ap.add_argument("--usuarios", type=int, nargs="+", default=[1, 10, 25, 50, 100])
    ap.add_argument("--duracao", type=float, default=30)
    ap.add_argument("--pausa", type=float, default=2.0, help="pausa media entre telas de um usuario (s)")
    ap.add_argument("--telas", nargs="+", default=list(TELAS), choices=list(TELAS))
    args = ap.parse_args()
    token = entrar()
    (modo_tela if args.modo == "tela" else modo_carga)(args, token)


if __name__ == "__main__":
    main()
