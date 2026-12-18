"""Central de recordes e evolução da carreira (somente leitura)."""

import altair as alt
import pandas as pd
import streamlit as st

from career_core import PHASES
from career_ui import BASE, GOLD, PURPLE, fmt, metrics, render_chart, table
from records_core import RECORDS, career_milestones, evolution, record_board, streak_campaigns, streaks, top_games
from game_source import MODES
from analysis_core import ORIGIN_FILTERS, filter_source


def records_view(games):
    st.caption("Central histórica: estes filtros são próprios da aba. Os filtros gerais acima não alteram os recordes nem os marcos da carreira.")
    c1, c2 = st.columns(2, gap="small", wrap=True)
    season = c1.selectbox("Temporada dos recordes", ["Todas"] + sorted(games.season.unique(), reverse=True), key="records_season")
    phase = c2.selectbox("Fase dos recordes", ["Todas"] + PHASES, key="records_phase")
    c3, c4 = st.columns(2, gap="small", wrap=True)
    mode = c3.selectbox("Modalidade dos recordes", ["Todas"] + MODES, key="records_mode")
    origin = c4.selectbox("Origem dos recordes", ORIGIN_FILTERS, index=1, key="records_origin")
    by_phase = games if phase == "Todas" else games[games.phase.eq(phase)]
    by_phase = filter_source(by_phase, mode, origin)
    scope = by_phase if season == "Todas" else by_phase[by_phase.season.eq(season)]
    st.caption(f"Recordes e sequências: {len(scope)} partidas registradas.")
    st.caption("Por padrão, recordes excluem jogos explicitamente estimados. As origens desconhecidas não equivalem a box scores confirmados; altere a origem para consultar o histórico oficial completo. As sequências quebram nos jogos excluídos.")
    if scope.empty:
        st.info("Nenhuma partida registrada nesta temporada e fase.")
    else:
        single_game_records(scope)
        sequence_view(scope)
    milestone_view(games)
    evolution_view(by_phase)


def single_game_records(games):
    st.subheader("Melhores marcas em uma partida")
    board = record_board(games)
    marks = board.drop_duplicates("indicator").set_index("indicator").value.to_dict()
    for cols in [["player_points", "player_rebounds", "player_assists"],
                 ["player_blocks", "player_steals", "player_impact"], ["team_points", "margin"]]:
        metrics([(f"Recorde: {RECORDS[c]}", fmt(marks.get(RECORDS[c]), 1 if c == "player_impact" else 0)) for c in cols])
    with st.expander("Partidas dos recordes (incluindo empates)", expanded=True):
        table(board, ["indicator", "value", "season", "phase", "game", "opponent", "result", "mode", "origin", "coverage"],
              {**BASE, "indicator": "Recorde", "value": "Marca", "coverage": "Jogos com dados"})
    st.caption("Recordes consideram apenas os valores registrados. Todos os empates na melhor marca são exibidos.")

    st.subheader("Ranking das melhores atuações")
    column = st.selectbox("Indicador do ranking", list(RECORDS), format_func=RECORDS.get, key="records_indicator")
    ranked = top_games(games, column)
    if ranked.empty:
        st.info("Ainda não há dados registrados para esse indicador.")
    else:
        st.caption("Gráfico das 10 primeiras partidas; a tabela inclui também os empates na marca de corte.")
        chart_rows = ranked.head(10)
        chart = alt.Chart(chart_rows).mark_bar(color=GOLD, cornerRadiusEnd=4).encode(
            x=alt.X(f"{column}:Q", title=RECORDS[column]),
            y=alt.Y("match:N", sort=chart_rows.match.tolist(), title=None),
            tooltip=[alt.Tooltip("match:N", title="Partida"), alt.Tooltip("opponent:N", title="Adversário"),
                     alt.Tooltip(f"{column}:Q", title=RECORDS[column], format=".1f")]
        ).properties(title=RECORDS[column], height=max(150, len(chart_rows) * 28))
        render_chart(chart)
        table(ranked, ["rank", "season", "phase", "game", "opponent", "mode", "origin", column, "result", "team_points", "opp_points"] if column != "team_points" else
              ["rank", "season", "phase", "game", "opponent", "mode", "origin", column, "result", "opp_points"],
              {**BASE, "rank": "Posição", column: RECORDS[column]})


