-- =========================================================================
-- Modelo estrela do CRM B2B (SQLite, data/processed/crm_b2b.db)
-- Views de consumo para o Power BI (Import ou DirectQuery via ODBC).
-- As tabelas base são criadas por src/etl_pipeline.py.
-- =========================================================================

-- Dimensão calendário: um dia por linha, do primeiro engajamento ao último fechamento
DROP VIEW IF EXISTS vw_dim_calendario;
CREATE VIEW vw_dim_calendario AS
WITH RECURSIVE dias(data) AS (
    SELECT MIN(data_engajamento) FROM fato_oportunidades
    UNION ALL
    SELECT DATE(data, '+1 day') FROM dias
    WHERE data < (SELECT MAX(data_fechamento) FROM fato_oportunidades)
)
SELECT data,
       CAST(STRFTIME('%Y', data) AS INTEGER)                    AS ano,
       CAST(STRFTIME('%m', data) AS INTEGER)                    AS mes,
       STRFTIME('%Y-%m', data)                                  AS ano_mes,
       'T' || ((CAST(STRFTIME('%m', data) AS INTEGER) + 2) / 3) AS trimestre,
       -- 1º, 2º ou 3º mês do trimestre: base da análise de concentração no fim do trimestre
       ((CAST(STRFTIME('%m', data) AS INTEGER) - 1) % 3) + 1   AS mes_do_trimestre
FROM dias;

DROP VIEW IF EXISTS vw_dim_vendedor;
CREATE VIEW vw_dim_vendedor AS
SELECT vendedor, gerente, regional FROM dim_vendedor;

DROP VIEW IF EXISTS vw_dim_produto;
CREATE VIEW vw_dim_produto AS
SELECT produto, serie, preco_tabela, faixa_preco FROM dim_produto;

DROP VIEW IF EXISTS vw_dim_conta;
CREATE VIEW vw_dim_conta AS
SELECT conta, setor, pais_sede, faturamento_anual_musd, funcionarios, controladora FROM dim_conta;

-- Fato: uma linha por oportunidade, em qualquer etapa do funil
DROP VIEW IF EXISTS vw_fato_oportunidades;
CREATE VIEW vw_fato_oportunidades AS
SELECT id_oportunidade, vendedor, produto, conta, etapa,
       data_engajamento, data_fechamento,
       fechada, ganha,
       CASE WHEN ganha = 1 THEN valor_fechado ELSE 0 END AS receita,
       ciclo_dias, idade_aberta_dias, valor_potencial
FROM fato_oportunidades;
