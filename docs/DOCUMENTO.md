# Estatísticas, índices e escala multi-tenant no banco do Sentinela: um experimento em software real

**Disciplina:** Laboratório de Experimentação de Software (Engenharia de Software, PUC Minas)  
**Professor:** Danilo Maia  
**Dupla:** Yan Araújo e Felipe Vieira  
**Entrega:** versão final do Laboratório 05.

---

## Resumo

O Sentinela é um sistema de gestão operacional de segurança em produção, que está migrando de uma empresa por deploy para várias empresas (tenants) no mesmo banco PostgreSQL. Uma coleta única e só de leitura em produção mostrou que as 65 colunas `tenant_id` criadas pela migração V76 **nunca receberam estatística**, e que por isso o planejador errava a estimativa de linhas por 200 vezes e deixava de usar os índices da V2. Reproduzimos o banco numa réplica local com dados sintéticos e medimos, em cerca de 70 mil execuções de consulta (Matrizes A, B e C), o efeito da estatística, de cinco configurações de índices e do número de empresas (1 a 50) no tempo das listagens, além de um estudo de caso da consulta que consome 73% do tempo do banco.

Principais resultados: (1) sem estatística, as listagens seletivas ficam **16 a 37 vezes mais lentas** (de 0,05 ms para até 2,3 ms), mas continuam muito abaixo do limiar de percepção; (2) em plano genérico, só o índice `(tenant_id, data DESC)` com estatística mantém o tempo **estável de 1 a 50 empresas** (o genérico é o que o driver Java passa a usar); (3) mesmo com estatística, o erro de estimativa cresce na proporção do número de empresas, e a **estatística estendida** entre `tenant_id` e `unidade_id` corrige esse erro e devolve o `Index Scan` com 50 empresas (de 3,6 para 0,09 ms), mas só no plano customizado; (4) a consulta de alertas de vistorias **cresce quase ao quadrado** sem índice (742 ms com 8.000 vistorias) e cai 55 vezes com o índice proposto. Nas consultas isoladas, o impacto para o usuário é pequeno hoje.

Por fim, rodamos o sistema completo sob carga na escala de 26 estados (seção 8): com 5 anos de dados, 100 usuários simultâneos levam o p95 a 31 s, e paginação mais um pool maior de conexões o reduzem a 1,9 s.

## 1. Introdução

O enunciado pede um experimento sobre um software real, em operação e de impacto. Escolhemos o nosso próprio sistema porque temos acesso ao banco, ao código e ao histórico de mudanças, e porque o sistema passava, durante o semestre, por uma mudança de arquitetura (multi-tenant) com efeito direto sobre o desempenho do banco.

A pergunta de origem era o efeito dos índices da migração V2. A observação de produção mudou o foco: o problema concreto não era o índice, e sim a falta de estatística na coluna nova. O trabalho mede esse problema, mostra como ele escala com o número de empresas e avalia quais índices acompanham o crescimento.

## 2. O software estudado

| Critério | Evidência |
|---|---|
| Real | Spring Boot 3.3, PostgreSQL 17.11, React 19, PWA e APK Android. Mais de 50 controllers e cerca de 100 entidades. Repositório privado: https://github.com/yanresende/Site-Seguranca (evidência de existência, não objeto de pesquisa). |
| Em operação | 77 migrações aplicadas, a última em 24/11/2026. Deploy contínuo no Railway. |
| Alto impacto | 22 usuários cadastrados, 11 com escrita nos últimos 30 dias, operações registradas em 28 dos últimos 30 dias. Limite inferior: a auditoria registra só escritas. |

O impacto absoluto é pequeno, e o tratamos em duas camadas: hoje (uma empresa) e na escala que o plano do próprio sistema prevê (2 a 5 empresas em 2 anos).

## 3. Caminhos e qualidade avaliada

Combinamos três caminhos do enunciado:

1. **Rodar o software no ambiente do grupo:** réplica do banco (PostgreSQL 17, mesmos índices, mesmas consultas em formato real), variando configuração e carga.
2. **Analisar dados de operação:** `pg_stat_statements`, planos, estatísticas e contagens de produção, numa coleta única e só de leitura (24 e 25/11/2026), usada para motivar e calibrar.
3. **Avaliar a qualidade do produto (ISO/IEC 25010):** eficiência de desempenho, nas subcaracterísticas comportamento no tempo e capacidade.

