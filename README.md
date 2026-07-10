<div align="center">
  
  # 📊 Executive B2B Sales Dashboard
  
  <p align="center">
    <img src="https://img.shields.io/badge/Power_BI-F2C811?style=for-the-badge&logo=powerbi&logoColor=black"/>
    <img src="https://img.shields.io/badge/DAX-Advanced-004578?style=for-the-badge&logo=microsoft&logoColor=white"/>
    <img src="https://img.shields.io/badge/SQL_Server-CC2927?style=for-the-badge&logo=microsoft-sql-server&logoColor=white"/>
    <img src="https://img.shields.io/badge/Data_Modeling-Star_Schema-4EA94B?style=for-the-badge&logo=databricks&logoColor=white"/>
  </p>
  
  <p align="center">
    <i>Transformando dados comerciais complexos em inteligência acionável para a Diretoria Executiva.</i>
  </p>
</div>

<br>

---

## 🎯 Contexto do Negócio

A diretoria comercial (B2B) enfrentava um problema clássico: **Muitos dados, pouca visibilidade.** As informações de faturamento, metas de vendedores e evolução da carteira de clientes estavam fragmentadas em planilhas e relatórios lentos de CRM. 

O objetivo deste projeto foi projetar um modelo de dados escalável (Star Schema) no banco de dados e construir um **Dashboard Executivo em Power BI** que permitisse analisar a saúde financeira das vendas, a taxa de conversão do funil e o atingimento de metas em tempo real (Year-to-Date - YTD).

---

## 📸 Visão Geral do Dashboard (Telas)

> 💡 **Nota do Autor:** Abaixo estão as capturas de tela das principais visões do relatório desenvolvido no Power BI Desktop.

### 1. Visão Executiva (C-Level)
*(Insira aqui o print da tela principal do seu Dashboard: Ex: `docs/screenshots/visao_executiva.png`)*
<p align="center">
  <img src="https://placehold.co/800x450/eeeeee/999999?text=Print+do+Dashboard+Aqui" width="800" alt="Visão Executiva"/>
</p>
**Destaques:** Acompanhamento de Faturamento vs Meta, Crescimento MoM (Month-over-Month) e Margem de Lucro Geral.

### 2. Visão de Performance de Vendedores
*(Insira aqui o print da tela de análise por Vendedor/Região)*
<p align="center">
  <img src="https://placehold.co/800x450/eeeeee/999999?text=Print+da+Performance+Aqui" width="800" alt="Performance de Vendas"/>
</p>
**Destaques:** Ranking de executivos de conta, ticket médio B2B e tempo médio de fechamento de negócios.

---

## 🏗️ Modelagem de Dados (Star Schema)

Para garantir performance visual e clareza no desenvolvimento das métricas DAX, os dados brutos foram transformados em um modelo Estrela (*Star Schema*). Todo o ETL inicial e a criação das `Views` de consumo foram feitos via **SQL** (Scripts disponíveis na pasta `/data`).

```mermaid
erDiagram
    FATO_VENDAS {
        int id_venda PK
        int sk_cliente FK
        int sk_vendedor FK
        date data_emissao FK
        decimal valor_bruto
        decimal custo
    }
    DIM_CLIENTE {
        int sk_cliente PK
        string nome_empresa
        string segmento_mercado
        string regiao
    }
    DIM_VENDEDOR {
        int sk_vendedor PK
        string nome
        string nivel_senioridade
    }
    DIM_TEMPO {
        date data PK
        int ano
        string mes_nome
        int trimestre
    }

    DIM_CLIENTE ||--o{ FATO_VENDAS : "filtra"
    DIM_VENDEDOR ||--o{ FATO_VENDAS : "filtra"
    DIM_TEMPO ||--o{ FATO_VENDAS : "filtra"
```

---

## 🧠 Engenharia DAX (Inteligência de Negócios)

Não basta apenas somar valores; a diretoria precisa de contexto (comparações históricas e análises dinâmicas). Abaixo destaco duas das dezenas de medidas complexas criadas neste projeto (O arquivo completo com as métricas está na pasta `/dax_measures`).

**1. Faturamento Acumulado no Ano (YTD):**
```dax
Receita YTD = 
CALCULATE(
    [Total Receita],
    DATESYTD(Dim_Tempo[Data])
)
```

**2. Crescimento Ano Contra Ano (YoY %):**
```dax
Receita YoY % = 
VAR ReceitaAnoAnterior = 
    CALCULATE(
        [Total Receita],
        SAMEPERIODLASTYEAR(Dim_Tempo[Data])
    )
RETURN
    DIVIDE([Total Receita] - ReceitaAnoAnterior, ReceitaAnoAnterior, 0)
```

---

## 📂 Estrutura do Repositório

```text
powerbi-b2b-sales-dashboard/
├── README.md                 <-- Documentação e Storytelling do Dashboard
├── data/
│   └── modelo_dados_b2b.sql  <-- Views em SQL para criação do Star Schema
├── dax_measures/
│   └── inteligencia_com.dax  <-- Fórmulas DAX avançadas exportadas
├── docs/
│   └── screenshots/          <-- Prints do relatório pronto
└── reports/                  <-- Onde o arquivo .pbix original deve ser salvo
```

---
<div align="center">
  <b>Extraindo o máximo de valor dos dados corporativos.</b><br>
  Desenvolvido por <a href="https://www.linkedin.com/in/marcelo-vitor-lima-da-silva-a487879b/">Marcelo Vitor</a>
</div>
