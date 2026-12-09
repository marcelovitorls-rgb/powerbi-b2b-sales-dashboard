"""
Pipeline ETL do CRM B2B (MavenTech).

Extrai os 4 CSVs do CRM, audita a qualidade, corrige o que impede o modelo
estrela de fechar e carrega dimensões e fato em SQLite (data/processed).
A auditoria fica em resultados/qualidade_dados.csv.

Uso:
    python src/etl_pipeline.py            # usa os CSVs de data/raw
    python src/etl_pipeline.py --baixar   # baixa os CSVs antes
"""
import argparse
import logging
import sqlite3
import urllib.request
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
DB_PATH = RAIZ / "data" / "processed" / "crm_b2b.db"
RESULTADOS = RAIZ / "resultados"

# Base "CRM Sales Opportunities" da Maven Analytics (Data Playground).
# Cópia pública fixada numa revisão do GitHub, para o resultado ser reproduzível.
REV = "29b34a8ae248668817452a88edce03dd580d2a81"
FONTE = f"https://raw.githubusercontent.com/Shrutiijoshi/CRM-Sales-Analysis/{REV}/Dataset/"
ARQUIVOS = ["accounts.csv", "products.csv", "sales_teams.csv", "sales_pipeline.csv"]
DATA_CORTE = pd.Timestamp("2017-12-31")  # último fechamento registrado na base

CORRECOES_PRODUTO = {"GTXPro": "GTX Pro"}
CORRECOES_SETOR = {"technolgy": "technology"}
CORRECOES_PAIS = {"Philipines": "Philippines"}


def baixar_dados():
    RAW.mkdir(parents=True, exist_ok=True)
    for nome in ARQUIVOS:
        with urllib.request.urlopen(FONTE + nome) as resp:
            (RAW / nome).write_bytes(resp.read())
    logging.info("CSVs salvos em %s", RAW)


def extrair():
    faltando = [n for n in ARQUIVOS if not (RAW / n).exists()]
    if faltando:
        raise FileNotFoundError(f"CSVs ausentes em {RAW}: {faltando}. Rode com --baixar.")
    dfs = {n.removesuffix(".csv"): pd.read_csv(RAW / n) for n in ARQUIVOS}
    for nome, df in dfs.items():
        logging.info("Extraído %-15s %5d linhas", nome, len(df))
    return dfs


def auditar(dfs):
    contas, produtos, times, opp = dfs["accounts"], dfs["products"], dfs["sales_teams"], dfs["sales_pipeline"]
    abertos = opp.deal_stage.isin(["Prospecting", "Engaging"])
    produto_orfao = ~opp["product"].isin(produtos["product"])
    linhas = [
        ("Produto escrito diferente da dimensão ('GTXPro' x 'GTX Pro')", int(produto_orfao.sum()),
         "Nome padronizado; sem isso 17% das oportunidades ficariam sem produto no modelo"),
        ("Oportunidades em aberto sem conta (cliente) registrada", int((abertos & opp.account.isna()).sum()),
         "Conta 'Não informada'; vira indicador de higiene do CRM"),
        ("Oportunidades fechadas sem conta", int((~abertos & opp.account.isna()).sum()),
         "Nenhuma; checado a cada execução"),
        ("Oportunidades em prospecção sem data de engajamento", int(opp.engage_date.isna().sum()),
         "Esperado nessa etapa; ficam fora das métricas de ciclo"),
        ("Oportunidades em aberto sem data e valor de fechamento", int(opp.close_value.isna().sum()),
         "Esperado; valor potencial estimado pelo preço de tabela"),
        ("Negócios perdidos com valor zero", int((opp.deal_stage == "Lost").sum()),
         "Esperado; receita e ticket usam só negócios ganhos"),
        ("Colunas de data gravadas como texto", 2, "Convertidas para data"),
        ("Fechamento anterior ao engajamento", int((pd.to_datetime(opp.close_date) < pd.to_datetime(opp.engage_date)).sum()),
         "Nenhum; checado a cada execução"),
        ("Erros de digitação em setor e país ('technolgy', 'Philipines')",
         int(contas.sector.isin(CORRECOES_SETOR).sum() + contas.office_location.isin(CORRECOES_PAIS).sum()),
         "Corrigidos para não quebrar filtros e agrupamentos"),
        ("Vendedores cadastrados sem nenhuma oportunidade", int((~times.sales_agent.isin(opp.sales_agent)).sum()),
         "Mantidos na dimensão; viram indicador de capacidade ociosa"),
        ("IDs de oportunidade duplicados", int(opp.opportunity_id.duplicated().sum()), "Nenhum; chave validada"),
        ("Linhas duplicadas (todas as tabelas)", sum(int(d.duplicated().sum()) for d in dfs.values()),
         "Nenhuma; checado a cada execução"),
    ]
    auditoria = pd.DataFrame(linhas, columns=["problema", "ocorrencias", "tratamento"])
    for _, r in auditoria.iterrows():
        logging.info("Auditoria | %-62s %5d", r.problema, r.ocorrencias)
    return auditoria