## 4. Classificação da pesquisa (revisada com os resultados)

| Categoria | Classificação | O que mudou desde a proposta |
|---|---|---|
| Natureza | Aplicada | Confirmada. Os resultados viraram recomendações de operação para o próprio sistema (seção 11). |
| Objetivos | Explicativa, com componente descritiva | Confirmada e reforçada. Os dados explicam o mecanismo (estatística → estimativa → plano → tempo), e o plano escolhido foi registrado em cada medição. |
| Abordagem | Quantitativa | Confirmada. Uma parte qualitativa pequena apareceu: a leitura dos planos para explicar anomalias (o `Nested Loop` da reescrita). |
| Procedimentos | Experimento controlado em laboratório, calibrado por observação única de produção | Ajustada. A calibração reproduziu o plano e o erro de estimativa, mas **não** o tempo da consulta de vistorias. A parte observacional serve de motivação e calibração parcial, não de estudo de caso completo. |
| Tempo | Transversal | Confirmada. Uma foto de produção e um recorte de experimento. |
| Controle | Experimental | Confirmada. Fatores manipulados, ordem sorteada, mesmos dados em todas as condições de cada execução. |
| Nível de evidência | Forte para o efeito técnico na réplica; limitado para o impacto em produção | Ajustada para baixo na P3: como o tempo de produção não foi reproduzido, os resultados de vistorias valem para o efeito de volume, índice e reescrita, não para explicar os 491 ms de produção. |

## 5. GQM e hipóteses

**Objetivo:** analisar o efeito da ausência de estatística em `tenant_id` e da configuração de índices, com o propósito de avaliar seu impacto, quanto ao tempo de execução das listagens e da consulta de alertas, do ponto de vista dos usuários e mantenedores do Sentinela, no contexto de um banco multi-tenant que passa de 1 para até 50 empresas.

| Pergunta | Métricas |
|---|---|
| P1: o plano e o tempo mudam com a estatística? | M1 tempo de execução (ms); M2 erro de estimativa (reais ÷ estimadas); M3 tipo do nó principal |
| P2: o tempo se mantém com mais empresas? | M1 por número de empresas; M4 razão entre N empresas e 1 empresa |
| P3: índice, reescrita ou os dois reduzem a consulta de vistorias? | M1, M2 e M3 na consulta original e na reescrita, sem e com índice |
| Calibração: a réplica reproduz a produção? | M5 tempo de produção contra M1 da réplica no volume real |

Hipóteses e resultado (α = 0,05, Mann-Whitney com correção de Holm; detalhes na seção 7):

| Hipótese | Resultado |
|---|---|
| H1 (P1): sem estatística, o erro de estimativa é grande, o plano usa o índice de tenant e o tempo é maior | **Sustentada** nas listagens seletivas. 34 de 150 comparações significativas, todas no sentido previsto. |
| H1 (P2): o tempo cresce com as empresas em `producao` sem estatística, e fica estável com `tenant_id` na frente e estatística | **Sustentada em parte.** Em plano genérico, só `(tenant_id, data)` ficou estável. Em plano customizado, na listagem por unidade, só `(tenant_id, unidade_id, data)` ficou. |
| H1 (P3): o índice reduz o tempo da consulta de vistorias, e a razão cresce com o volume | **Sustentada.** 24 de 24 comparações significativas, razão mediana de 55 vezes. |
| H1 (P3b): a reescrita sem índice é pelo menos tão rápida quanto a original com índice | **Não sustentada** até 8.000 vistorias; só com 5 empresas a reescrita foi mais rápida. |

## 6. Método

### 6.1 Ambiente e dados

- PostgreSQL 17.11 em Docker, `shared_buffers` 256 MB, `work_mem` 4 MB, mesma configuração em todas as execuções.
- Dados **sintéticos** (nenhum dado real sai de produção), gerados com semente 42 e calibrados por contagens agregadas de produção: 8.000 linhas por empresa por tabela, 25% das fichas sem foto, coluna larga fora da linha (TOAST) para reproduzir o tamanho físico de `fichas` (320 páginas de heap contra 330 em produção).
- Consultas no formato real visto em `pg_stat_statements`, preparadas (`PREPARE`/`EXECUTE`), todas com `tenant_id = $1` e o padrão `($2 IS NULL OR unidade_id = $3)`.
- Medição: `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`, que dá o tempo de execução, as linhas estimadas e reais e o plano de cada medição.

