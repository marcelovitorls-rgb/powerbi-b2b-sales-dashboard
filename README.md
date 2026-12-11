<div align="center">

# 📊 Executive B2B Sales Dashboard

<p align="center">
  <img src="https://img.shields.io/badge/Power_BI-F2C811?style=for-the-badge&logo=powerbi&logoColor=black"/>
  <img src="https://img.shields.io/badge/DAX-004578?style=for-the-badge&logo=microsoft&logoColor=white"/>
  <img src="https://img.shields.io/badge/SQL-003B57?style=for-the-badge&logo=sqlite&logoColor=white"/>
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white"/>
</p>

<i>Por que a receita caiu no 2º semestre, e o que o funil esconde.</i>

**[▶ Abrir o painel interativo](https://marcelovitorls-rgb.github.io/powerbi-b2b-sales-dashboard/)** · **Medidas DAX:** [inteligencia_comercial.dax](dax_measures/inteligencia_comercial.dax) · **SQL:** [modelo_estrela.sql](sql/modelo_estrela.sql) · [analises_comerciais.sql](sql/analises_comerciais.sql)

</div>

---

## 1. Contexto e problema de negócio

A **MavenTech**, empresa (fictícia) que vende hardware para grandes empresas, fechou **US$ 10,0 milhões** em 2017, mas a receita caiu **9,2% do 2º para o 4º trimestre**.
A diretoria comercial não sabe se o problema é conversão, vendedor ou produto, e não confia no forecast do CRM.
O objetivo é explicar a queda, separar o que move a receita do que só parece mover e dizer quanto do pipeline é real. Base: CRM público da Maven Analytics, com 8.800 oportunidades de 35 vendedores.

## 2. Origem e limpeza dos dados (ETL)

**Origem:** 4 CSVs exportados do CRM: oportunidades, contas, produtos e equipe de vendas ([Maven Analytics Data Playground](https://mavenanalytics.io/data-playground/crm-sales-opportunities)). O pipeline baixa uma cópia pública fixada numa revisão do GitHub, para que qualquer pessoa chegue aos mesmos números.

O [`etl_pipeline.py`](src/etl_pipeline.py) **mede cada problema antes de tratar** e grava a auditoria em [`resultados/qualidade_dados.csv`](resultados/qualidade_dados.csv):

| Problema encontrado | Ocorrências | Tratamento |
|---|---:|---|
| Produto escrito diferente na fato e na dimensão (`GTXPro` x `GTX Pro`) | 1.480 | Nome padronizado. Sem isso, **17% das oportunidades** ficariam sem produto no Power BI e a receita do GTX Pro, o produto que mais fatura, sumiria dos gráficos |
| Oportunidades em aberto sem conta (cliente) | 1.425 | Conta `Não informada`, que vira indicador de higiene do CRM em vez de linha em branco |
| Oportunidades em aberto sem data e valor de fechamento | 2.089 | Esperado nessa etapa; valor potencial estimado pelo preço de tabela |
| Oportunidades em prospecção sem data de engajamento | 500 | Fora das métricas de ciclo |
| Erros de digitação em setor e país (`technolgy`, `Philipines`) | 13 | Corrigidos para não partir filtros e agrupamentos em dois |
| Vendedores cadastrados sem nenhuma oportunidade | 5 | Mantidos na dimensão; viram indicador de capacidade ociosa |
| 2 colunas de data gravadas como texto | 2 | Convertidas para data |
| Fechamento antes do engajamento, IDs ou linhas duplicadas | 0 | Checados a cada execução |

**Regras de negócio:** receita = valor dos negócios **ganhos**; taxa de conversão = ganhos ÷ (ganhos + perdidos). O 1º trimestre de 2017 só tem fechamentos de março, que acumulam negócios abertos desde out/2016 (conversão de 82%, fora da curva). Por isso fica fora das comparações entre trimestres.

**Checagens que travam o pipeline:** toda chave da fato precisa existir na sua dimensão (produto, vendedor e conta), o ID de oportunidade precisa ser único e o ciclo de venda não pode ser negativo.

```mermaid
erDiagram
    FATO_OPORTUNIDADES {
        string id_oportunidade PK
        string vendedor FK
        string produto FK
        string conta FK
        date data_fechamento FK
        string etapa
        int ganha
        decimal receita
        int ciclo_dias
        decimal valor_potencial
    }
    DIM_VENDEDOR {
        string vendedor PK
        string gerente
        string regional
    }
    DIM_PRODUTO {
        string produto PK
        string serie
        decimal preco_tabela
        string faixa_preco
    }
    DIM_CONTA {
        string conta PK
        string setor
        string pais_sede
    }
    DIM_CALENDARIO {
        date data PK
        string trimestre
        int mes_do_trimestre
    }
    DIM_VENDEDOR ||--o{ FATO_OPORTUNIDADES : filtra
    DIM_PRODUTO ||--o{ FATO_OPORTUNIDADES : filtra
    DIM_CONTA ||--o{ FATO_OPORTUNIDADES : filtra
    DIM_CALENDARIO ||--o{ FATO_OPORTUNIDADES : filtra
```

## 3. Principais insights (o "E daí?")

**1. A queda do 2º para o 4º trimestre veio de dois produtos, e um deles perdeu só 4 negócios.**
A receita caiu de US$ 3,09 milhões para US$ 2,80 milhões (**−US$ 283,6 mil**). **GTX Pro (−US$ 120,0 mil)** e **GTK 500 (−US$ 103,4 mil)** explicam **79%** da queda. O GTK 500 custa US$ 26.768 por unidade: caiu de 7 para 3 negócios ganhos, porque a conversão dele foi de **64,7% (T2–T3) para 42,9% no T4**. Esses quatro negócios a menos respondem por mais de um terço da queda.

**2. O que separa os vendedores é o mix de produtos, não a habilidade de fechar.**
A conversão dos 30 vendedores ativos fica entre **55% e 70%**, e não tem relação com a receita (correlação de −0,09). A diferença está no que cada um vende: **Darcel Schlecht** faturou **US$ 1,15 milhão** com 66% dos ganhos em produtos de alto valor; **Violet Mclelland** faturou **US$ 123 mil** com a mesma conversão (63%), mas só 21% em alto valor. Produtos de alto valor são **44% dos negócios ganhos e 87,5% da receita** (ticket de US$ 4.666 contra US$ 529 dos produtos de entrada).

**3. 82% do pipeline em negociação não deve fechar.**
São 1.589 negócios em negociação, com **US$ 3,89 milhões** em preço de tabela. Mas **1.291 deles (US$ 3,20 milhões) estão parados há mais de 138 dias**, o maior ciclo de qualquer negócio ganho na base (90% dos ganhos fecham em até 106 dias). O pipeline que cabe no histórico é de **US$ 694 mil**. Além disso, 1.425 das 2.089 oportunidades em aberto (68%) não têm cliente registrado.

**4. A receita se concentra no último mês de cada trimestre.**
De abril a dezembro, o 3º mês do trimestre trouxe **41,8% da receita**, contra **24,2% do 1º mês**: 1,7 vez mais. A equipe fecha no fim do trimestre, o que deixa o resultado vulnerável a qualquer atraso de cliente na última semana.

**5. A equipe tem capacidade parada.**
5 dos 35 vendedores cadastrados não têm **nenhuma** oportunidade no CRM. Ou não estão vendendo, ou vendem fora do sistema, e nos dois casos a diretoria não enxerga.

## 4. Recomendações acionáveis

1. **Limpar o pipeline e tornar a conta obrigatória.** Negócio em negociação há mais de 120 dias volta para requalificação ou é encerrado como perdido, e nenhuma oportunidade avança sem cliente registrado. O forecast cai de US$ 3,89 milhões para cerca de **US$ 0,7 milhão realista**, e a diretoria passa a planejar com um número em que pode confiar.
2. **Criar uma meta de mix para os 6 vendedores com menos de 30% dos ganhos em alto valor** (Jonathan Berthelot, Anna Snelling, Lajuana Vencill, Versie Hillebrand, Niesha Huffines e Violet Mclelland), com acompanhamento dos vendedores que mais vendem alto valor. Cada ganho que troca um produto de entrada por um de alto valor acrescenta, em média, US$ 4,1 mil. **Se 10% dos 909 ganhos desses vendedores migrarem, são cerca de US$ 376 mil a mais** no período.
3. **Tratar o GTK 500 como venda estratégica.** Toda oportunidade de GTK 500 passa por revisão do gerente antes da proposta. Voltar à conversão de 64,7% no volume do T4 significa cerca de 1,5 negócio a mais por trimestre, **perto de US$ 41 mil por trimestre**.

## 5. Visualização interativa

O painel [`docs/index.html`](docs/index.html) é gerado do mesmo banco que alimenta o modelo do Power BI, com detalhes ao passar o mouse (conversão, mix e ticket de cada vendedor). **Acesse online: [marcelovitorls-rgb.github.io/powerbi-b2b-sales-dashboard](https://marcelovitorls-rgb.github.io/powerbi-b2b-sales-dashboard/)** (código-fonte em [`docs/index.html`](docs/index.html)). As medidas DAX do relatório estão em [`dax_measures/inteligencia_comercial.dax`](dax_measures/inteligencia_comercial.dax), e os valores de referência de cada uma, em [`resultados/indicadores.json`](resultados/indicadores.json).

![Indicadores gerais](docs/img/kpis.png)

![Receita mensal de negócios ganhos](docs/img/receita.png)

| | |
|---|---|
| ![Variação da receita por produto](docs/img/queda.png) | ![Pipeline em negociação por tempo parado](docs/img/pipeline.png) |

<p align="center"><img src="docs/img/vendedores.png" width="600" alt="Receita por vendedor"/></p>

## ⚙️ Como reproduzir

Requer Python 3.9+.

```bash
git clone https://github.com/marcelovitorls-rgb/powerbi-b2b-sales-dashboard.git
cd powerbi-b2b-sales-dashboard
pip install pandas plotly

python src/etl_pipeline.py --baixar   # baixa o CRM, audita, limpa e carrega o modelo estrela em SQLite
python src/gerar_painel.py            # calcula os indicadores e gera o painel
```

Para o Power BI: rode [`sql/modelo_estrela.sql`](sql/modelo_estrela.sql) em `data/processed/crm_b2b.db`, importe as views `vw_*` (conector ODBC do SQLite), crie os relacionamentos descritos no topo do arquivo DAX e cole as medidas. As consultas de [`sql/analises_comerciais.sql`](sql/analises_comerciais.sql) reproduzem cada número deste README.

## 📂 Estrutura

```text
powerbi-b2b-sales-dashboard/
├── data/                         # CSVs e banco SQLite (gerados; fora do Git)
├── dax_measures/
│   └── inteligencia_comercial.dax  # Medidas DAX do relatório
├── docs/
│   ├── index.html                # Painel interativo
│   └── img/                      # Capturas do painel usadas neste README
├── resultados/
│   ├── indicadores.json          # Todos os números citados neste README
│   └── qualidade_dados.csv       # Auditoria da base bruta
├── sql/
│   ├── modelo_estrela.sql        # Views do modelo estrela (dimensões, calendário e fato)
│   └── analises_comerciais.sql   # 6 consultas analíticas
├── src/
│   ├── etl_pipeline.py           # Extração, auditoria, limpeza e carga
│   └── gerar_painel.py           # Indicadores e painel
└── README.md
```

## Limites da análise

- A empresa e as pessoas são fictícias (base de treino da Maven Analytics); os números são reais dentro da base.
- A base não tem custo nem desconto, então não há análise de margem.
- O valor do pipeline usa o preço de tabela, porque negócios em aberto não têm valor fechado.

---
<div align="center">
  Desenvolvido por <a href="https://www.linkedin.com/in/marcelo-vitor-lima-da-silva-a487879b/">Marcelo Vitor</a>
</div>
