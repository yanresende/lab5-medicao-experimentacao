# Roteiro da apresentação com o dashboard (10 minutos)

Abrir `docs/apresentacao.html` no navegador, apertar F11 (tela cheia) e avançar com as setas. Os dois precisam saber explicar todas as telas. A divisão abaixo é uma sugestão.

**Ideia em uma frase:** pegamos um sistema real em produção, que vai crescer para 26 estados, e medimos onde ele vai doer, por quê e o que corrige.

## 1. Ideia (0:45, Yan)
"O Sentinela é um sistema de gestão de segurança que nós mantemos e que é usado quase todo dia. Ele vai passar de 2 para 26 estados. A pergunta é: ele aguenta? Quebramos isso em quatro perguntas."

## 2. Produção (1:00, Yan)
"Antes de testar, olhamos a produção uma única vez, só leitura. O banco achava que havia 40 linhas onde havia 8.010. A causa: uma migração criou a coluna da empresa e ninguém calculou as estatísticas dela. E uma consulta de vistorias consome 73% do tempo do banco."
Se perguntarem o que é estatística: é o resumo que o banco usa para escolher o caminho da consulta.

## 3. Método (0:50, Felipe)
"Nada foi testado em produção. Copiamos a estrutura para o nosso ambiente, com dados fictícios. Primeiro o banco isolado, depois o sistema inteiro sob carga, e por fim corrigimos e medimos de novo."
Citar a classificação e que a P4 é exploratória.

## 4. P1, estatística (1:10, Felipe)
- Boxplot: cada caixa é a distribuição de 30 medições; sem estatística (laranja) fica uma ordem de grandeza acima.
- Blocos: sem estatística o banco lê muito mais memória para devolver o mesmo.
- Mapa de calor: **o efeito não é geral**. Só a listagem seletiva sofre (16 a 37 vezes, de 1 a 10 empresas). Nas fichas, quase nada.
"Grande em proporção, pequeno em milissegundos."

## 5. P2, escala (0:50, Felipe)
"A pergunta é: a listagem continua rápida quando entram mais empresas? 'Índices de hoje' é o que o sistema tem agora, recriado no nosso ambiente. No plano genérico, só (empresa, data) fica estável. No customizado, quem fica estável é (empresa, unidade, data). O melhor índice depende do plano. Com a estatística estendida, (empresa, data) fica rápido nos dois."
Se perguntarem a diferença: genérico é um plano reaproveitado; customizado é montado a cada execução. Não testamos os dois índices juntos.

## 6. Estimativa (0:45, Yan)
"Mesmo com estatística, o banco erra mais a cada empresa, porque não sabe que cada unidade pertence a uma só. A estatística estendida corrige, mas só no plano customizado."

## 7. P3, vistorias (0:50, Yan)
"Sem índice, 8 vezes mais dados deram quase 50 vezes mais tempo. Índice ou reescrita resolvem. E uma honestidade: os 491 ms da produção nós não reproduzimos."

## 8. P4, estresse (1:20, Yan)
- p95: 95% das respostas foram mais rápidas que esse valor.
- Com 1 ano de dados, 2 ou 26 estados aguentam. Com 5 anos, quebra entre 50 e 100 usuários.
- Respostas por segundo **caem** quando chegam mais usuários: é o colapso.
- Mediana contra p95: a média esconde quem está esperando.

## 9. A causa (0:50, Felipe)
"Duas telas trazem a tabela inteira. Passagens chega a 84 MB e 717 consultas, e o sistema só tem 10 conexões com o banco. Onde existe limite de itens, o tamanho não cresce."

## 10. Antes e depois (0:50, Felipe)
"Com 100 usuários, de 31 segundos para 1,9. Mais conexões tiram os erros, a paginação tira a lentidão. Com 200 ainda falha, e dizemos isso."

## 11. Conclusões (0:50, os dois)
"O que mais aprendemos: o gargalo do sistema inteiro não era o que o estudo do banco indicava. Medir de ponta a ponta mudou a prioridade."

## Perguntas prováveis
- **Os tempos valem para a produção?** Não. É outra máquina. Valem a causa e a ordem do efeito.
- **De onde vem "26 estados, 5 anos"?** São cenários nossos: cerca de metade do volume atual por estado, vezes 5.
- **A P4 rodou quantas vezes?** Uma por nível; o cenário atual, duas (34 e 31 s com 100 usuários).
- **Por que Mann-Whitney?** Amostras independentes e tempos que não seguem distribuição normal.
- **A paginação já está no sistema?** Não, é um protótipo; a tela precisaria ser adaptada.
- **Por que não testaram em produção?** Dados sensíveis e usuários reais.
- **Efeito de sessão na estatística estendida?** A Matriz C rodou outro dia; só atribuímos a ela o que veio com mudança de plano.
