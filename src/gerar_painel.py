"""
Calcula os indicadores comerciais e gera o painel interativo (docs/index.html).

Lê o banco gerado por etl_pipeline.py, grava resultados/indicadores.json
(fonte dos números citados no README) e monta o painel em Plotly.

Uso:
    python src/gerar_painel.py            # Plotly carregado por CDN
    python src/gerar_painel.py --inline   # Plotly embutido, abre sem internet
"""
import argparse
import json
import sqlite3
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

RAIZ = Path(__file__).resolve().parents[1]
DB_PATH = RAIZ / "data" / "processed" / "crm_b2b.db"
SAIDA_HTML = RAIZ / "docs" / "index.html"
SAIDA_JSON = RAIZ / "resultados" / "indicadores.json"

AZUL, LARANJA, CINZA, TEXTO, TEXTO2 = "#257de0", "#f47230", "#c9ced6", "#191919", "#666666"
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
LIMITE_MIX = 0.30


def usd(v, casas=0):
    s = f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"US$ {s}"


def calcular(conn):
    f = pd.read_sql("SELECT * FROM fato_oportunidades", conn, parse_dates=["data_engajamento", "data_fechamento"])
    prod = pd.read_sql("SELECT * FROM dim_produto", conn)
    vend = pd.read_sql("SELECT * FROM dim_vendedor", conn)
    f = f.merge(prod[["produto", "faixa_preco"]], on="produto").merge(vend, on="vendedor")
    fech = f[f.fechada == 1].copy()
    fech["tri"] = "T" + fech.data_fechamento.dt.quarter.astype(str)
    ganhos = fech[fech.ganha == 1].copy()

    tri = fech.groupby("tri").agg(receita=("valor_fechado", "sum"), ganhos=("ganha", "sum"), conv=("ganha", "mean"))

    def por_tri(df, t):
        return df[df.tri == t].groupby("produto").agg(receita=("valor_fechado", "sum"), ganhos=("ganha", "sum"))
    t2, t4 = por_tri(ganhos, "T2"), por_tri(ganhos, "T4")
    var = (t4.receita - t2.receita).sort_values()
    gtk = fech[(fech.produto == "GTK 500")]

    mensal = ganhos.groupby(ganhos.data_fechamento.dt.to_period("M")).valor_fechado.sum()
    mensal.index = mensal.index.astype(str)
    ganhos["mes_tri"] = (ganhos.data_fechamento.dt.month - 1) % 3 + 1
    t24 = ganhos[ganhos.tri.isin(["T2", "T3", "T4"])]
    pct_mes_tri = t24.groupby("mes_tri").valor_fechado.sum() / t24.valor_fechado.sum() * 100

    ag = fech.groupby("vendedor").agg(conv=("ganha", "mean"), fechados=("fechada", "sum"))
    g = ganhos.groupby("vendedor").agg(receita=("valor_fechado", "sum"), ganhos=("ganha", "sum"),
                                        ticket=("valor_fechado", "mean"),
                                        mix=("faixa_preco", lambda s: (s == "Alto valor").mean()))
    ag = ag.join(g).join(vend.set_index("vendedor")).sort_values("receita", ascending=False)
    alto = ganhos.faixa_preco.eq("Alto valor")
    tk_alto, tk_ent = ganhos[alto].valor_fechado.mean(), ganhos[~alto].valor_fechado.mean()
    baixo_mix = ag[ag.mix < LIMITE_MIX]
    topo, base = ag.iloc[0], ag.iloc[-1]

    ciclo_ganho_max = int(ganhos.ciclo_dias.max())
    aberto = f[f.etapa == "Negociação"]
    vencido = aberto[aberto.idade_aberta_dias > ciclo_ganho_max]
    sem_conta_abertos = f[(f.fechada == 0) & (f.conta == "Não informada")]
    vend_sem_opp = sorted(set(vend.vendedor) - set(f.vendedor))

    ind = {
        "moeda": "USD",
        "receita_total": float(ganhos.valor_fechado.sum()),
        "negocios_ganhos": int(len(ganhos)),
        "negocios_fechados": int(len(fech)),
        "taxa_conversao_pct": round(fech.ganha.mean() * 100, 1),
        "ticket_medio": round(ganhos.valor_fechado.mean(), 2),
        "periodo_fechamentos": [str(fech.data_fechamento.min().date()), str(fech.data_fechamento.max().date())],
        "queda_t2_t4": {
            "receita_t2": float(tri.loc["T2", "receita"]), "receita_t4": float(tri.loc["T4", "receita"]),
            "variacao": float(tri.loc["T4", "receita"] - tri.loc["T2", "receita"]),
            "variacao_pct": round((tri.loc["T4", "receita"] / tri.loc["T2", "receita"] - 1) * 100, 1),
            "gtx_pro_variacao": float(var["GTX Pro"]), "gtk500_variacao": float(var["GTK 500"]),
            "gtx_pro_gtk500_pct_da_queda": round((var["GTX Pro"] + var["GTK 500"]) / var.sum() * 100, 1),
            "gtk500_ganhos_t2": int(t2.loc["GTK 500", "ganhos"]), "gtk500_ganhos_t4": int(t4.loc["GTK 500", "ganhos"]),
            "gtk500_conv_t4_pct": round(gtk[gtk.tri == "T4"].ganha.mean() * 100, 1),
            "gtk500_fechados_t4": int((gtk.tri == "T4").sum()),
            "gtk500_conv_t2_t3_pct": round(gtk[gtk.tri.isin(["T2", "T3"])].ganha.mean() * 100, 1),
            "conversao_t1_pct": round(tri.loc["T1", "conv"] * 100, 1),
            "conversao_t2_t4_pct": [round(tri.loc[t, "conv"] * 100, 1) for t in ["T2", "T3", "T4"]],
        },
        "vendedores": {
            "ativos": int(len(ag)),
            "conversao_min_pct": round(ag.conv.min() * 100, 1), "conversao_max_pct": round(ag.conv.max() * 100, 1),
            "correlacao_receita_conversao": round(ag.receita.corr(ag.conv), 2),
            "correlacao_receita_mix": round(ag.receita.corr(ag.mix), 2),
            "topo": {"nome": topo.name, "receita": float(topo.receita), "conv_pct": round(topo.conv * 100, 1),
                     "mix_pct": round(topo.mix * 100, 1), "ticket": round(topo.ticket, 0)},
            "base": {"nome": base.name, "receita": float(base.receita), "conv_pct": round(base.conv * 100, 1),
                     "mix_pct": round(base.mix * 100, 1), "ticket": round(base.ticket, 0)},
            "alto_valor_pct_ganhos": round(alto.mean() * 100, 1),
            "alto_valor_pct_receita": round(ganhos[alto].valor_fechado.sum() / ganhos.valor_fechado.sum() * 100, 1),
            "ticket_alto_valor": round(tk_alto, 0), "ticket_entrada": round(tk_ent, 0),
            "diferenca_ticket": round(tk_alto - tk_ent, 0),
            "abaixo_30pct_mix": list(baixo_mix.index),
            "abaixo_30pct_mix_ganhos": int(baixo_mix.ganhos.sum()),
            "cadastrados_sem_oportunidade": vend_sem_opp,
        },
        "pipeline": {
            "em_negociacao": int(len(aberto)), "valor_tabela": float(aberto.valor_potencial.sum()),
            "maior_ciclo_ganho_dias": ciclo_ganho_max,
            "ciclo_ganho_p90_dias": int(ganhos.ciclo_dias.quantile(0.9)),
            "vencidos": int(len(vencido)), "vencidos_valor": float(vencido.valor_potencial.sum()),
            "vencidos_pct_valor": round(vencido.valor_potencial.sum() / aberto.valor_potencial.sum() * 100, 1),
            "valor_dentro_do_ciclo": float(aberto.valor_potencial.sum() - vencido.valor_potencial.sum()),
            "idade_mediana_dias": int(aberto.idade_aberta_dias.median()),
            "abertos_sem_conta": int(len(sem_conta_abertos)),
            "abertos_total": int((f.fechada == 0).sum()),
            "ciclo_medio_ganho": round(ganhos.ciclo_dias.mean(), 1),
            "ciclo_medio_perdido": round(fech[fech.ganha == 0].ciclo_dias.mean(), 1),
        },
        "fim_de_trimestre": {
            "pct_mes1": round(pct_mes_tri[1], 1), "pct_mes2": round(pct_mes_tri[2], 1),
            "pct_mes3": round(pct_mes_tri[3], 1),
            "receita_mes3_sobre_mes1": round(pct_mes_tri[3] / pct_mes_tri[1], 2),
        },
    }
    frames = {"mensal": mensal, "var": var, "ag": ag, "aberto": aberto, "ciclo_max": ciclo_ganho_max}
    return ind, frames


