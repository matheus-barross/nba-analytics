"""NBA Analytics — painel pessoal de carreira em Streamlit."""

import altair as alt
import pandas as pd
import streamlit as st

from career_core import (PHASES, load_career, team_summary, player_summary,
                         paired_summary, highlight_ranking, season_summary)
from career_ui import (GOLD, PURPLE, BLUE, GREEN, LABELS, BASE, fmt, metrics, table, timeline,
                       apply_style, hero_html, award_cards_html, best_game_html, render_html, render_chart)
from rivalry_core import rival_ranking
from rivalry_views import franchise_view, rival_history
from records_views import records_view
from game_source import MODES
from analysis_core import ORIGIN_FILTERS, filter_source
from analysis_views import trend_view, playoffs_comparison, rival_evolution, history_view
from version import VERSION


def overview(games, all_games):
    s = team_summary(games)
    metrics([("Jogos", s["games"]), ("Vitórias", s["wins"]), ("Derrotas", s["losses"]),
             ("Aproveitamento", fmt(s["win_rate"], suffix="%"))])
    metrics([("Pontos marcados / jogo", fmt(s["points_for"])), ("Pontos sofridos / jogo", fmt(s["points_against"])),
             ("Saldo médio", fmt(s["margin"]))])
    cumulative = games.assign(win_rate=games.result.eq("W").expanding().mean() * 100)
    left, right = st.columns([1.25, 1], gap="medium", wrap=True)
    with left:
        timeline(games, {"team_points": "Seu time", "opp_points": "Adversário"}, "Evolução dos placares", "Pontos", [GOLD, PURPLE])
    with right:
        timeline(cumulative, {"win_rate": "Aproveitamento"}, "Aproveitamento acumulado no recorte", "%", [GREEN])
    st.subheader("Histórico de partidas")
    table(games, ["season", "team", *[c for c in BASE if c != "season"]], {**BASE, "team": "Equipe"})
    st.subheader("Campanhas da carreira")
    st.caption("Todas as temporadas e fases registradas, independentemente do recorte acima.")
    summary = season_summary(all_games)
    table(summary, ["season", "phase", "games", "wins", "losses", "win_rate", "points_for", "points_against", "margin"],
          {**BASE, "games": "Jogos", "wins": "Vitórias", "losses": "Derrotas", "win_rate": "Aprov. (%)", "points_for": "PF/j", "points_against": "PS/j", "margin": "Saldo/j"})
    playoffs = all_games[all_games.phase.eq("Playoffs")]
    series = playoffs.groupby(["season", "round", "opponent"], sort=False, dropna=False).agg(
        jogos=("game", "size"), vitorias=("result", lambda s: int(s.eq("W").sum())), saldo=("margin", "mean")).reset_index()
    series["derrotas"] = series.jogos - series.vitorias
    st.subheader("Séries de playoffs")
    table(series, ["season", "round", "opponent", "jogos", "vitorias", "derrotas", "saldo"],
          {**BASE, "jogos": "Jogos", "vitorias": "Vitórias", "derrotas": "Derrotas", "saldo": "Saldo médio"})


