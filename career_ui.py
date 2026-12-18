"""Elementos visuais compartilhados entre os painéis de carreira."""

from html import escape
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from version import VERSION


GOLD = "#F4C759"
PURPLE = "#A78BFA"
BLUE = "#65B5E8"
RED = "#F08080"
GREEN = "#5CC49D"
LABELS = {"points": "Pontos", "rebounds": "Rebotes", "assists": "Assistências",
          "fg_pct": "FG%", "blocks": "Tocos", "steals": "Roubos",
          "turnovers": "Erros (TO)", "impact": "Impacto"}
BASE = {"season": "Temporada", "phase": "Fase", "game": "Jogo", "round": "Rodada",
        "opponent": "Adversário", "venue": "Mando", "result": "Resultado", "mode": "Modalidade", "origin": "Origem do registro",
        "team_points": "Seu time (pts)", "opp_points": "Adversário (pts)", "margin": "Saldo"}


def fmt(value, digits=1, suffix=""):
    if value is None or pd.isna(value):
        return "—"
    return f"{value:.{digits}f}".replace(".", ",") + suffix


def metrics(items, icons=None):
    icons = icons or {}
    for col, (label, value) in zip(st.columns(len(items), gap="small", wrap=True), items):
        col.metric(label, value, border=True, icon=icons.get(label))


def table(frame, columns, labels=None):
    labels = labels or {}
    shown = frame.loc[:, columns].rename(columns=labels)
    config = {c: st.column_config.NumberColumn(c, format="%.1f")
              for c in shown.select_dtypes(include="float").columns}
    if len(shown.columns) and pd.api.types.is_string_dtype(shown.iloc[:, 0]):
        first = shown.columns[0]
        config[first] = st.column_config.TextColumn(first, pinned=True)
    st.dataframe(shown, hide_index=True, width="stretch", column_config=config, row_height=34)


def render_html(body):
    """Renderiza os templates locais pelo componente Markdown do Streamlit.

    Evita a dependência do módulo JavaScript separado de st.html na hospedagem.
    Usar somente com templates próprios e valores dinâmicos escapados.
    """
    st.markdown(body, unsafe_allow_html=True)


def apply_style():
    css = (Path(__file__).resolve().parent / "assets" / "career.css").read_text(encoding="utf-8")
    render_html(f"<style>\n{css}\n</style>")


def hero_html(last):
    """Cabeçalho original, com os dados do último jogo de toda a carreira."""
    team = escape(str(last.team))
    opponent = escape(str(last.opponent))
    phase = escape(str(last.phase))
    season = escape(str(last.season))
    game = int(last.game)
    result_label = "Vitória" if last.result == "W" else "Derrota"
    result_class = "win" if last.result == "W" else "loss"
    return f"""<section class="nba-hero" aria-label="NBA Analytics e último jogo registrado">
      <div class="nba-brand">
        <h1>NBA <span>Analytics</span></h1>
        <p class="nba-person">Matheus Barros</p>
        <p class="nba-team">{team} · MyCareer Eras · V{VERSION}</p>
      </div>
      <div class="nba-last-game">
        <div class="nba-last-label">Último jogo registrado</div>
        <div class="nba-last-context">{season} · {phase} #{game}</div>
        <div class="nba-score-row"><span class="nba-score" aria-label="Seu time {int(last.team_points)}; adversário {int(last.opp_points)}"><strong>{int(last.team_points)}</strong> – {int(last.opp_points)}</span><span class="nba-result {result_class}">{result_label}</span></div>
        <div class="nba-last-opponent">vs. {opponent}</div>
      </div>
    </section>"""


def award_cards_html(rows):
    """Gera cartões de conquistas somente a partir dos registros confirmados/status."""
    css_status = {"Conquistado": "earned", "Em disputa": "pending", "Não conquistado": "missed"}
    cards = []
    for row in rows.itertuples(index=False):
        status = str(row.status)
        context = "" if pd.isna(row.context) else escape(str(row.context))
        category = "" if pd.isna(row.category) else escape(str(row.category))
        cards.append(f'<article class="nba-award-card {css_status.get(status, "missed")}"><div class="nba-award-name">{escape(str(row.award))}</div><div class="nba-award-status">{escape(status)}<span class="nba-award-type"> · {category}</span></div><div class="nba-award-context">{context}</div></article>')
    return '<section class="nba-awards-grid" aria-label="Conquistas da temporada">' + "".join(cards) + "</section>"


def best_game_html(row):
    context = f"{row.season} · {row.phase} · Jogo {int(row.game)}"
    result = "Vitória" if row.result == "W" else "Derrota"
    return f'<section class="nba-best-game"><span class="nba-best-opponent">vs. {escape(str(row.opponent))}</span><span class="nba-best-context">{escape(context)} · {int(row.team_points)}–{int(row.opp_points)} ({result})</span></section>'


def render_chart(chart, **kwargs):
    """Mantém fontes, grid e margens consistentes em gráficos nativos e compostos."""
    styled = (chart.configure_view(stroke=None)
              .configure_axis(gridOpacity=.17, labelFontSize=11, titleFontSize=12, labelLimit=200, titlePadding=8)
              .configure_title(anchor="start", fontSize=15, fontWeight=700, offset=12)
              .configure_legend(labelFontSize=11, titleFontSize=12, labelLimit=190))
    with st.container(border=True):
        st.altair_chart(styled, width="stretch", **kwargs)


def timeline(games, values, title, ylabel, colors):
    if not games[list(values)].notna().any().any():
        st.info(f"{title}: nenhum valor registrado neste recorte.")
        return
    data = games.reset_index(drop=True).copy()
    data["ordem"] = data.index + 1
    data = data.rename(columns=values)
    cols = list(values.values())
    percent = ylabel == "%"
    chart = alt.Chart(data).transform_fold(cols, as_=["Série", "Valor"]).mark_line(point=alt.OverlayMarkDef(size=22), strokeWidth=2).encode(
        x=alt.X("ordem:Q", title="Partida no recorte", axis=alt.Axis(tickMinStep=1)),
        y=alt.Y("Valor:Q", title=ylabel, scale=alt.Scale(domain=[0, 100]) if percent else alt.Scale(zero=False),
                axis=alt.Axis(format=".0f", tickCount=6) if percent else alt.Axis()),
        color=alt.Color("Série:N", scale=alt.Scale(domain=cols, range=colors), legend=alt.Legend(title=None, orient="bottom")),
        tooltip=[alt.Tooltip("match:N", title="Partida"), alt.Tooltip("opponent:N", title="Adversário"),
                 "Série:N", alt.Tooltip("Valor:Q", format=".1f")],
    ).properties(height=270, title=title).interactive()
    render_chart(chart)
