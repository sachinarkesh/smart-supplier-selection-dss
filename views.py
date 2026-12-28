"""Presentation helpers. The scoring logic stays in scoring_model.py."""
from html import escape
import plotly.graph_objects as go
import pandas as pd
import streamlit as st
from scoring_model import CRITERIA, winners

COLORS = ["#18786f", "#56c3ac", "#4975c5", "#e7a54a", "#9250ad", "#bd456b"]


def panel(title, caption=""):
    st.html(f'<div class="panelTitle">{escape(title)}</div><div class="sub">{escape(caption)}</div>')


def recommendation(result):
    lead = result.iloc[0]
    tie = (result.Rank == 1).sum() > 1
    if tie:
        title = "Joint leaders"
        detail = "Equal scores. Review the trade-offs before choosing a supplier."
    else:
        title = "Recommended supplier"
        second = result.iloc[1]
        gap = lead.Total - second.Total
        delta = {c: lead[c+" points"]-second[c+" points"] for c in CRITERIA}
        reason = max(delta, key=delta.get)
        margin = f"{gap:.2f}" if gap >= 0.01 else "under 0.01"
        detail = (f"Leads {second.Supplier} by {margin} points. "
                  f"{reason} gives the largest advantage (+{delta[reason]:.2f} points).")
    st.html(f"""<div class="hero"><div style="flex:1;min-width:190px">
    <div class="eyebrow">{title}</div><div class="supplier">{escape(winners(result))}</div>
    <div class="detail">{escape(detail)}</div></div>
    <div><div class="eyebrow">Weighted score</div>
    <div class="big">{lead.Total:.2f}<span> / 100</span></div></div></div>""")


def bars(result, weights):
    labels = [escape(s) for s in result.Supplier]
    legend = "".join(f'<span><i style="background:{color}"></i>{c} · {weights[c]}%</span>'
                     for c, color in zip(CRITERIA, COLORS))
    st.html('<div class="legend">'+legend+'</div>')
    fig = go.Figure()
    for c, color in zip(CRITERIA, COLORS):
        fig.add_bar(y=labels, x=result[c+" points"], name=c, orientation="h",
                    marker_color=color, width=0.56,
                    customdata=result[c+" score"],
                    hovertemplate="%{y}<br>"+c+" score  %{customdata:.2f}<br>Weighted points  %{x:.2f}<extra></extra>")
    for s, value in zip(labels, result.Total):
        fig.add_annotation(y=s, x=value, xshift=8, xanchor="left", text=f"<b>{value:.2f}</b>",
                           font_size=13, showarrow=False)
    fig.update_layout(height=max(245, 45*len(result)+34), barmode="stack",
                      margin=dict(l=0, r=8, b=0, t=6), showlegend=False,
                      plot_bgcolor="white", paper_bgcolor="white", font_color="#2c4556",
                      yaxis=dict(type="category", autorange="reversed", ticksuffix="   ",
                                 showgrid=False, automargin=True, tickfont_size=14),
                      xaxis=dict(range=[0,116], tickvals=[0,20,40,60,80,100], zeroline=False,
                                 gridcolor="#e8eef1", tickfont_color="#6e8494", fixedrange=True))
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False}, width="stretch")


def comparison(result, orders):
    titles = ["Rank", "Supplier", "Avg. unit price" if orders else "Total price",
              "Quality", "Lead time" if orders else "Delivery",
              "Compliance" if orders else "Reliability", "Score"]
    body = ""
    for _, row in result.iterrows():
        unit = "%" if orders else " / 10"
        values = [str(row.Rank), row.Supplier, f"{row.Price:,.2f}" if orders else f"€{row.Price:,.2f}",
                  f"{row.Quality:.2f}%" if orders else f"{row.Quality:g}"+unit,
                  (f"{row.Delivery:.2f}" if orders else f"{row.Delivery:g}")+" days",
                  f"{row.Reliability:.2f}%" if orders else f"{row.Reliability:g}"+unit,
                  f"{row.Total:.2f}"]
        body += '<tr class="'+('top' if row.Rank==1 else '')+'">' + ''.join(
            '<td>'+escape(v)+'</td>' for v in values)+'</tr>'
    st.html('<div class="tablebox"><table><thead><tr>'+''.join('<th>'+v+'</th>' for v in titles)
            +'</tr></thead><tbody>'+body+'</tbody></table></div>')


def export_csv(snapshot):
    table = pd.DataFrame(snapshot["rows"])
    table = table[["Rank","Supplier","Total",*CRITERIA] +
                  [f"{c} {suffix}" for c in CRITERIA for suffix in ("score", "points")]]
    table["Source"] = snapshot["source"]
    for c, weight in snapshot["weights"].items():
        table[c+" weight (%)"] = weight
    for c in ("Supplier", "Source"):
        table[c] = table[c].map(lambda v: "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v)
    return table.to_csv(index=False, float_format="%.8f").encode("utf-8-sig")