def player_view(games):
    stats = player_summary(games)
    metrics([(label, fmt(stats[key], suffix="%" if key == "fg_pct" else ""))
             for key, label in [("points", "PPG"), ("rebounds", "RPG"), ("assists", "APG"), ("fg_pct", "FG%")]])
    metrics([(label, fmt(stats[key])) for key, label in [("blocks", "BPG"), ("steals", "SPG"), ("turnovers", "TO/j"), ("impact", "Impacto médio")]])
    trio = games[["player_points", "player_rebounds", "player_assists"]].dropna()
    quadruple = games[["player_points", "player_rebounds", "player_assists", "player_blocks"]].dropna()
    metrics([("Triple-double (PTS/REB/AST)", int(trio.ge(10).all(axis=1).sum())),
             ("Quadruple-double (PTS/REB/AST/BLK)", int(quadruple.ge(10).all(axis=1).sum()))])
    st.caption(f"Contagem com dados completos: {len(trio)} jogos para triple-double e {len(quadruple)} para quadruple-double. FG% = cestas convertidas / tentadas no recorte; médias desconsideram os campos vazios.")
    left, right = st.columns(2, gap="medium", wrap=True)
    with left:
        timeline(games, {"player_points": "Pontos"}, "Pontos por partida", "Pontos", [GOLD])
    with right:
        timeline(games, {"player_rebounds": "Rebotes", "player_assists": "Assistências"}, "Rebotes e assistências", "Por partida", [PURPLE, BLUE])
    timeline(games, {"player_impact": "Impacto"}, "Impacto individual registrado", "Impacto", [GOLD])
    trend_view(games)
    st.subheader("Estatísticas por jogo")
    g = games.assign(fg_pct=games.player_fgm.div(games.player_fga.where(games.player_fga.gt(0))) * 100)
    cols = ["season", "phase", "round", "game", "opponent", "mode", "origin"]
    labels = {**BASE, **{f"player_{k}": v for k, v in LABELS.items()}, "fg_pct": "FG%", "player_fgm": "FGM", "player_fga": "FGA"}
    table(g, cols + ["player_points", "player_rebounds", "player_assists", "player_fgm", "player_fga", "fg_pct", "player_blocks", "player_steals", "player_turnovers", "player_impact"], labels)
    incomplete = [f"{LABELS[k]}: {stats['coverage'][k]}/{len(games)}" for k in LABELS if stats["coverage"][k] < len(games)]
    if incomplete:
        st.caption("Cobertura parcial — " + " · ".join(incomplete))


def career_player_summary(all_games):
    st.subheader("Evolução entre temporadas")
    st.caption("Médias de todas as campanhas e fases registradas, sem os filtros de partida.")
    summary = season_summary(all_games)
    table(summary, ["season", "phase", "games", "points", "rebounds", "assists", "blocks", "fg_pct"],
          {**BASE, "games": "Jogos", "points": "PPG", "rebounds": "RPG", "assists": "APG", "blocks": "BPG", "fg_pct": "FG (%)"})


def season_goals(all_games):
    st.subheader("Metas pessoais · 2004–05")
    regular = all_games[all_games.season.eq("2004-05") & all_games.phase.eq("Temporada regular")]
    if regular.empty:
        return
    stats = player_summary(regular)
    targets = [("points", 40, ">="), ("rebounds", 14, ">="), ("assists", 13, ">="),
               ("fg_pct", 50, ">="), ("blocks", 7, ">="), ("turnovers", 3.8, "<="), ("steals", 0.3, ">=")]
    rows = []
    for stat, target, op in targets:
        value = stats[stat]
        if pd.isna(value):
            status = "Sem dados"
        else:
            hit = value >= target if op == ">=" else value <= target
            status = "Atingida" if hit else "Não atingida"
            if len(regular) < 82 or stats["coverage"][stat] < len(regular):
                status += " (parcial)"
        rows.append({"indicador": LABELS[stat], "meta": ("≥ " if op == ">=" else "≤ ") + fmt(target, 1, "%" if stat == "fg_pct" else ""),
                     "resultado": fmt(value, 1, "%" if stat == "fg_pct" else ""), "situacao": status})
    table(pd.DataFrame(rows), ["indicador", "meta", "resultado", "situacao"],
          {"indicador": "Indicador", "meta": "Meta", "resultado": "Média registrada", "situacao": "Situação"})
    st.caption("Metas da temporada regular de 2004-05, independentemente do filtro. A avaliação é parcial se houver jogos ou estatísticas ausentes. FG% de 50% é referência técnica; TO é um teto.")