### 6.2 Matrizes

| Matriz | Pergunta | Fatores | Execuções |
|---|---|---|---|
| A | P1 e P2 | estatística (`ausente`, `atualizada`) × índices (`sem_indice`, `v2`, `producao`, `tenant_unidade_data`, `tenant_data`) × empresas (1, 2, 5, 10, 50) × modo de plano (`custom`, `generic`) × 3 consultas × 4 variantes | 10 |
| B | P3 | índice (`sem_indice`, `com_indice`) × consulta (original, reescrita) × tamanho (350, 1.000, 8.000 e 8.000 × 5) × modo de plano × 3 variantes | 4 |
| C | Sprint 3 | Matriz A com estatística `estendida` (`CREATE STATISTICS (dependencies) ON tenant_id, unidade_id`) | 5 |

Em todas: 30 medições por célula depois de 5 de aquecimento descartadas, ordem das condições e dos modos sorteada, `ANALYZE` a cada troca de condição. O estado `ausente` apaga as estatísticas de `tenant_id` depois do `ANALYZE` e desliga o autovacuum, reproduzindo a produção. A equivalência da consulta reescrita foi conferida antes de cada execução da Matriz B. Cada CSV passou pelo validador (desenho balanceado, sem duplicatas, sem vazios).

### 6.3 Análise

Mann-Whitney U (as condições comparadas vêm de execuções diferentes, então as amostras são independentes), delta de Cliff como tamanho de efeito, Hodges-Lehmann como diferença típica em ms, correção de Holm dentro de cada pergunta, Spearman para a relação com o número de empresas. Shapiro-Wilk para checar a normalidade, regressão linear do tempo sobre log2 do número de empresas e intervalo de confiança de 95% da diferença das medianas por bootstrap. Mediana e p95 em vez de média, para não deixar a cauda longa dos tempos decidir o resultado (Goodhart).

## 7. Resultados

### 7.1 Calibração

| Observação | Produção | Réplica | Reproduziu? |
|---|---|---|---|
| Plano da listagem de fichas sem estatística | Bitmap no índice de tenant | O mesmo | Sim |
| Erro de estimativa sem estatística | 200 vezes | 200 vezes | Sim |
| Consulta de vistorias com 351 vistorias | 491,5 ms | 2,7 ms | **Não** |

**Normalidade.** Shapiro-Wilk rejeitou a normalidade (p < 0,05) em 74,6% das 2.346 células, com assimetria mediana de 1,48 (cauda longa à direita). Isso confirma a escolha de testes não paramétricos.

### 7.2 P1: falta de estatística

![P1](../analise/graficos/p1_estatistica.png)

Com estatística, o planejador usa `Index Scan` no índice da V2 e lê só a página pedida (0,05 ms). Sem ela, estima `tenant_id = 1` em 0,5% da tabela, escolhe o índice de tenant, lê todas as linhas da empresa e ordena (0,85 a 2,34 ms de 1 a 10 empresas). A diferença é de 16 a 37 vezes em proporção e menor que 2,5 ms em tempo absoluto. Com 50 empresas os dois estados empatam, pelo motivo da seção 7.4.

![Distribuição P1](../analise/graficos/boxplot_p1.png)

Diferença das medianas (sem menos com estatística), com IC de 95% por bootstrap (2.000 reamostras):

| Empresas | Diferença | IC 95% |
|---|---|---|
| 1 | 0,80 ms | 0,76 a 0,84 |
| 2 | 1,10 ms | 1,08 a 1,12 |
| 5 | 1,53 ms | 1,50 a 1,56 |
| 10 | 2,27 ms | 2,19 a 2,33 |
| 50 | 0,11 ms | -0,01 a 0,26 (inclui zero) |

### 7.3 P2: escala com o número de empresas

![P2](../analise/graficos/p2_escala.png)