def layout(fig, titulo, subtitulo, altura=380):
    fig.update_layout(
        title=dict(text=f"<b>{titulo}</b><br><span style='font-size:13px;color:{TEXTO2}'>{subtitulo}</span>",
                   x=0, xanchor="left", font=dict(size=17, color=TEXTO)),
        height=altura, margin=dict(l=10, r=24, t=78, b=40), paper_bgcolor="white", plot_bgcolor="white",
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", color=TEXTO, size=12),
        hoverlabel=dict(bgcolor="white", font_size=12), showlegend=False)
    fig.update_xaxes(showgrid=False, linecolor="#d0d4da", tickfont=dict(color=TEXTO2))
    fig.update_yaxes(gridcolor="#eceef1", zeroline=False, tickfont=dict(color=TEXTO2))
    return fig


def graficos(fr, ind):
    figs = []
    m = fr["mensal"]
    rot = [f"{MESES[int(a[5:]) - 1]}/{a[2:4]}" for a in m.index]
    cores = [CINZA if a == "2017-03" else LARANJA if int(a[5:]) % 3 == 0 else AZUL for a in m.index]
    f = go.Figure(go.Bar(x=rot, y=m.values / 1e6, marker=dict(color=cores, cornerradius=4),
                         hovertemplate="%{x}<br>Receita: US$ %{y:.2f} mi<extra></extra>"))
    f.update_yaxes(title="US$ milhões", tickformat=".1f")
    ft = ind["fim_de_trimestre"]
    figs.append(("receita", layout(
        f, "Receita mensal de negócios ganhos (2017)",
        f"Laranja: último mês do trimestre, {ft['pct_mes3']:.0f}% da receita de abr a dez. Mar/17 (cinza) acumula negócios abertos desde out/16")))

    v = fr["var"].iloc[::-1]
    f = go.Figure(go.Bar(y=v.index, x=v.values / 1e3, orientation="h",
                         marker=dict(color=[LARANJA if p in ("GTX Pro", "GTK 500") else CINZA for p in v.index],
                                     cornerradius=4),
                         text=[f"{x / 1e3:+.0f} mil".replace("-", "−") for x in v.values], textposition="outside",
                         cliponaxis=False, hovertemplate="%{y}<br>Variação: US$ %{x:.1f} mil<extra></extra>"))
    f.update_xaxes(title="Variação da receita, 2º para 4º trimestre (US$ mil)", range=[-150, 40])
    figs.append(("queda", layout(f, "Variação da receita por produto: T2 → T4",
                                 "Receita de negócios ganhos por trimestre de fechamento", 380)))

    ag = fr["ag"].iloc[::-1]
    f = go.Figure(go.Bar(y=ag.index, x=ag.receita / 1e3, orientation="h",
                         marker=dict(color=[LARANJA if x < LIMITE_MIX else AZUL for x in ag.mix], cornerradius=4),
                         customdata=ag[["conv", "mix", "ticket"]].assign(conv=lambda d: d.conv * 100,
                                                                         mix=lambda d: d.mix * 100),
                         hovertemplate="%{y}<br>Receita: US$ %{x:.0f} mil<br>Conversão: %{customdata[0]:.1f}%"
                                       "<br>Ganhos em alto valor: %{customdata[1]:.0f}%"
                                       "<br>Ticket médio: US$ %{customdata[2]:,.0f}<extra></extra>"))
    f.update_xaxes(title="Receita (US$ mil)")
    figs.append(("vendedores", layout(
        f, "Receita por vendedor",
        "Em laranja, quem tem menos de 30% dos ganhos em produtos de alto valor", 720)))

    a = fr["aberto"]
    lim, p90 = fr["ciclo_max"], ind["pipeline"]["ciclo_ganho_p90_dias"]
    faixas = pd.cut(a.idade_aberta_dias, [0, p90, lim, 250, 10_000],
                    labels=[f"até {p90} dias", f"{p90 + 1} a {lim} dias", f"{lim + 1} a 250 dias", "mais de 250 dias"])
    s = a.groupby(faixas, observed=False).valor_potencial.agg(["sum", "count"])
    f = go.Figure(go.Bar(x=s.index.astype(str), y=s["sum"] / 1e6,
                         marker=dict(color=[AZUL, AZUL, LARANJA, LARANJA], cornerradius=4),
                         customdata=s["count"], text=[f"{n} negócios" for n in s["count"]], textposition="outside",
                         cliponaxis=False,
                         hovertemplate="%{x}<br>Valor de tabela: US$ %{y:.2f} mi<br>%{customdata} negócios"
                                       "<extra></extra>"))
    f.update_yaxes(title="US$ milhões (preço de tabela)", tickformat=".1f")
    f.update_xaxes(title="Tempo em negociação em 31/12/2017")
    figs.append(("pipeline", layout(
        f, "Pipeline em negociação por tempo parado",
        f"Laranja: acima de {lim} dias, o maior ciclo de qualquer negócio ganho", 380)))
    return figs


