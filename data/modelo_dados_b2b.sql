-- =========================================================================
-- PROJETO: B2B Sales Executive Dashboard (Power BI)
-- OBJETIVO: Construir as VIEWS no Banco de Dados para alimentar o modelo Star Schema
-- no Power BI via DirectQuery ou Import Mode. Isso reduz a carga no Power Query.
-- =========================================================================

-- 1. DIMENSÃO CLIENTE
CREATE OR REPLACE VIEW vw_dim_cliente AS
SELECT 
    client_id AS sk_cliente,
    UPPER(company_name) AS nome_empresa,
    industry_segment AS segmento_mercado,
    country || ' - ' || state AS regiao_completa,
    CASE 
        WHEN annual_revenue > 10000000 THEN 'Enterprise'
        WHEN annual_revenue > 1000000 THEN 'Mid-Market'
        ELSE 'SMB'
    END AS porte_cliente
FROM 
    raw_sales_db.customers
WHERE 
    is_active = 1;

-- 2. DIMENSÃO VENDEDOR
CREATE OR REPLACE VIEW vw_dim_vendedor AS
SELECT 
    salesperson_id AS sk_vendedor,
    first_name || ' ' || last_name AS nome_completo,
    job_title AS cargo,
    region AS regiao_atuacao,
    hire_date AS data_contratacao
FROM 
    raw_sales_db.sales_team;

-- 3. DIMENSÃO PRODUTO/SERVIÇO (B2B SaaS)
CREATE OR REPLACE VIEW vw_dim_produto AS
SELECT 
    product_id AS sk_produto,
    product_name AS nome_produto,
    category AS categoria,
    subscription_type AS tipo_assinatura,
    unit_price AS preco_tabela
FROM 
    raw_sales_db.products;

-- 4. FATO VENDAS (A tabela central que liga tudo)
CREATE OR REPLACE VIEW vw_fato_vendas AS
SELECT 
    order_id AS sk_venda,
    client_id AS sk_cliente,
    salesperson_id AS sk_vendedor,
    product_id AS sk_produto,
    CAST(order_date AS DATE) AS data_emissao,
    quantity AS quantidade,
    total_amount AS valor_bruto,
    discount_applied AS desconto,
    (total_amount - discount_applied) AS valor_liquido,
    cost_of_goods AS custo,
    -- Margem de contribuição
    ((total_amount - discount_applied) - cost_of_goods) AS margem_bruta
FROM 
    raw_sales_db.orders
WHERE 
    status = 'Closed Won'; -- Filtra apenas vendas concluídas e ganhas