def highlights(games, role):
    companion = role == "companion"
    rank = highlight_ranking(games, role) if companion else rival_ranking(games)
    name_col = f"{role}_name"
    if companion:
        st.subheader("MVPs entre os companheiros")
        st.caption("Score da planilha: impacto médio × √número de registros como destaque. Não é a quantidade total de partidas disputadas pelo atleta.")
    else:
        st.subheader("Destaques dos adversários")
        st.caption("Ranking dos jogadores escolhidos como destaque rival nos jogos registrados. Não representa o elenco adversário completo nem todas as partidas de cada jogador. Score combinado = impacto médio × √número de destaques.")
    if rank.empty:
        st.info("Nenhum destaque com nome registrado neste recorte.")
        return
    metrics([("Destaques registrados", int(games[name_col].notna().sum())),
             ("Jogadores distintos", len(rank)), ("Sem registro", int(games[name_col].isna().sum()))])
    if companion:
        top = rank.dropna(subset=["score"]).head(10)
        chart = alt.Chart(top).mark_bar(color=GOLD, cornerRadiusEnd=4).encode(
            x=alt.X("score:Q", title="Score MVP"), y=alt.Y("name:N", sort="-x", title=None),
            tooltip=[alt.Tooltip("name:N", title="Companheiro"), alt.Tooltip("score:Q", title="Score", format=".1f"), alt.Tooltip("games:Q", title="Destaques"), alt.Tooltip("impact:Q", title="Impacto médio", format=".1f")]).properties(height=max(170, min(10, len(top))*32))
        render_chart(chart)
    sort_options = {"Score MVP" if companion else "Score combinado": ("score", False), "Destaques": ("games", False), "Impacto médio": ("impact", False), "Pontos/jogo": ("points", False)}
    if not companion:
        sort_options.update({"Mais derrotas do meu time": ("losses", False), "Menor aproveitamento do meu time": ("team_win_rate", True),
                             "Menor vantagem de pontos (pareado)": ("points_delta", True), "Menor vantagem de impacto (pareado)": ("impact_delta", True)})
        c1, c2 = st.columns([2, 1])
        ranking_sort = c1.selectbox("Ordenar ranking", list(sort_options), key=f"{role}_ranking")
        minimum = c2.selectbox("Mínimo de destaques", [1, 2, 3, 4, 5, 8, 10], key="rival_min_matches")
    else:
        ranking_sort = st.selectbox("Ordenar ranking", list(sort_options), key=f"{role}_ranking")
        minimum = 1
    column, ascending = sort_options[ranking_sort]
    ranked = rank[rank.games.ge(minimum)].sort_values(column, ascending=ascending, na_position="last")
    rankcols = {"name": "Companheiro" if companion else "Rival", "games": "Destaques", "points": "PPG", "rebounds": "RPG", "assists": "APG", "fg_pct": "FG (%)", "impact": "Impacto médio", "impact_games": "Impactos registrados", "score": "Score"}
    if not companion:
        rankcols.update({"losses": "Derrotas do time", "team_win_rate": "Aprov. do time (%)", "player_ppg": "Seu PPG pareado",
                         "paired_rival_ppg": "PPG rival pareado", "points_delta": "Dif. PPG", "paired_points": "Jogos PPG", "impact_delta": "Dif. impacto", "paired_impact": "Jogos impacto"})
        st.caption("Vantagens pareadas: sua média menos a média do rival nos jogos em que ambos têm o indicador. Menor diferença significa menor vantagem sua, não necessariamente derrota. Confira a amostra antes de interpretar.")
    if ranked.empty:
        st.info("Nenhum rival alcançou o mínimo de destaques selecionado. Reduza o mínimo para exibir o ranking.")
    else:
        if not companion:
            top = ranked.dropna(subset=[column]).head(10)
            if not top.empty:
                chart = alt.Chart(top).mark_bar(color=PURPLE, cornerRadiusEnd=3).encode(
                    x=alt.X(f"{column}:Q", title=rankcols[column]),
                    y=alt.Y("name:N", sort=top.name.tolist(), title=None),
                    tooltip=[alt.Tooltip("name:N", title="Rival"), alt.Tooltip("games:Q", title="Destaques"),
                             alt.Tooltip(f"{column}:Q", title=rankcols[column], format=".1f")]
                ).properties(height=max(150, len(top) * 30), title=f"Rivais em destaque · {ranking_sort}")
                render_chart(chart)
        table(ranked, list(rankcols), rankcols)
    st.subheader("Comparação individual")
    ordered_names = ranked.name.tolist() + [n for n in rank.name.tolist() if n not in set(ranked.name)]
    chosen = st.selectbox("Escolher companheiro" if companion else "Escolher rival", ordered_names, key=f"{role}_choice")
    matches = games[games[name_col].eq(chosen)]
    s = team_summary(matches)
    metrics([("Jogos em comum (destaque)", len(matches)), ("Vitórias do time", s["wins"]), ("Derrotas do time", s["losses"])])
    comparison = paired_summary(matches, role)
    comparison["stat"] = comparison.stat.map(LABELS)
    comparison["difference"] = comparison.player - comparison.other
    table(comparison, ["stat", "player", "other", "difference", "games"],
          {"stat": "Indicador", "player": "Matheus", "other": chosen, "difference": "Diferença", "games": "Jogos comparáveis"})
    st.caption("Cada linha usa somente jogos em que ambos possuem aquela estatística. FG% ponderado; diferença de FG% em pontos percentuais e de TO sem inversão de sinal.")
    timeline(matches, {"player_points": "Matheus", f"{role}_points": chosen}, "Pontos nos jogos em comum", "Pontos", [GOLD, PURPLE])
    cols = ["season", "phase", "game", "opponent", "venue", "team_points", "opp_points", "player_points", f"{role}_points", "player_impact", f"{role}_impact"]
    table(matches, cols, {**BASE, "player_points": "Matheus (pts)", f"{role}_points": f"{chosen} (pts)", "player_impact": "Matheus (impacto)", f"{role}_impact": f"{chosen} (impacto)"})
    if not companion:
        rival_history(matches, chosen)


