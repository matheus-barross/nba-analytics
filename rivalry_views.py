"""Visualizações dos confrontos históricos sem estimar dados ausentes."""

import altair as alt
import pandas as pd
import streamlit as st

from career_core import team_summary, player_summary
from career_ui import GOLD, PURPLE, RED, GREEN, BASE, LABELS, fmt, metrics, table
from rivalry_core import franchise_ranking, franchise_splits, recorded_streak, performance_vs_others, rival_splits


SUMMARY_LABELS = {**BASE, "opponent": "Franquia", "games": "Jogos", "wins": "Vitórias", "losses": "Derrotas",
                  "win_rate": "Aproveitamento (%)", "points_for": "PF/j", "points_against": "PS/j", "margin": "Saldo médio",
                  "player_points": "PPG", "player_rebounds": "RPG", "player_assists": "APG", "player_blocks": "BPG",
                  "player_fg_pct": "FG (%)", "player_impact": "Impacto médio", "rival_recorded": "Destaques rivais", "venue_known": "Mando conhecido"}
SUMMARY_COLS = ["games", "wins", "losses", "win_rate", "points_for", "points_against", "margin", "player_points", "player_fg_pct", "player_impact"]


def margin_chart(matches):
    data = matches.reset_index(drop=True).copy()
    data["ordem"] = data.index + 1
    colors = alt.Scale(domain=["W", "L"], range=[GREEN, RED])
    chart = alt.Chart(data).mark_bar(cornerRadiusEnd=3).encode(
        x=alt.X("ordem:O", title="Confronto no recorte", sort="ascending", axis=alt.Axis(labelAngle=0)),
        y=alt.Y("margin:Q", title="Saldo de pontos"),
        color=alt.Color("result:N", scale=colors, legend=alt.Legend(title="Resultado", orient="bottom")),
        tooltip=[alt.Tooltip("match:N", title="Partida"), alt.Tooltip("venue:N", title="Mando"),
                 alt.Tooltip("team_points:Q", title="Seu time"), alt.Tooltip("opp_points:Q", title="Adversário"),
                 alt.Tooltip("margin:Q", title="Saldo"), alt.Tooltip("player_points:Q", title="Seus pontos")],
    ).properties(height=240, title="Saldo em cada confronto")
    st.altair_chart(chart, width="stretch")