Com o plano genérico (o que o driver JDBC passa a usar depois de 5 execuções), o padrão `($2 IS NULL OR unidade_id = $3)` impede o uso de qualquer índice que comece por `unidade_id`. A configuração de produção e a candidata `(tenant_id, unidade_id, data)` crescem de 0,8 para 3,7 ms; sem índice, chega a 14 ms. **Só `(tenant_id, data DESC)` fica estável (0,06 a 0,09 ms)**, porque serve à consulta com ou sem o filtro de unidade. Sem estatística, ela também perde a vantagem.

Em plano customizado o resultado da listagem por unidade se inverte: com 50 empresas, `(tenant_id, unidade_id, data)` fica em 0,07 ms e `(tenant_id, data)` sobe para 3,9 ms. Com a estatística estendida (seção 7.4), `(tenant_id, data)` volta a 0,10 ms.

Regressão do tempo sobre log2 do número de empresas (listagem da unidade 1, primeira página, plano genérico, estatística atualizada). A inclinação é o acréscimo em ms a cada vez que o número de empresas dobra:

| Configuração | ms por dobra | IC 95% | R² |
|---|---|---|---|
| Sem índice | 2,27 | 2,11 a 2,42 | 0,85 |
| Só V2 | 2,27 | 2,12 a 2,43 | 0,85 |
| `(tenant_id, unidade_id, data)` | 0,56 | 0,53 a 0,58 | 0,94 |
| Produção | 0,51 | 0,49 a 0,53 | 0,95 |
| `(tenant_id, data)` | 0,004 | 0,002 a 0,006 | 0,09 |

A inclinação de `(tenant_id, data)` difere de zero estatisticamente, mas é desprezível na prática. Onde o plano muda de repente (como produção no plano customizado com 50 empresas), a reta ajusta mal (R² de 0,66) e deve ser lida junto do gráfico.

### 7.4 Erro de estimativa e estatística estendida

![Erro de estimativa](../analise/graficos/erro_estimativa.png)

Mesmo com estatística atualizada, o erro de estimativa cresce na proporção do número de empresas (1, 2, 5, 10 e 42 vezes). O planejador trata `tenant_id` e `unidade_id` como independentes e multiplica as duas seletividades, mas no Sentinela cada unidade pertence a uma única empresa. Com 50 empresas o erro leva o planejador a abandonar o `Index Scan` mesmo com estatística (3,6 ms).

**Matriz C (estatística estendida).** Repetimos a Matriz A com `CREATE STATISTICS (dependencies) ON tenant_id, unidade_id` nas três tabelas. Com ela, o planejador sabe que a unidade determina a empresa:

| Empresas | Erro com estatística comum | Erro com estatística estendida |
|---|---|---|
| 1 | 1,0 | 1,0 |
| 5 | 5,0 | 1,0 |
| 10 | 10,1 | 1,0 |
| 50 | 41,6 | 0,85 |

(Linhas reais ÷ estimadas, listagem de ocorrências da unidade 1, sem índice, plano customizado.)

O efeito no tempo aparece onde o erro mudava o plano: com 50 empresas, plano customizado, a listagem da unidade 1 caiu de **3,62 para 0,09 ms** na configuração de produção (42 vezes) e de 3,92 para 0,10 ms em `(tenant_id, data)`. Foram as maiores diferenças da Matriz C, todas significativas depois de Holm.

Duas ressalvas:

- **No plano genérico a estatística estendida não muda nada.** Sem o valor do parâmetro de unidade, o planejador não tem como aplicar a dependência, e as estimativas ficaram idênticas às da estatística comum. Como o driver Java passa ao plano genérico depois de 5 execuções, o ganho real depende de o PostgreSQL manter o plano customizado (o que ele faz quando o genérico parece mais caro).
- **Efeito de sessão.** A Matriz C rodou dias depois da Matriz A, com o Docker reiniciado. Nas células em que o plano não mudou, a Matriz C ficou de 5% a 10% mais lenta (razão mediana de 0,92 entre as duas). Por isso 299 das 750 comparações deram "estendida mais lenta" com efeito pequeno: é a diferença entre sessões, não da estatística. Só as diferenças que vêm com mudança de plano (M3) e de estimativa (M2) são atribuídas à estatística estendida.

