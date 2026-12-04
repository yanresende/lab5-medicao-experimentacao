# Roteiro da apresentação (10 minutos)

Rascunho da Lab05S03. Cada slide tem o tempo, quem fala, o que mostrar e a frase que precisa ficar. Os dois devem saber explicar qualquer slide, porque o professor pode perguntar a qualquer um.

| # | Tempo | Quem | Slide |
|---|---|---|---|
| 1 | 0:40 | Yan | O Sentinela e por que ele é real, em operação e de impacto |
| 2 | 1:00 | Yan | O que a produção mostrou |
| 3 | 1:00 | Felipe | Perguntas, GQM e as 7 categorias |
| 4 | 1:20 | Yan | Como medimos: réplica, matrizes, calibração |
| 5 | 1:10 | Felipe | P1: estatística |
| 6 | 1:10 | Felipe | P2: escala com o número de empresas |
| 7 | 1:00 | Yan | Erro de estimativa e estatística estendida |
| 8 | 1:00 | Yan | P3: consulta de alertas de vistorias |
| 9 | 1:00 | Felipe | Impacto e recomendações |
| 10 | 0:40 | Felipe | Ameaças, limitações e conclusão |

## 1. O Sentinela

- Sistema de gestão operacional de segurança: ocorrências, fichas, vistorias, rotas. Spring Boot, PostgreSQL 17, React, Railway.
- Real e em operação: 77 migrações, a última em 24/11/2026; 22 usuários, 11 ativos em 30 dias.
- Está migrando para multi-tenant: várias empresas no mesmo banco.
- **Frase:** "O objeto é o software em funcionamento, o banco dele, e não o repositório."

## 2. O que a produção mostrou

- Coleta única e só de leitura, 24 e 25/11.
- Plano da listagem de fichas: estimou 40 linhas onde havia 8.010 (200 vezes), usou o índice de tenant e ignorou o da V2.
- Causa: as 65 colunas `tenant_id` da migração V76 nunca passaram por `ANALYZE`.
- A consulta de alertas de vistorias leva 491 ms e consome 73% do tempo do banco.
- **Frase:** "Um efeito colateral da migração, que ninguém tinha visto."

## 3. Perguntas e classificação

- P1: a falta de estatística muda o plano e o tempo?
- P2: o tempo de uma empresa se mantém com 1, 2, 5, 10 e 50 empresas? Qual índice acompanha?
- P3: índice ou reescrita resolvem a consulta de vistorias?
- Pesquisa aplicada, explicativa, quantitativa, experimento controlado em laboratório calibrado por observação de produção, transversal. Evidência forte para o mecanismo, limitada para o impacto em produção.
- Qualidade avaliada: eficiência de desempenho (ISO/IEC 25010).

## 4. Como medimos

- Réplica local do banco: PostgreSQL 17 em Docker, dados sintéticos calibrados por contagens de produção, consultas no formato real.
- Matriz A: estatística × 5 configurações de índice × 1 a 50 empresas × plano customizado e genérico. Matriz B: vistorias, 350 a 40 mil linhas. Matriz C: estatística estendida.
- Cerca de 70 mil medições, 30 por célula, ordem sorteada, `EXPLAIN ANALYZE` com o plano de cada medição.
- Calibração: o plano e o erro de 200 vezes foram reproduzidos; o tempo de vistorias, não.
- **Frase:** "Nada foi testado em produção. Produção só calibrou."

## 5. P1: estatística

- Gráfico: `analise/graficos/p1_estatistica.png`.
- Sem estatística: 0,85 a 2,3 ms. Com estatística: 0,05 ms. De 16 a 37 vezes.
- Mann-Whitney com Holm: todas as diferenças significativas no mesmo sentido.
- **Frase:** "Grande em proporção, pequeno em milissegundos."

## 6. P2: escala

- Gráfico: `analise/graficos/p2_escala.png`.
- Com o plano genérico do driver Java, o padrão `($1 IS NULL OR unidade_id = $2)` anula os índices que começam por unidade.
- No plano genérico, só `(tenant_id, data DESC)` fica estável de 1 a 50 empresas: 0,06 a 0,09 ms.
- No customizado, por unidade, quem fica estável é `(tenant_id, unidade_id, data)`; a estendida recupera `(tenant_id, data)`.
- **Frase:** "O melhor índice depende de como o banco monta o plano."

## 7. Erro de estimativa e estatística estendida

- Gráfico: `analise/graficos/erro_estimativa.png`.
- Mesmo com estatística, o erro cresce com o número de empresas (41 vezes com 50): o planejador acha que empresa e unidade são independentes.
- Estatística estendida `(dependencies)`: erro volta a 1 e a listagem cai de 3,6 para 0,09 ms com 50 empresas, mas só no plano customizado.
- **Frase:** "Achado que não estava na proposta."

## 8. P3: vistorias

- Gráfico: `analise/graficos/p3_vistorias.png`.
- Sem índice cresce quase ao quadrado: 15 ms com 1.000 vistorias, 742 ms com 8.000, 1,2 s com 5 empresas.
- O índice reduz 55 vezes; a reescrita também resolve e não depende do índice.
- Mas a réplica não reproduziu os 491 ms de produção com 351 vistorias: a causa lá é outra.
- **Frase:** "Previne o problema de amanhã, não explica o de hoje."

## 9. Impacto e recomendações

- Hoje: imperceptível nas listagens (milissegundos). O custo real hoje é a consulta de vistorias, por causa ainda desconhecida.
- Com 2 a 5 empresas: listagens continuam abaixo de 100 ms, mas o plano fica instável; vistorias pode passar de 1 s.
- Recomendações: `ANALYZE` após migrações; índice em `vistoria_visitas` ou reescrita; `(tenant_id, data DESC)`; estatística estendida; investigar os 491 ms em produção.

## 10. Ameaças e conclusão

- Dados sintéticos, sem concorrência, sem RLS, tempo do banco não é latência percebida, efeito de sessão na Matriz C.
- Conclusão: o mecanismo (estatística → estimativa → plano → tempo) foi demonstrado e reproduz o de produção. O impacto hoje é pequeno; o risco está na escala.

## Slides novos (P4), entre o 8 e o 9

São 12 slides agora: gastem cerca de 50 s em cada, e encurtem os slides 1 a 4.

- **26 estados (Yan):** sistema completo sob carga; com 5 anos de dados, 100 usuários levam o p95 a 31 s.
- **Causa e correção (Yan):** 84 MB por resposta, 717 consultas e 10 conexões; com paginação e pool de 30, 1,9 s e zero erros.

## Perguntas prováveis do professor

- **Por que Mann-Whitney e não Wilcoxon pareado?** As condições comparadas vêm de execuções diferentes, então as amostras são independentes.
- **Por que não testar em produção?** Ética e risco: o sistema guarda dados pessoais e de segurança, e a carga atrapalharia usuários reais.
- **Os 7 vs 1 ms entre produção e réplica?** Hardware compartilhado do Railway. Por isso comparamos planos e razões, não milissegundos.
- **Por que o erro com 50 empresas é cerca de 41 e não exatamente 50?** O `ANALYZE` estima as frequências por amostra (30 mil linhas de 400 mil), então o valor é aproximado. O que importa é a ordem de grandeza: o erro acompanha o número de empresas.
- **O que é efeito de sessão?** A Matriz C rodou em outro dia; sem mudança de plano, ficou 5% a 10% mais lenta. Só atribuímos à estatística estendida as diferenças acompanhadas de mudança de plano.
