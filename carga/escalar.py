"""Cresce o banco local do Sentinela ate N estados (uma unidade por estado, empresa 1).

Clona as linhas ficticias do dev-seed (backend/dev-seed do Sentinela) ate o volume por estado.
Volume por estado = cerca de metade do de producao em 2026-11-24 (que tinha 2 estados).
E incremental: so cria o que falta. NUNCA rodar contra um banco que nao seja o do laboratorio.

    python carga/escalar.py --estados 10 --anos 1
"""

import argparse

import psycopg

DSN = "host=127.0.0.1 port=5441 dbname=sentinela_lab user=postgres password=lab5local"
UFS = ["MG", "ES", "SP", "RJ", "BA", "PR", "RS", "PE", "CE", "PA", "SC", "GO", "MA", "AM", "PB", "MT",
       "RN", "PI", "AL", "MS", "SE", "RO", "TO", "AC", "AP", "RR"]
# tabela: (linhas por estado, coluna do pai, tabela pai)
VOLUME = {
    "fichas": (4000, None, None),
    "ficha_historicos": (800, "ficha_id", "fichas"),
    "ocorrencias": (500, None, None),
    "visitas": (400, "ocorrencia_id", "ocorrencias"),
    "vistorias": (175, None, None),
    "vistoria_visitas": (305, "vistoria_id", "vistorias"),
    "vulnerabilidades": (210, "vistoria_id", "vistorias"),
}


def preparar(conn) -> None:
    """Guarda as linhas originais do seed como molde (uma vez)."""
    conn.execute("CREATE SCHEMA IF NOT EXISTS lab")
    for t in VOLUME:
        conn.execute(f"CREATE TABLE IF NOT EXISTS lab.molde_{t} AS SELECT * FROM public.{t}")
    # O seed nao cria visitas de vistoria: o molde e sintetico (datas nos ultimos 180 dias).
    if not conn.execute("SELECT 1 FROM lab.molde_vistoria_visitas LIMIT 1").fetchone():
        conn.execute("""INSERT INTO lab.molde_vistoria_visitas (id, tenant_id, data_visita, hora_visita, equipe,
                        observacao, vistoria_id)
                        SELECT g, 1, current_date - (g % 180), time '10:00', 'Equipe ' || (g % 5),
                               'Passagem ficticia de teste, sem alteracoes no local.', 0
                        FROM generate_series(1, 200) g""")


def clonar(conn, tabela: str, unidade: int, uf: str, alvo: int, pai: str | None, tabela_pai: str | None) -> int:
    tem_unidade = conn.execute("SELECT 1 FROM information_schema.columns WHERE table_schema='public' "
                               "AND table_name=%s AND column_name='unidade_id'", (tabela,)).fetchone()
    if tem_unidade:
        atual = conn.execute(f"SELECT count(*) FROM {tabela} WHERE unidade_id=%s", (unidade,)).fetchone()[0]
    else:
        atual = conn.execute(f"SELECT count(*) FROM {tabela} f JOIN {tabela_pai} p ON p.id=f.{pai} "
                             "WHERE p.unidade_id=%s", (unidade,)).fetchone()[0]
    falta = alvo - atual
    if falta <= 0:
        return 0
    troca = ["'id', nextval(pg_get_serial_sequence(%(t)s, 'id'))"]
    if tem_unidade:
        troca.append("'unidade_id', %(u)s::bigint")
    juncao = ""
    if pai:
        troca.append(f"'{pai}', pais.ids[1 + g %% array_length(pais.ids, 1)]")
        juncao = (f", (SELECT array_agg(id) AS ids FROM {tabela_pai} WHERE unidade_id=%(u)s) pais")
    conn.execute(
        f"""INSERT INTO {tabela}
            SELECT (jsonb_populate_record(NULL::{tabela},
                    to_jsonb(m) || jsonb_build_object({', '.join(troca)}))).*
            FROM generate_series(1, %(n)s) g
            JOIN (SELECT x.*, row_number() OVER () AS rn, count(*) OVER () AS total
                  FROM lab.molde_{tabela} x) m ON m.rn = 1 + g %% m.total
            {juncao}""",
        {"t": tabela, "u": unidade, "n": falta})
    return falta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--estados", type=int, required=True)
    ap.add_argument("--anos", type=int, default=1, help="multiplica o volume (dados acumulados)")
    args = ap.parse_args()
    with psycopg.connect(DSN, autocommit=True) as conn:
        preparar(conn)
        for uf in UFS[: args.estados]:
            linha = conn.execute("SELECT id FROM unidades WHERE tenant_id=1 AND codigo=%s", (uf,)).fetchone()
            if not linha:
                linha = conn.execute("INSERT INTO unidades (tenant_id, codigo, nome, uf, ativo, fuso) VALUES "
                                     "(1, %s, %s, %s, true, 'America/Sao_Paulo') RETURNING id",
                                     (uf, uf, uf)).fetchone()
            with conn.transaction():
                for tabela, (n, pai, tabela_pai) in VOLUME.items():
                    clonar(conn, tabela, linha[0], uf, n * args.anos, pai, tabela_pai)
        conn.execute("ANALYZE")
        for t in VOLUME:
            print(t, conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0], end="; ")
        print("\nbanco:", conn.execute("SELECT pg_size_pretty(pg_database_size(current_database()))").fetchone()[0])


if __name__ == "__main__":
    main()