### 7.5 P3: consulta de alertas de vistorias

![P3](../analise/graficos/p3_vistorias.png)

| Banco | Original sem índice | Original com índice | Reescrita sem índice | Reescrita com índice |
|---|---|---|---|---|
| 350 vistorias | 2,72 ms | 0,25 ms | 1,92 ms | 1,92 ms |
| 1.000 | 15,24 ms | 0,46 ms | 13,34 ms | 13,36 ms |
| 8.000 | 741,61 ms | 2,34 ms | 4,74 ms | 3,55 ms |
| 8.000 × 5 empresas | 1.176,68 ms | 11,79 ms | 7,29 ms | 7,30 ms |

Sem índice, de 1.000 para 8.000 vistorias (8 vezes mais linhas) a consulta ficou 49 vezes mais lenta. O índice `(tenant_id, vistoria_id, data_visita)` resolve (55 vezes, mediana). A reescrita também resolve e não depende do índice, mas nos volumes pequenos o planejador escolheu `Nested Loop` por estimar 1 linha onde havia 38 a 108, o mesmo efeito da falta de estatística da P1.

![Distribuição P3](../analise/graficos/boxplot_p3.png)

O índice poupa, na unidade 1, 2,4 ms com 350 vistorias (IC 95%: 2,1 a 2,7), 14,8 ms com 1.000 (14,5 a 14,9), 739 ms com 8.000 (736 a 742) e 1.165 ms com 8.000 × 5 empresas (1.160 a 1.169).

## 8. P4: o sistema completo sob carga, na escala de 26 estados

**Pergunta:** com o Sentinela inteiro rodando, quantos usuários simultâneos ele aguenta quando for aplicado nos 26 estados, o que estoura primeiro e quanto as correções devolvem? Esta parte é **exploratória**: foi acrescentada depois das P1 a P3, sem hipótese registrada antes.

### 8.1 Método

- Backend real (Spring Boot) com as migrações reais até a V105 e PostgreSQL 17 em Docker, numa máquina de 16 núcleos e 16 GB. Dados fictícios a partir do seed do projeto.
- Cenários: uma empresa com uma unidade por estado. Volume por estado de cerca de metade do de produção (4.000 fichas, 500 ocorrências, 175 vistorias). `5 anos` multiplica o volume por 5 (520 mil fichas, banco de 347 MB). São **premissas**, não previsão.
- Usuários simultâneos com perfil global, cada um abrindo uma tela a cada 5 s em média (alertas, painel, fichas, ocorrências e vistorias), por 30 a 45 s por nível.
- Métricas: p95 do tempo de resposta, requisições por segundo, erros e tamanho da resposta.

### 8.2 O limite

![Limite](../analise/graficos/carga_limite.png)

| Cenário | p95 com 100 usuários | p95 com 200 usuários | Erros |
|---|---|---|---|
| 2 estados, 1 ano | 0,9 s | 2,3 s | 0 |
| 26 estados, 1 ano | 1,0 s | 3,7 s | 0 |
| 26 estados, 5 anos | 31 s | 42 s | 38 e 108 |

O sistema não quebra pelo número de estados em si, e sim pelo **volume acumulado**: com 5 anos de dados, entre 50 e 100 usuários ele deixa de responder.

### 8.3 O que estoura

| Resposta | 2 estados | 26 estados, 1 ano | 26 estados, 5 anos |
|---|---|---|---|
| Passagens (`/api/vistorias/visitas`) | 1,3 MB | 16,8 MB | 84 MB, 1,6 s |
| Lista de sites (`/api/vistorias`) | 0,6 MB | 7,7 MB | 39 MB, 0,5 s |

(Tamanho sem compressão.) Os logs do próprio sistema mostram as duas causas:

1. **Listagens sem paginação**, e a de passagens dispara **717 consultas** numa chamada (N+1).
2. **Pool de 10 conexões** (padrão): até 91 requisições esperando e `Connection is not available` após 30 s.

### 8.4 Efeito das correções (26 estados, 5 anos)

![Correções](../analise/graficos/carga_correcoes.png)