def franchise_view(scope, global_opponent):
    st.subheader("Histórico contra franquias")
    st.caption("Ranking de todos os adversários no recorte de temporada, fase e mando. O filtro global de adversário seleciona apenas o perfil abaixo, preservando a base de comparação. Nomes das franquias conforme o save.")
    if scope.empty:
        st.info("Nenhum confronto corresponde aos filtros de temporada, fase e mando.")
        return
    rank = franchise_ranking(scope)
    known = scope.venue.isin(["Casa", "Fora"]).sum()
    metrics([("Franquias enfrentadas", len(rank)), ("Partidas no recorte", len(scope)),
             ("Franquias com derrotas", int(rank.losses.gt(0).sum())), ("Mandos conhecidos", f"{known}/{len(scope)}")])
    c1, c2 = st.columns([2, 1])
    order_options = {"Menor saldo médio": ("margin", True), "Menor aproveitamento": ("win_rate", True),
                     "Mais derrotas": ("losses", False), "Mais confrontos": ("games", False),
                     "Menor média de pontos pessoais": ("player_points", True), "Maior impacto pessoal": ("player_impact", False)}
    order = c1.selectbox("Ordenar franquias por", list(order_options), key="franchise_order")
    minimum = c2.selectbox("Mínimo de jogos no ranking", [1, 2, 3, 4, 5, 8, 10], index=0, key="franchise_min")
    column, ascending = order_options[order]
    sort_cols = [column, "games", "opponent"] if column != "games" else ["games", "opponent"]
    sort_order = [ascending, False, True] if column != "games" else [False, True]
    ranked = rank[rank.games.ge(minimum)].sort_values(sort_cols, ascending=sort_order, na_position="last")
    if ranked.empty:
        st.info("Nenhuma franquia alcançou o mínimo selecionado. Reduza a quantidade para comparar.")
    else:
        top = ranked.dropna(subset=[column]).head(10)
        if not top.empty:
            chart = alt.Chart(top).mark_bar(color=GOLD, cornerRadiusEnd=3).encode(
                x=alt.X(f"{column}:Q", title=SUMMARY_LABELS[column]),
                y=alt.Y("opponent:N", sort=top.opponent.tolist(), title=None),
                tooltip=[alt.Tooltip("opponent:N", title="Franquia"), alt.Tooltip("games:Q", title="Jogos"),
                         alt.Tooltip("wins:Q", title="Vitórias"), alt.Tooltip("losses:Q", title="Derrotas"),
                         alt.Tooltip(f"{column}:Q", title=SUMMARY_LABELS[column], format=".1f")],
            ).properties(height=max(160, len(top) * 30), title=f"Até 10 franquias · {order}")
            st.altair_chart(chart, width="stretch")
        table(ranked, ["opponent", *SUMMARY_COLS, "rival_recorded"], SUMMARY_LABELS)
    st.caption("Dificuldade = indicador escolhido, não uma classificação absoluta. Poucos jogos podem distorcer médias e aproveitamento; use o mínimo de jogos para controlar a amostra.")
    if scope.season.nunique() > 1:
        with st.expander("Mapa histórico de campanhas por franquia e temporada", expanded=False):
            history = franchise_splits(scope, ["opponent", "season"])
            history["record"] = history.wins.astype(str) + "–" + history.losses.astype(str)
            grid = alt.Chart(history).encode(
                x=alt.X("season:N", title="Temporada", sort="ascending", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("opponent:N", title=None, sort=rank.opponent.tolist()),
                tooltip=[alt.Tooltip("opponent:N", title="Franquia"), alt.Tooltip("season:N", title="Temporada"),
                         alt.Tooltip("record:N", title="V–D"), alt.Tooltip("games:Q", title="Jogos"),
                         alt.Tooltip("win_rate:Q", title="Aproveitamento (%)", format=".1f")])
            rect = grid.mark_rect(stroke="#4B4B55", strokeWidth=0.5).encode(
                color=alt.Color("win_rate:Q", title="Aprov. (%)", scale=alt.Scale(domain=[0, 100], range=["#4C1D95", GOLD]), legend=alt.Legend(orient="bottom")))
            labels = grid.mark_text(fontWeight="bold", fontSize=11).encode(text="record:N", color=alt.condition("datum.win_rate >= 55", alt.value("#211735"), alt.value("#FFFFFF")))
            st.altair_chart((rect + labels).properties(height=max(100, len(rank) * 22)), width="stretch")
            st.caption("V–D em cada célula; espaços vazios significam que não há confrontos registrados. O mapa considera todas as franquias do recorte, inclusive abaixo do mínimo do ranking.")
    with st.expander("Desempenho por mando no recorte"):
        all_venues = franchise_splits(scope, ["venue"])
        all_venues["order"] = all_venues.venue.map({"Casa": 0, "Fora": 1, "Não informado": 2})
        table(all_venues.sort_values("order"), ["venue", *SUMMARY_COLS], SUMMARY_LABELS)
        st.caption("Mandos desconhecidos permanecem separados; não são atribuídos a casa ou fora.")
    st.divider()
    st.subheader("Perfil da franquia")
    if global_opponent == "Todos":
        ordered = ranked.opponent.tolist() + [name for name in rank.opponent if name not in set(ranked.opponent)]
        name = st.selectbox("Franquia para analisar", ordered, key="franchise_choice")
    else:
        name = global_opponent
    matches = scope[scope.opponent.eq(name)]
    if matches.empty:
        st.info(f"Não há partidas contra {name} neste recorte.")
        return
    st.markdown(f"#### {name}")
    s = team_summary(matches)
    p = player_summary(matches)
    metrics([("Confrontos", s["games"]), ("Campanha (V–D)", f"{s['wins']}–{s['losses']}"),
             ("Aproveitamento", fmt(s["win_rate"], suffix="%")), ("Saldo médio", fmt(s["margin"]))])
    metrics([("PPG", fmt(p["points"])), ("RPG", fmt(p["rebounds"])), ("APG", fmt(p["assists"])),
             ("FG%", fmt(p["fg_pct"], suffix="%")), ("Impacto", fmt(p["impact"]))])
    streak = recorded_streak(matches)
    metrics([("Última sequência", f"{streak['last_length']} {('V' if streak['last_result'] == 'W' else 'D')}"),
             ("Maior série de vitórias", streak["longest_win"]), ("Maior série de derrotas", streak["longest_loss"])])
    st.caption("Sequências entre os confrontos registrados contra a franquia, não a sequência geral de jogos da temporada.")
    margin_chart(matches)
    st.markdown("**Seu desempenho contra essa franquia vs. demais adversários**")
    comp = performance_vs_others(scope, name)
    comp["stat"] = comp.stat.map({"win_rate": "Aproveitamento (%)", "points_for": "Pontos do time / jogo", "points_against": "Pontos sofridos / jogo", "margin": "Saldo médio", **{f"player_{s}": f"Seu {label}" for s, label in LABELS.items()}})
    table(comp, ["stat", "selected", "others", "delta", "selected_games", "other_games"],
          {"stat": "Indicador", "selected": "Contra a franquia", "others": "Contra as demais", "delta": "Diferença", "selected_games": "Jogos comparáveis (franquia)", "other_games": "Jogos comparáveis (demais)"})
    if comp.other_games.max() == 0:
        st.caption("Não há outras franquias no recorte para formar a comparação.")
    st.caption("Base: mesmos filtros de temporada, fase e mando; FG% ponderado pelos arremessos. Diferenças percentuais em p.p.; médias apenas de registros conhecidos.")
    st.markdown("**Casa, fora e mando desconhecido**")
    venue = franchise_splits(matches, ["venue"])
    venue["order"] = venue.venue.map({"Casa": 0, "Fora": 1, "Não informado": 2})
    table(venue.sort_values("order"), ["venue", *SUMMARY_COLS], SUMMARY_LABELS)
    missing = int(matches.venue.eq("Não informado").sum())
    if missing:
        st.caption(f"{missing} de {len(matches)} jogos sem mando confirmado; não entram nas médias de casa ou fora.")
    st.markdown("**Campanhas por temporada e fase**")
    split = franchise_splits(matches, ["season", "phase"])
    table(split, ["season", "phase", *SUMMARY_COLS], SUMMARY_LABELS)
    playoff = matches[matches.phase.eq("Playoffs")]
    if not playoff.empty:
        st.markdown("**Séries de playoffs registradas**")
        series = franchise_splits(playoff, ["season", "round"])
        table(series, ["season", "round", *SUMMARY_COLS], SUMMARY_LABELS)
        st.caption("Placar das séries considerando apenas os jogos incluídos no recorte; um filtro de mando pode mostrar uma série parcial.")
    st.markdown("**Rivais em destaque nesses confrontos**")
    rivals = matches.dropna(subset=["rival_name"]).groupby("rival_name").agg(
        games=("game", "size"), ppg=("rival_points", "mean"), impact=("rival_impact", "mean")).reset_index().sort_values(["games", "rival_name"], ascending=[False, True])
    if rivals.empty:
        st.info("Nenhum rival individual registrado contra esta franquia no recorte.")
    else:
        table(rivals, ["rival_name", "games", "ppg", "impact"], {"rival_name": "Jogador", "games": "Destaques", "ppg": "PPG rival", "impact": "Impacto rival"})
    st.caption(f"Cobertura individual: {matches.rival_name.notna().sum()} de {len(matches)} confrontos com destaque adversário registrado.")
    with st.expander("Todas as partidas contra a franquia"):
        table(matches, ["season", "phase", "round", "game", "venue", "result", "team_points", "opp_points", "margin", "player_points", "rival_name", "rival_points"],
              {**BASE, "player_points": "Seus pontos", "rival_name": "Rival destaque", "rival_points": "Pontos rival"})


def rival_history(matches, name):
    st.subheader("Histórico da rivalidade por temporada")
    st.caption("Amostra somente dos jogos em que este atleta foi registrado como destaque adversário. O time do rival é a franquia enfrentada naquele jogo.")
    split = rival_splits(matches, ["season", "phase", "opponent"])
    if split.empty:
        return
    split["context"] = split.season + " · " + split.phase + " · " + split.opponent
    chart_data = split[split.n_points.gt(0)].copy()
    if not chart_data.empty:
        # Dados em formato longo: os nomes são valores, nunca expressões Vega.
        chart_data = pd.concat([chart_data.assign(athlete="Matheus", PPG=chart_data.player_points),
                                chart_data.assign(athlete=f"Rival: {name}", PPG=chart_data.rival_points)], ignore_index=True)
        base = alt.Chart(chart_data)
        chart = base.mark_bar(cornerRadiusEnd=3).encode(
            y=alt.Y("context:N", sort=split.context.tolist(), title=None),
            yOffset=alt.YOffset("athlete:N", sort=["Matheus", f"Rival: {name}"]),
            x=alt.X("PPG:Q", title="Pontos por jogo (amostra pareada)"),
            color=alt.Color("athlete:N", scale=alt.Scale(domain=["Matheus", f"Rival: {name}"], range=[GOLD, PURPLE]), legend=alt.Legend(title=None, orient="bottom")),
            tooltip=[alt.Tooltip("context:N", title="Contexto"), alt.Tooltip("athlete:N", title="Jogador"), alt.Tooltip("PPG:Q", format=".1f"), alt.Tooltip("n_points:Q", title="Jogos comparáveis")]
        ).properties(height=max(140, int(split.n_points.gt(0).sum()) * 68), title="Pontos nos duelos por temporada e fase")
        st.altair_chart(chart, width="stretch")
    labels = {**SUMMARY_LABELS, "games": "Destaques", "player_points": "Seu PPG", "rival_points": "PPG rival", "delta_points": "Dif. PPG", "n_points": "Jogos PPG",
              "player_fg_pct": "Seu FG (%)", "rival_fg_pct": "FG rival (%)", "n_fg_pct": "Jogos FG", "player_impact": "Seu impacto", "rival_impact": "Impacto rival", "n_impact": "Jogos impacto"}
    fields = ["games", "wins", "losses", "player_points", "rival_points", "delta_points", "n_points", "player_fg_pct", "rival_fg_pct", "n_fg_pct", "player_impact", "rival_impact", "n_impact"]
    table(split, ["season", "phase", "opponent", *fields], labels)
    with st.expander("Mando de quadra nos duelos registrados"):
        by_venue = rival_splits(matches, ["venue"])
        table(by_venue, ["venue", *fields], labels)
    known = matches.dropna(subset=["rival_impact"])
    if not known.empty:
        most = known.sort_values("rival_impact", ascending=False, kind="stable").iloc[0]
        st.markdown(f"**Maior impacto registrado de {name}: {fmt(most.rival_impact)}** · {most['match']} · {most.opponent} · {most.team_points}–{most.opp_points} ({most.result})")