def trophy_room(games, awards):
    st.caption("Legado de toda a carreira, independente dos filtros de partidas. Prêmios são atualizados separadamente dos jogos e somente após confirmação.")
    earned = awards[awards.status.eq("Conquistado")]
    with st.container(key="trophy_gallery"):
        metrics([(label, int(earned.award.eq(award).sum())) for award, label in [
            ("Campeão da NBA", "Títulos NBA"), ("MVP", "MVPs"), ("DPOY", "DPOYs"), ("MVP das Finais", "Finals MVP"), ("ROY", "ROY")]],
            icons={"Títulos NBA": ":material/emoji_events:", "MVPs": ":material/star:", "DPOYs": ":material/shield:", "Finals MVP": ":material/workspace_premium:", "ROY": ":material/military_tech:"})
    st.subheader("Conquistas por temporada")
    for season in sorted(awards.season.unique(), reverse=True):
        with st.expander(season, expanded=True):
            rows = awards[awards.season.eq(season)]
            render_html(award_cards_html(rows))
    with st.expander("Tabela completa de conquistas"):
        table(awards.sort_values("season", ascending=False, kind="stable"), ["season", "award", "category", "status", "context"],
              {**BASE, "award": "Conquista", "category": "Tipo", "status": "Situação", "context": "Contexto"})
    st.subheader("Companheiro MVP por temporada")
    champions = []
    for season, group in games.groupby("season"):
        rank = highlight_ranking(group, "companion").dropna(subset=["score"])
        if not rank.empty:
            champions.append({"season": season, **rank.iloc[0].to_dict()})
    if champions:
        table(pd.DataFrame(champions), ["season", "name", "games", "points", "rebounds", "assists", "fg_pct", "score"],
              {**BASE, "name": "Companheiro MVP", "games": "Destaques", "points": "PPG", "rebounds": "RPG", "assists": "APG", "fg_pct": "FG (%)", "score": "Score MVP"})
        st.caption("Líder por score entre os companheiros destacados em cada temporada, incluindo playoffs registrados. Campanhas em andamento têm classificação provisória.")
    st.subheader("Recordes individuais")
    st.caption("Resumo do histórico completo, inclusive jogos estimados. Na aba Recordes, consulte as marcas sem estimativas e a origem de cada jogo.")
    recs = []
    for key in ["points", "rebounds", "assists", "blocks", "steals", "impact"]:
        known = games.dropna(subset=[f"player_{key}"])
        if known.empty:
            continue
        value = known[f"player_{key}"].max()
        for _, row in known[known[f"player_{key}"].eq(value)].iterrows():
            recs.append({"indicador": LABELS[key], "valor": value, "season": row.season, "phase": row.phase, "game": row.game, "opponent": row.opponent, "origin": row.origin})
    if recs:
        table(pd.DataFrame(recs), ["indicador", "valor", "season", "phase", "game", "opponent", "origin"], {**BASE, "indicador": "Recorde", "valor": "Marca"})
    else:
        st.info("Nenhum recorde individual disponível; ainda não há estatísticas registradas.")
    best = games.dropna(subset=["player_impact"]).sort_values("player_impact", ascending=False)
    if not best.empty:
        row = best.iloc[0]
        st.subheader("Maior atuação registrada")
        render_html(best_game_html(row))
        metrics([("Impacto", fmt(row.player_impact)), ("Pontos", fmt(row.player_points, 0)), ("Rebotes", fmt(row.player_rebounds, 0)), ("Assistências", fmt(row.player_assists, 0))])
    for phase in PHASES:
        st.subheader(f"Top 5 por impacto — {phase}")
        cols = ["season", "game", "round", "opponent", "player_points", "player_rebounds", "player_assists", "player_blocks", "player_impact"]
        table(best[best.phase.eq(phase)].head(5), cols, {**BASE, **{f"player_{k}": v for k, v in LABELS.items()}})
    st.caption("Recordes calculados diretamente dos campos numéricos do histórico; não incluem partidas de eventos que não estejam registradas no histórico.")


