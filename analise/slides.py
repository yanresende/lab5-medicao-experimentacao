"""Gera docs/APRESENTACAO.pptx (12 slides, roteiro de docs/APRESENTACAO.md).

Uso:
    python analise/slides.py
"""

import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

from graficos import RAIZ, SAIDA as GRAFICOS

TEXTO, TEXTO_2, AZUL = RGBColor(11, 11, 11), RGBColor(82, 81, 78), RGBColor(42, 120, 214)

# (titulo, quem fala, topicos, grafico ou None, frase que precisa ficar)
SLIDES = [
    ("Sentinela: real, em operação e de impacto", "Yan",
     ["Gestão operacional de segurança: ocorrências, fichas, vistorias, rotas",
      "Spring Boot, PostgreSQL 17, React, Railway",
      "77 migrações, a última em 24/11/2026; 22 usuários, 11 ativos em 30 dias",
      "Migrando para multi-tenant: várias empresas no mesmo banco",
      "Dupla: Yan Araújo e Felipe Vieira. Prof. Danilo Maia"], None,
     "O objeto é o software em funcionamento, não o repositório."),
    ("O que a produção mostrou", "Yan",
     ["Coleta única e só de leitura (24 e 25/11)",
      "O planejador estimou 40 linhas onde havia 8.010 (200 vezes)",
      "Usou o índice de tenant e ignorou o índice da V2",
      "65 colunas tenant_id da migração V76 nunca passaram por ANALYZE",
      "Alertas de vistorias: 491 ms e 73% do tempo do banco"], None,
     "Um efeito colateral da migração, que ninguém tinha visto."),
    ("Perguntas e classificação", "Felipe",
     ["P1: a falta de estatística muda o plano e o tempo?",
      "P2: o tempo se mantém de 1 a 50 empresas? Qual índice acompanha?",
      "P3: índice ou reescrita resolvem a consulta de vistorias?",
      "Aplicada, explicativa, quantitativa, experimental, transversal",
      "Experimento em laboratório calibrado por observação de produção",
      "Evidência forte para o mecanismo, limitada para o impacto",
      "ISO/IEC 25010: eficiência de desempenho"], None,
     "GQM: do objetivo às métricas de tempo, erro de estimativa e plano."),
    ("Como medimos", "Yan",
     ["Réplica local: PostgreSQL 17 em Docker, dados sintéticos calibrados",
      "Matriz A: estatística × 5 índices × 1 a 50 empresas × 2 modos de plano",
      "Matriz B: vistorias, de 350 a 40 mil linhas. Matriz C: estatística estendida",
      "Cerca de 70 mil medições, 30 por célula, ordem sorteada",
      "Mann-Whitney, delta de Cliff, Holm, IC 95% por bootstrap",
      "Calibração: plano e erro reproduzidos; tempo de vistorias, não"], None,
     "Nada foi testado em produção. Produção só calibrou."),
    ("P1: a estatística muda o plano e o tempo", "Felipe",
     ["Sem estatística: 0,85 a 2,3 ms", "Com estatística: 0,05 ms", "16 a 37 vezes (1 a 10 empresas)",
      "1 empresa: +0,80 ms, IC 95% [0,76; 0,84]"], "p1_estatistica.png",
     "Grande em proporção, pequeno em milissegundos."),
    ("P2: o que acompanha o crescimento", "Felipe",
     ["Plano genérico anula índices que começam por unidade",
      "Sem índice: +2,3 ms a cada vez que as empresas dobram",
      "Produção: +0,5 ms por dobra",
      "(tenant, data): +0,004 ms por dobra",
      "No plano customizado, vence (tenant, unidade, data)"], "p2_escala.png",
     "O melhor índice depende de como o banco monta o plano."),
    ("Erro de estimativa e estatística estendida", "Yan",
     ["Com ANALYZE, o erro cresce com as empresas (42 vezes com 50)",
      "Empresa e unidade tratadas como independentes",
      "Estendida: erro volta a cerca de 1",
      "50 empresas: de 3,6 para 0,09 ms",
      "Só no plano customizado"], "erro_estimativa.png",
     "Um achado que não estava na proposta."),
    ("P3: consulta de alertas de vistorias", "Yan",
     ["Sem índice: 15 ms (1.000) e 742 ms (8.000)",
      "Índice reduz 55 vezes (mediana)",
      "Reescrita também resolve, sem depender do índice",
      "Os 491 ms de produção não foram reproduzidos"], "p3_vistorias.png",
     "Previne o problema de amanhã, não explica o de hoje."),
    ("P4: e se for para os 26 estados?", "Yan",
     ["Sistema completo rodando local, com carga",
      "2 e 26 estados com 1 ano: aguenta 200 usuários (p95 de 2 a 4 s)",
      "26 estados, 5 anos: 100 usuários = p95 de 31 s e erros",
      "O limite vem do volume acumulado",
      "Máquina local, não é a Railway"], "carga_limite.png",
     "Achamos o ponto em que o sistema para de responder."),
    ("P4: a causa e a correção", "Yan",
     ["Passagens devolvem 84 MB e fazem 717 consultas",
      "Só 10 conexões com o banco",
      "Com as duas correções, 100 usuários: 31 s para 1,9 s",
      "Erros: 38 para 0",
      "200 usuários ainda estoura"], "carga_correcoes.png",
     "Paginar e abrir mais conexões, antes de expandir."),
    ("Impacto e recomendações", "Felipe",
     ["Hoje: imperceptível nas listagens (milissegundos)",
      "2 a 5 empresas: abaixo de 100 ms, mas com plano instável",
      "1. ANALYZE depois de migrações",
      "2. Índice em vistoria_visitas ou reescrita da consulta",
      "3. Índice (tenant_id, data DESC) nas listagens",
      "4. Estatística estendida (tenant_id, unidade_id)",
      "5. Para 26 estados: paginar e ampliar o pool",
      "6. Investigar os 491 ms em produção"], None,
     "O risco está na escala, não no volume de hoje."),
    ("Ameaças, limitações e conclusão", "Felipe",
     ["Dados sintéticos; carga numa máquina só; sem RLS",
      "Tempo do banco não é a latência percebida",
      "Matriz C rodou em outra sessão (5 a 10% mais lenta)",
      "Um sistema, um SGBD, uma foto de produção",
      "Demonstrado: estatística → estimativa → plano → tempo"], None,
     "Mecanismo demonstrado; impacto hoje pequeno."),
]