def transformar(dfs):
    dim_produto = dfs["products"].rename(columns={"product": "produto", "series": "serie",
                                                  "sales_price": "preco_tabela"})
    dim_produto["faixa_preco"] = dim_produto.preco_tabela.map(lambda v: "Alto valor" if v >= 3000 else "Entrada")

    dim_vendedor = dfs["sales_teams"].rename(columns={"sales_agent": "vendedor", "manager": "gerente",
                                                      "regional_office": "regional"})

    dim_conta = dfs["accounts"].rename(columns={
        "account": "conta", "sector": "setor", "year_established": "ano_fundacao",
        "revenue": "faturamento_anual_musd", "employees": "funcionarios",
        "office_location": "pais_sede", "subsidiary_of": "controladora"})
    dim_conta["setor"] = dim_conta.setor.replace(CORRECOES_SETOR)
    dim_conta["pais_sede"] = dim_conta.pais_sede.replace(CORRECOES_PAIS)
    dim_conta = pd.concat([dim_conta, pd.DataFrame([{"conta": "Não informada", "setor": "Não informado"}])],
                          ignore_index=True)

    opp = dfs["sales_pipeline"].rename(columns={
        "opportunity_id": "id_oportunidade", "sales_agent": "vendedor", "product": "produto",
        "account": "conta", "deal_stage": "etapa", "engage_date": "data_engajamento",
        "close_date": "data_fechamento", "close_value": "valor_fechado"})
    opp["produto"] = opp.produto.replace(CORRECOES_PRODUTO)
    opp["conta"] = opp.conta.fillna("Não informada")
    opp["etapa"] = opp.etapa.map({"Prospecting": "Prospecção", "Engaging": "Negociação",
                                  "Won": "Ganha", "Lost": "Perdida"})
    for c in ["data_engajamento", "data_fechamento"]:
        opp[c] = pd.to_datetime(opp[c], errors="coerce")
    opp["fechada"] = opp.etapa.isin(["Ganha", "Perdida"]).astype(int)
    opp["ganha"] = opp.etapa.eq("Ganha").astype(int)
    opp["ciclo_dias"] = (opp.data_fechamento - opp.data_engajamento).dt.days
    opp["idade_aberta_dias"] = (DATA_CORTE - opp.data_engajamento).dt.days.where(opp.etapa == "Negociação")
    opp = opp.merge(dim_produto[["produto", "preco_tabela"]], on="produto", how="left")
    opp["valor_potencial"] = opp.preco_tabela.where(opp.fechada == 0)
    opp = opp.drop(columns="preco_tabela")

    # Integridade do modelo estrela: toda chave da fato precisa existir na dimensão
    assert opp.id_oportunidade.is_unique
    assert opp.produto.isin(dim_produto.produto).all(), "Produto sem dimensão"
    assert opp.vendedor.isin(dim_vendedor.vendedor).all(), "Vendedor sem dimensão"
    assert opp.conta.isin(dim_conta.conta).all(), "Conta sem dimensão"
    assert (opp.ciclo_dias.dropna() >= 0).all(), "Ciclo negativo"
    logging.info("Transformação concluída: %d oportunidades, %d fechadas, %d ganhas",
                 len(opp), opp.fechada.sum(), opp.ganha.sum())
    return {"dim_produto": dim_produto, "dim_vendedor": dim_vendedor, "dim_conta": dim_conta,
            "fato_oportunidades": opp}


def carregar(tabelas, auditoria):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        for nome, df in tabelas.items():
            df = df.copy()
            for c in df.select_dtypes("datetime").columns:
                df[c] = df[c].dt.strftime("%Y-%m-%d")
            df.to_sql(nome, conn, if_exists="replace", index=False)
        auditoria.to_sql("auditoria_qualidade", conn, if_exists="replace", index=False)
    RESULTADOS.mkdir(exist_ok=True)
    auditoria.to_csv(RESULTADOS / "qualidade_dados.csv", index=False, encoding="utf-8")
    logging.info("Carga concluída em %s", DB_PATH)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--baixar", action="store_true", help="baixa os CSVs antes de rodar")
    if ap.parse_args().baixar:
        baixar_dados()
    dados = extrair()
    relatorio = auditar(dados)
    carregar(transformar(dados), relatorio)
    logging.info("Pipeline executado com sucesso.")
