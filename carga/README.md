# Parte 2: teste de carga do Sentinela completo (local)

Roda o backend real (Spring Boot, migrações Flyway) contra um PostgreSQL 17 em Docker, com dados fictícios. **Nunca contra produção.**

1. Gerar o `.jar` do backend do Sentinela (`./mvnw -DskipTests package`) numa cópia do repositório.
2. Subir o PostgreSQL (`postgres:17-alpine`, porta 5441, banco `sentinela_lab`) e o backend na porta 8089, com `PG*`, `JWT_SECRET`, `TOTP_ENCRYPTION_KEY`, `SEED_ADMIN_EMAIL` e `SEED_ADMIN_PASSWORD` de teste.
3. Banco vazio: a migração V97 falha porque o Hibernate já criou as colunas. No banco do laboratório, remover as colunas e tabelas das migrações 97 a 105 criadas pelo Hibernate e subir de novo.
4. Carregar `backend/dev-seed/dados_teste.sql` (colunas booleanas e inteiras obrigatórias precisaram de valor padrão).
5. Crescer e medir:

```powershell
.\.venv\Scripts\python carga/escalar.py --estados 26 --anos 5
```

```powershell
.\.venv\Scripts\python carga/carga.py tela --cenario 26x5
```

```powershell
.\.venv\Scripts\python carga/carga.py carga --cenario 26x5 --usuarios 25 50 100 200 --duracao 45 --pausa 5 --telas alertas alertas dashboard fichas fichas ocorrencias ocorrencias sites vistorias_todas visitas_todas
```

Correções testadas: `SPRING_DATASOURCE_HIKARI_MAXIMUM_POOL_SIZE=30` (configuração) e um protótipo que limita `GET /api/vistorias` e `GET /api/vistorias/visitas` a 50 itens (código, só numa cópia; o front ainda precisaria paginar).

Resultados em `carga/resultados/`. Gráficos: `python carga/graficos_carga.py`.