| Configuração, 100 usuários | p95 | req/s | Erros |
|---|---|---|---|
| Atual | 31,1 s | 6,1 | 38 |
| Pool de 30 conexões | 18,0 s | 6,9 | 0 |
| Paginação de 50 itens | 3,3 s | 15,8 | 0 |
| Paginação e pool de 30 | **1,9 s** | **16,8** | **0** |

Com a paginação, a resposta de passagens cai de 84 MB para 0,1 MB. **Com 200 usuários o sistema ainda estoura** mesmo com as duas correções (54 erros). Os candidatos a próximo gargalo são a listagem de fichas (0,8 s), a lista de sites sem paginação (7,7 MB) e o cálculo dos alertas sem cache (1,8 a 2,9 s), ainda não testados.

### 8.5 Ressalvas

- Gerador de carga, aplicação e banco na mesma máquina: os números **não são os da Railway**. O que se transfere é a causa e a ordem do efeito.
- Uma execução por nível (a configuração atual foi rodada duas vezes: p95 de 34 e 31 s com 100 usuários).
- A paginação é um protótipo: o front hoje espera a lista inteira e precisaria ser adaptado.
- Instalação em banco vazio **falha na migração V97**; o laboratório precisou de ajuste manual. Corrigir antes de instalar um ambiente novo.

## 9. Ameaças à validade

| Tipo | Ameaça | Como foi tratada | O que sobra |
|---|---|---|---|
| Conclusão | Diferenças de frações de ms; muitas comparações | 30 repetições, teste não paramétrico, Holm, delta de Cliff e razão das medianas | Holm sobre 150 comparações é conservador: relatamos o tamanho do efeito junto do p-valor |
| Interna | Cache, ordem, autovacuum | Aquecimento descartado, ordem sorteada, autovacuum desligado no estado `ausente`, plano registrado em cada medição | Baixa: o plano em `ausente` coincidiu com o de produção |
| Construto | `EXPLAIN ANALYZE` não é a latência percebida (McNamara); dados sintéticos; vistorias não reproduzida | Calibração com produção; comparação por plano e razão, não por tempo absoluto | A P3 não explica os 491 ms de produção |
| Construto | Uma consulta por vez, sem concorrência; sem RLS (Fase 3) | Declarado | Custos de contenção e de RLS ficam de fora |
| Externa | Um sistema, um SGBD, empresas sintéticas iguais | A dependência perfeita entre empresa e unidade é do modelo do Sentinela, não do gerador | Tempos absolutos não se generalizam; a direção dos efeitos sim |

## 10. Impacto

### 10.1 Hoje (1 empresa, até 8 mil linhas)

- **Listagens:** a falta de estatística custa de 0,8 a 1 ms por listagem na réplica. Em produção o mesmo plano levou 7 ms contra 3,9 ms antes da Fase 2, num servidor que roda cerca de 7 vezes mais devagar que a réplica no mesmo plano. Os índices da V2 tinham 3.740 e 1.587 varreduras acumuladas na coleta. Mesmo supondo que todas fossem do plano ruim, o custo total é de alguns segundos de banco, **imperceptível para o usuário**.
- **Consulta de vistorias:** 426 chamadas a 491,5 ms somam cerca de 209 s de banco no mesmo período, 73% do tempo total. Esse é o maior custo atual, mas a réplica mostrou que, com 351 vistorias, **a falta de índice não explica** esse tempo. A causa fica em aberto.

### 10.2 Na escala prevista (2 a 5 empresas)

- **Listagens:** sem `ANALYZE`, o tempo sobe de 0,05 para 1,2 a 1,6 ms na réplica. Continua abaixo do limiar de 100 ms usado como referência (SLI: tempo por listagem). O impacto é de **robustez**: o plano muda de forma brusca conforme a estatística e o modo de plano, e com 50 empresas cai para 3 a 4 ms mesmo com estatística.
- **Consulta de vistorias:** é a que pode virar problema perceptível. O crescimento quase quadrático leva a 742 ms com 8.000 vistorias numa empresa e a 1,2 s com 5 empresas, na réplica. Com o índice ou a reescrita, fica abaixo de 12 ms em todos os volumes.

## 11. Recomendações para o Sentinela

Ordenadas pelo custo e pelo efeito medido:

1. **Rodar `ANALYZE` depois de migrações que adicionam colunas filtradas pelo Hibernate**, e antes de cada empresa nova entrar. Custo quase nulo, corrige a P1 inteira.
2. **Criar o índice `(tenant_id, vistoria_id, data_visita)` em `vistoria_visitas`**, ou adotar a reescrita da consulta de alertas (resultado equivalente conferido). Previne o crescimento quadrático.
3. **Avaliar `(tenant_id, data DESC)` nas listagens principais.** Em plano genérico, foi a única configuração estável de 1 a 50 empresas. Em plano customizado, na listagem por unidade, precisa da estatística estendida (item 4) para continuar estável com 50 empresas.
4. **Criar a estatística estendida `(dependencies)` em `tenant_id` e `unidade_id`** quando o sistema passar de algumas empresas. Custo baixo (um objeto de estatística por tabela) e corrige o erro de estimativa que cresce com as empresas, mas só ajuda no plano customizado; não substitui o índice `(tenant_id, data DESC)`.
5. **Investigar os 491 ms da consulta de vistorias em produção** com `EXPLAIN (ANALYZE, BUFFERS)` no próprio servidor, já que a réplica descartou a falta de índice como causa no volume atual.

Para a expansão aos 26 estados (P4):

6. **Paginar as listagens de vistorias e passagens** e eliminar o N+1. É o maior ganho medido.
7. **Aumentar o pool de conexões**, respeitando o limite de conexões do PostgreSQL contratado.
8. **Corrigir a instalação em banco vazio** (migração V97) e repetir o teste de carga num ambiente igual ao de produção.

Nenhuma dessas mudanças foi aplicada em produção por este trabalho.

## 12. Conclusões

1. A falta de estatística em `tenant_id`, efeito colateral de uma migração, muda o plano das listagens e as deixa de 16 a 37 vezes mais lentas. O custo absoluto é pequeno hoje, mas o mecanismo é o mesmo que a produção mostrou.
2. Com plano genérico, o padrão `($1 IS NULL OR unidade_id = $2)` anula os índices que começam por unidade. Para um sistema multi-tenant, o índice que acompanha o crescimento é o que começa por `tenant_id` e serve à ordenação.
3. A estatística padrão do PostgreSQL não sabe que cada unidade pertence a uma empresa, e o erro de estimativa cresce com o número de empresas. A estatística estendida corrige o erro e o plano com 50 empresas, mas só no plano customizado.
4. A consulta de alertas de vistorias é o maior risco de desempenho do sistema: cresce quase ao quadrado sem índice, e tanto o índice quanto a reescrita resolvem.
5. A réplica reproduziu os planos de produção, mas não o tempo da consulta de vistorias. Por isso as conclusões sobre produção são sobre o mecanismo e a direção dos efeitos, não sobre os milissegundos.

6. Na escala de 26 estados com 5 anos de dados, o sistema atual não sustenta 100 usuários simultâneos. Os logs e o antes e depois apontam listagens sem paginação e poucas conexões como causas principais.

## 13. Limitações

- Dados sintéticos com distribuições assumidas em `vistorias` (status, visitas por vistoria).
- As P1 a P3 não têm concorrência nem Row-Level Security. A P4 tem concorrência e as migrações atuais, mas em uma máquina só e com dados fictícios; o isolamento por RLS não valeu, porque a aplicação conectou como dono do banco.
- Empresas sintéticas do mesmo tamanho; empresas reais terão tamanhos diferentes.
- O tempo do banco não é a latência percebida: rede, aplicação e front-end ficam de fora.
- Uma única foto de produção, de uma empresa e poucos usuários.

## 14. Reprodutibilidade, ética e divisão do trabalho

- Tudo roda com `scripts/rodar_matrizes.py`, `analise/analisar.py`, `analise/graficos.py`, `analise/complementar.py` e `analise/dashboard.py` e, na P4, `carga/` (ver README). CSV e metadados de cada execução estão versionados em `dados/`.
- Nenhum dado real saiu de produção; a produção foi consultada uma vez, só para leitura; nenhum teste de carga nem usuário sintético em produção.
- Yan Araújo: instrumentação, operação, validação e calibração. Felipe Vieira: planejamento, método, análise, impacto, documento e apresentação. Os dois revisaram a parte do outro.