def render_dashboard(games, awards):
    seasons = sorted(games.season.unique(), reverse=True)
    latest = games[games.season.eq(seasons[0])]
    last = latest.iloc[-1]
    render_html(hero_html(last))
    with st.container(border=True, key="career_filters"):
        c1, c2, c3, c4 = st.columns([1, 1, 1.5, 1], gap="small", wrap=True)
        season = c1.selectbox("Temporada", seasons + ["Todas"], key="filter_season")
        phase = c2.selectbox("Fase", ["Todas"] + PHASES, key="filter_phase")
        opponent = c3.selectbox("Adversário", ["Todos"] + sorted(games.opponent.unique()), key="filter_opponent")
        venue = c4.selectbox("Mando", ["Todos", "Casa", "Fora", "Não informado"], key="filter_venue")
        c5, c6 = st.columns(2, gap="small", wrap=True)
        mode = c5.selectbox("Modalidade", ["Todas"] + MODES, key="filter_mode")
        origin = c6.selectbox("Origem do registro", ORIGIN_FILTERS, key="filter_origin")
    chosen = games if season == "Todas" else games[games.season.eq(season)]
    if phase != "Todas":
        chosen = chosen[chosen.phase.eq(phase)]
    quality_scope = chosen
    chosen = filter_source(chosen, mode, origin)
    historical = filter_source(games, mode, origin)
    if venue != "Todos":
        chosen = chosen[chosen.venue.eq(venue)]
    franchise_scope = chosen
    if opponent != "Todos":
        chosen = chosen[chosen.opponent.eq(opponent)]
    st.caption(f"{len(chosen)} partidas no recorte · {len(games)} partidas na carreira")
    if chosen.origin.eq("Estimado").any():
        st.caption(f"{int(chosen.origin.eq('Estimado').sum())} jogos estimados neste recorte. Use Origem do registro para excluí-los.")
    tabs = st.tabs(["Desempenho coletivo", "Meu jogador", "Rivais", "Franquias", "Companheiros", "Sala de troféus", "Recordes", "Histórico e dados"])
    for tab, view in zip([tabs[0], tabs[1], tabs[2], tabs[4]], [lambda: overview(chosen, games), lambda: player_view(chosen), lambda: highlights(chosen, "rival"), lambda: highlights(chosen, "companion")]):
        with tab:
            if chosen.empty:
                st.info("Nenhuma partida corresponde aos filtros. Altere o recorte para ver os dados.")
            else:
                view()
    with tabs[1]:
        career_player_summary(games)
        season_goals(games)
    with tabs[2]:
        rival_evolution(historical)
    with tabs[3]:
        franchise_view(franchise_scope, opponent)
        playoffs_comparison(historical)
    with tabs[5]:
        trophy_room(games, awards)
    with tabs[6]:
        records_view(games)
    with tabs[7]:
        history_view(games, awards, quality_scope)
    st.divider()
    st.caption(f"NBA Analytics V{VERSION} · Snapshot da planilha de carreira · Somente leitura")


def main():
    st.set_page_config(page_title="NBA Analytics | Carreira", page_icon="🏀", layout="wide", initial_sidebar_state="collapsed")
    apply_style()
    try:
        games, awards = load_career()
    except (OSError, ValueError):
        st.title("NBA Analytics")
        st.error("Não foi possível carregar ou validar os arquivos de carreira. Confira o diagnóstico local antes de publicar novamente.")
        st.caption(f"V{VERSION} · Nenhum dado foi modificado.")
        return
    if games.empty:
        st.title("NBA Analytics")
        st.info("Ainda não há partidas registradas. Atualize o histórico pelo importador local.")
        st.caption(f"V{VERSION} · Somente leitura")
        return
    with st.container(key="career_root"):
        render_dashboard(games, awards)


if __name__ == "__main__":
    main()