def sequence_view(games):
    st.subheader("Sequências de resultados")
    runs = streaks(games)
    last = runs.iloc[-1]
    wins, losses = (runs.loc[runs.result.eq(r), "length"] for r in ("W", "L"))
    metrics([("Maior sequência de vitórias", int(wins.max()) if len(wins) else 0),
             ("Maior sequência de derrotas", int(losses.max()) if len(losses) else 0),
             ("Última sequência do recorte", f"{last.length}{'V' if last.result == 'W' else 'D'}")])
    st.caption(f"Última sequência: {last.season} · {last.phase}, jogos {last.first_game} a {last.last_game}. Sequências não atravessam temporadas, fases ou jogos ausentes.")
    best = runs[runs.result.eq("W")].sort_values("length", ascending=False, kind="stable")
    best = best[best.length.ge(best.length.iloc[min(5, len(best)) - 1])] if not best.empty else best
    if not best.empty:
        st.markdown("**Maiores sequências de vitórias**")
        table(best, ["season", "phase", "length", "first_game", "last_game", "first_opponent", "last_opponent"],
              {**BASE, "length": "Vitórias", "first_game": "Jogo inicial", "last_game": "Jogo final",
               "first_opponent": "Primeiro adversário", "last_opponent": "Último adversário"})
    campaigns = streak_campaigns(games)
    campaigns["last_result"] = campaigns.last_result.map({"W": "Vitórias", "L": "Derrotas"})
    table(campaigns, ["season", "phase", "longest_win", "longest_loss", "last_result", "last_length"],
          {**BASE, "longest_win": "Máx. V seguidas", "longest_loss": "Máx. D seguidas", "last_result": "Último tipo", "last_length": "Última sequência"})


def milestone_view(games):
    st.subheader("Marcos acumulados da carreira")
    st.caption("Toda a carreira registrada, independentemente dos filtros, incluindo registros explicitamente estimados. Campos vazios não são preenchidos; consulte a qualidade dos dados para separar as origens.")
    totals, history = career_milestones(games)
    for offset in range(0, len(totals), 3):
        cols = st.columns(3, gap="small", wrap=True)
        for col, row in zip(cols, totals.iloc[offset:offset+3].itertuples(index=False)):
            with col.container(border=True):
                st.metric(f"Total registrado: {row.indicator}", fmt(row.total, 0))
                if pd.notna(row.next):
                    st.progress(float(row.total / row.next), text=f"Próximo marco: {fmt(row.next, 0)} · faltam {fmt(row.remaining, 0)}")
                st.caption(f"Cobertura: {row.coverage}/{row.games} jogos")
    if not history.empty:
        with st.expander("Histórico de marcos alcançados", expanded=True):
            table(history, ["indicator", "mark", "accumulated", "season", "phase", "game", "opponent"],
                  {**BASE, "indicator": "Indicador", "mark": "Marco", "accumulated": "Acumulado no jogo"})


def evolution_view(games):
    st.subheader("Evolução entre temporadas")
    st.caption("Compara todas as temporadas na fase selecionada. Regular e playoffs são séries separadas; campanhas em andamento são parciais.")
    summary = evolution(games)
    if summary.empty:
        st.info("Não há campanhas registradas para a fase selecionada.")
        return
    options = {"points": "PPG", "rebounds": "RPG", "assists": "APG", "blocks": "BPG",
               "steals": "SPG", "fg_pct": "FG%", "impact": "Impacto médio", "win_rate": "Aproveitamento (%)"}
    key = st.selectbox("Indicador da evolução", list(options), format_func=options.get, key="records_evolution")
    summary["sample"] = summary["games"] if key == "win_rate" else summary[f"n_{key}"]
    chart_data = summary.dropna(subset=[key])
    if not chart_data.empty:
        chart = alt.Chart(chart_data).mark_bar(cornerRadiusEnd=4).encode(
            x=alt.X("season:N", title="Temporada", sort="ascending"),
            xOffset=alt.XOffset("phase:N", sort=PHASES),
            y=alt.Y(f"{key}:Q", title=options[key]),
            color=alt.Color("phase:N", scale=alt.Scale(domain=PHASES, range=[GOLD, PURPLE]), legend=alt.Legend(title=None, orient="bottom")),
            tooltip=[alt.Tooltip("season:N", title="Temporada"), alt.Tooltip("phase:N", title="Fase"),
                     alt.Tooltip(f"{key}:Q", title=options[key], format=".1f"), alt.Tooltip("sample:Q", title="Jogos com dados")]
        ).properties(height=250, title=options[key])
        render_chart(chart)
    else:
        st.info("Não há valores registrados para o indicador de evolução selecionado.")
    table(summary, ["season", "phase", "games", "wins", "losses", "win_rate", "points", "rebounds", "assists", "blocks", "steals", "fg_pct", "impact"],
          {**BASE, **options, "games": "Jogos", "wins": "Vitórias", "losses": "Derrotas"})
    st.caption("Médias ignoram ausências. FG% é ponderado pelos arremessos registrados, não pela média dos percentuais por jogo. A amostra é exibida ao passar o cursor sobre o gráfico.")