def texto(slide, x, y, w, h, linhas, tamanho, cor, negrito=False):
    quadro = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h)).text_frame
    quadro.word_wrap = True
    for i, linha in enumerate(linhas):
        p = quadro.paragraphs[0] if i == 0 else quadro.add_paragraph()
        p.text = linha
        p.space_after = Pt(10)
        p.font.size, p.font.color.rgb, p.font.bold = Pt(tamanho), cor, negrito


def main() -> int:
    deck = Presentation()
    deck.slide_width, deck.slide_height = Inches(13.333), Inches(7.5)
    for n, (titulo, quem, topicos, grafico, frase) in enumerate(SLIDES, start=1):
        s = deck.slides.add_slide(deck.slide_layouts[5])
        t = s.shapes.title
        t.left, t.top, t.width, t.height = Inches(0.6), Inches(0.35), Inches(12.1), Inches(0.9)
        t.text = titulo
        t.text_frame.paragraphs[0].font.size = Pt(32)
        t.text_frame.paragraphs[0].font.bold = True
        t.text_frame.paragraphs[0].font.color.rgb = TEXTO
        if grafico:
            texto(s, 0.6, 1.6, 4.0, 4.6, topicos, 18, TEXTO)
            s.shapes.add_picture(str(GRAFICOS / grafico), Inches(4.8), Inches(1.45), width=Inches(8.1))
        else:
            texto(s, 0.6, 1.6, 12.1, 4.6, topicos, 22, TEXTO)
        texto(s, 0.6, 6.35, 11.2, 0.8, [frase], 20, AZUL, True)
        texto(s, 12.1, 6.9, 1.0, 0.4, [f"{n}/{len(SLIDES)}"], 12, TEXTO_2)
        s.notes_slide.notes_text_frame.text = f"Fala: {quem}. {frase}"
    destino = RAIZ / "docs" / "APRESENTACAO.pptx"
    deck.save(destino)
    print(destino)
    return 0


if __name__ == "__main__":
    sys.exit(main())
