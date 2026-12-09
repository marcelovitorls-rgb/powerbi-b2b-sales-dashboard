-- Consultas analíticas sobre o modelo estrela (rode sql/modelo_estrela.sql antes).
-- Valores em dólares (US$). O 1º trimestre de 2017 só tem fechamentos de março
-- e fica fora das comparações entre trimestres.

-- Análise 1: Receita, negócios e taxa de conversão por trimestre de fechamento
SELECT c.ano || '-' || c.trimestre             AS trimestre,
       SUM(f.receita)                          AS receita,
       SUM(f.ganha)                            AS negocios_ganhos,
       ROUND(1.0 * SUM(f.ganha) / SUM(f.fechada), 3) AS taxa_conversao
FROM vw_fato_oportunidades f
JOIN vw_dim_calendario c ON c.data = f.data_fechamento
WHERE f.fechada = 1
GROUP BY 1
ORDER BY 1;

-- Análise 2: Variação da receita do 2º para o 4º trimestre, por produto
WITH t AS (
    SELECT f.produto,
           SUM(CASE WHEN c.trimestre = 'T2' THEN f.receita ELSE 0 END) AS receita_t2,
           SUM(CASE WHEN c.trimestre = 'T4' THEN f.receita ELSE 0 END) AS receita_t4,
           SUM(CASE WHEN c.trimestre = 'T2' THEN f.ganha ELSE 0 END)   AS ganhos_t2,
           SUM(CASE WHEN c.trimestre = 'T4' THEN f.ganha ELSE 0 END)   AS ganhos_t4
    FROM vw_fato_oportunidades f
    JOIN vw_dim_calendario c ON c.data = f.data_fechamento
    WHERE f.fechada = 1
    GROUP BY f.produto
)
SELECT *, receita_t4 - receita_t2 AS variacao,
       ROUND(100.0 * (receita_t4 - receita_t2) / SUM(receita_t4 - receita_t2) OVER (), 1) AS pct_da_variacao
FROM t
ORDER BY variacao;

-- Análise 3: Vendedores: receita, conversão, ticket e mix de produtos de alto valor
SELECT f.vendedor, v.gerente, v.regional,
       SUM(f.receita)                                        AS receita,
       ROUND(1.0 * SUM(f.ganha) / SUM(f.fechada), 3)         AS taxa_conversao,
       ROUND(1.0 * SUM(f.receita) / SUM(f.ganha), 0)         AS ticket_medio,
       ROUND(1.0 * SUM(CASE WHEN p.faixa_preco = 'Alto valor' THEN f.ganha ELSE 0 END)
             / SUM(f.ganha), 3)                              AS pct_ganhos_alto_valor
FROM vw_fato_oportunidades f
JOIN vw_dim_vendedor v ON v.vendedor = f.vendedor
JOIN vw_dim_produto  p ON p.produto  = f.produto
WHERE f.fechada = 1
GROUP BY f.vendedor, v.gerente, v.regional
ORDER BY receita DESC;

-- Análise 4: Saúde do pipeline aberto: negócios em negociação além do ciclo histórico
-- O maior ciclo de um negócio ganho na base é usado como limite
WITH limite AS (SELECT MAX(ciclo_dias) AS dias FROM vw_fato_oportunidades WHERE ganha = 1)
SELECT CASE WHEN f.idade_aberta_dias > (SELECT dias FROM limite)
            THEN 'Acima do maior ciclo ganho' ELSE 'Dentro do ciclo' END AS situacao,
       COUNT(*)                                       AS negocios,
       SUM(f.valor_potencial)                         AS valor_tabela,
       SUM(CASE WHEN f.conta = 'Não informada' THEN 1 ELSE 0 END) AS sem_conta
FROM vw_fato_oportunidades f
WHERE f.etapa = 'Negociação'
GROUP BY 1;

-- Análise 5: Concentração da receita no último mês de cada trimestre (T2 a T4)
SELECT c.mes_do_trimestre,
       SUM(f.receita)                                   AS receita,
       ROUND(100.0 * SUM(f.receita) / SUM(SUM(f.receita)) OVER (), 1) AS pct_receita
FROM vw_fato_oportunidades f
JOIN vw_dim_calendario c ON c.data = f.data_fechamento
WHERE f.ganha = 1 AND c.trimestre IN ('T2', 'T3', 'T4')
GROUP BY c.mes_do_trimestre
ORDER BY c.mes_do_trimestre;

-- Análise 6: Ciclo de venda (dias do engajamento ao fechamento), ganhos x perdidos
SELECT etapa, COUNT(*) AS negocios, ROUND(AVG(ciclo_dias), 1) AS ciclo_medio,
       MAX(ciclo_dias) AS ciclo_maximo
FROM vw_fato_oportunidades
WHERE fechada = 1
GROUP BY etapa;