def montar_html(ind, figs, inline):
    p = ind["pipeline"]
    kpis = [("Receita de negócios ganhos", usd(ind["receita_total"])),
            ("Taxa de conversão", f"{ind['taxa_conversao_pct']:.1f}%".replace(".", ",")),
            ("Ticket médio", usd(ind["ticket_medio"])),
            ("Pipeline parado além do ciclo", usd(p["vencidos_valor"]))]
    blocos = []
    for i, (nome, fig) in enumerate(figs):
        js = ("cdn" if not inline else True) if i == 0 else False
        blocos.append(f'<section class="card" id="{nome}">'
                      + fig.to_html(full_html=False, include_plotlyjs=js, config={"displayModeBar": False})
                      + "</section>")
    kpi_html = "".join(f'<div class="kpi"><span>{t}</span><b>{v}</b></div>' for t, v in kpis)
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Painel comercial B2B · MavenTech</title>
<style>
body{{margin:0;background:#f4f5f7;color:{TEXTO};font-family:Inter,"Segoe UI",Arial,sans-serif}}
main{{max-width:1100px;margin:0 auto;padding:28px 20px 40px}}
h1{{font-size:24px;margin:0 0 4px}} p.sub{{color:{TEXTO2};margin:0 0 20px;font-size:14px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:16px}}
.kpi{{background:white;border-radius:10px;padding:16px 18px;box-shadow:0 1px 2px rgba(0,0,0,.06)}}
.kpi span{{display:block;font-size:13px;color:{TEXTO2}}} .kpi b{{display:block;font-size:24px;margin-top:6px}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
.card{{background:white;border-radius:10px;padding:14px 16px 6px;box-shadow:0 1px 2px rgba(0,0,0,.06)}}
#receita{{grid-column:1/-1}} #vendedores{{grid-row:span 2}}
@media(max-width:820px){{.grid{{grid-template-columns:1fr}} #vendedores{{grid-row:auto}}}}
footer{{color:{TEXTO2};font-size:12px;margin-top:18px}}
</style></head><body><main>
<h1>Desempenho comercial B2B · MavenTech</h1>
<p class="sub">CRM com {ind['negocios_fechados']:,} negócios fechados entre mar e dez/2017 · base pública da Maven Analytics · valores em dólares</p>
<div class="kpis">{kpi_html}</div>
<div class="grid">{''.join(blocos)}</div>
<footer>Gerado por src/gerar_painel.py · Marcelo Vitor</footer>
</main></body></html>""".replace(f"{ind['negocios_fechados']:,}", f"{ind['negocios_fechados']:,}".replace(",", "."))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--inline", action="store_true", help="embute o Plotly no HTML (abre sem internet)")
    args = ap.parse_args()
    with sqlite3.connect(DB_PATH) as conn:
        indicadores, frames = calcular(conn)
    SAIDA_JSON.parent.mkdir(exist_ok=True)
    SAIDA_JSON.write_text(json.dumps(indicadores, ensure_ascii=False, indent=2), encoding="utf-8")
    SAIDA_HTML.parent.mkdir(exist_ok=True)
    SAIDA_HTML.write_text(montar_html(indicadores, graficos(frames, indicadores), args.inline), encoding="utf-8")
    print(f"Indicadores: {SAIDA_JSON}\nPainel: {SAIDA_HTML}")
