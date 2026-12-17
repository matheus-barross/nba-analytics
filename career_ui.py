"""Elementos visuais compartilhados entre os painéis de carreira."""

import altair as alt
import pandas as pd
import streamlit as st


GOLD = "#F4C759"
PURPLE = "#A78BFA"
BLUE = "#65B5E8"
RED = "#F08080"
GREEN = "#5CC49D"
LABELS = {"points": "Pontos", "rebounds": "Rebotes", "assists": "Assistências",
          "fg_pct": "FG%", "blocks": "Tocos", "steals": "Roubos",
          "turnovers": "Erros (TO)", "impact": "Impacto"}
BASE = {"season": "Temporada", "phase": "Fase", "game": "Jogo", "round": "Rodada",
        "opponent": "Adversário", "venue": "Mando", "result": "Resultado",
        "team_points": "Seu time (pts)", "opp_points": "Adversário (pts)", "margin": "Saldo"}


def fmt(value, digits=1, suffix=""):
    if value is None or pd.isna(value):
        return "—"
    return f"{value:.{digits}f}".replace(".", ",") + suffix


def metrics(items):
    for col, (label, value) in zip(st.columns(len(items)), items):
        col.metric(label, value)


def table(frame, columns, labels=None):
    labels = labels or {}
    shown = frame.loc[:, columns].rename(columns=labels)
    config = {c: st.column_config.NumberColumn(c, format="%.1f")
              for c in shown.select_dtypes(include="float").columns}
    st.dataframe(shown, hide_index=True, width="stretch", column_config=config)


def timeline(games, values, title, ylabel, colors):
    data = games.reset_index(drop=True).copy()
    data["ordem"] = data.index + 1
    data = data.rename(columns=values)
    cols = list(values.values())
    chart = alt.Chart(data).transform_fold(cols, as_=["Série", "Valor"]).mark_line(point=alt.OverlayMarkDef(size=22), strokeWidth=2).encode(
        x=alt.X("ordem:Q", title="Partida no recorte", axis=alt.Axis(tickMinStep=1)),
        y=alt.Y("Valor:Q", title=ylabel, scale=alt.Scale(zero=False)),
        color=alt.Color("Série:N", scale=alt.Scale(domain=cols, range=colors), legend=alt.Legend(title=None, orient="bottom")),
        tooltip=[alt.Tooltip("match:N", title="Partida"), alt.Tooltip("opponent:N", title="Adversário"),
                 "Série:N", alt.Tooltip("Valor:Q", format=".1f")],
    ).properties(height=270, title=title).interactive()
    st.altair_chart(chart, width="stretch")
