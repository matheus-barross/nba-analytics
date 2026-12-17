"""NBA Analytics — painel pessoal de carreira em Streamlit."""

import altair as alt
import pandas as pd
import streamlit as st

from career_core import (PHASES, load_career, team_summary, player_summary,
                         paired_summary, highlight_ranking, season_summary)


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


def overview(games, all_games):
    s = team_summary(games)
    metrics([("Jogos", s["games"]), ("Vitórias", s["wins"]), ("Derrotas", s["losses"]),
             ("Aproveitamento", fmt(s["win_rate"], suffix="%"))])
    metrics([("Pontos marcados / jogo", fmt(s["points_for"])), ("Pontos sofridos / jogo", fmt(s["points_against"])),
             ("Saldo médio", fmt(s["margin"]))])
    timeline(games, {"team_points": "Seu time", "opp_points": "Adversário"}, "Evolução dos placares", "Pontos", [GOLD, PURPLE])
    cumulative = games.assign(win_rate=games.result.eq("W").expanding().mean() * 100)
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
    timeline(games, {"player_points": "Pontos"}, "Pontos por partida", "Pontos", [GOLD])
    timeline(games, {"player_rebounds": "Rebotes", "player_assists": "Assistências"}, "Rebotes e assistências", "Por partida", [PURPLE, BLUE])
    timeline(games, {"player_impact": "Impacto"}, "Impacto individual registrado", "Impacto", [GOLD])
    st.subheader("Estatísticas por jogo")
    g = games.assign(fg_pct=games.player_fgm.div(games.player_fga.where(games.player_fga.gt(0))) * 100)
    cols = ["season", "phase", "round", "game", "opponent"]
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
        hit = value >= target if op == ">=" else value <= target
        rows.append({"indicador": LABELS[stat], "meta": ("≥ " if op == ">=" else "≤ ") + fmt(target, 1, "%" if stat == "fg_pct" else ""),
                     "resultado": fmt(value, 1, "%" if stat == "fg_pct" else ""), "situacao": "Atingida" if hit else "Não atingida"})
    table(pd.DataFrame(rows), ["indicador", "meta", "resultado", "situacao"],
          {"indicador": "Indicador", "meta": "Meta", "resultado": "Média final", "situacao": "Situação"})
    st.caption("Metas da temporada regular completa, independentemente do filtro. FG% de 50% é referência técnica; TO é um teto.")


def highlights(games, role):
    companion = role == "companion"
    rank = highlight_ranking(games, role)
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
        st.altair_chart(chart, width="stretch")
    sort_options = {"Score MVP" if companion else "Score combinado": "score", "Destaques": "games", "Impacto médio": "impact", "Pontos/jogo": "points"}
    ranking_sort = st.selectbox("Ordenar ranking", list(sort_options), key=f"{role}_ranking")
    ranked = rank.sort_values(sort_options[ranking_sort], ascending=False, na_position="last")
    rankcols = {"name": "Companheiro" if companion else "Rival", "games": "Destaques", "points": "PPG", "rebounds": "RPG", "assists": "APG", "fg_pct": "FG (%)", "impact": "Impacto médio", "impact_games": "Impactos registrados", "score": "Score"}
    table(ranked, list(rankcols), rankcols)
    st.subheader("Comparação individual")
    chosen = st.selectbox("Escolher companheiro" if companion else "Escolher rival", ranked.name.tolist(), key=f"{role}_choice")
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


def trophy_room(games, awards):
    st.caption("Legado de toda a carreira, independente dos filtros de partidas. Prêmios são atualizados separadamente dos jogos e somente após confirmação.")
    earned = awards[awards.status.eq("Conquistado")]
    metrics([(label, int(earned.award.eq(award).sum())) for award, label in [
        ("Campeão da NBA", "Títulos NBA"), ("MVP", "MVPs"), ("DPOY", "DPOYs"), ("MVP das Finais", "Finals MVP"), ("ROY", "ROY")]])
    st.subheader("Conquistas por temporada")
    for season in sorted(awards.season.unique(), reverse=True):
        with st.expander(season, expanded=True):
            rows = awards[awards.season.eq(season)]
            table(rows, ["award", "category", "status", "context"], {"award": "Conquista", "category": "Tipo", "status": "Situação", "context": "Contexto"})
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
    recs = []
    for key in ["points", "rebounds", "assists", "blocks", "steals", "impact"]:
        known = games.dropna(subset=[f"player_{key}"])
        if known.empty:
            continue
        value = known[f"player_{key}"].max()
        for _, row in known[known[f"player_{key}"].eq(value)].iterrows():
            recs.append({"indicador": LABELS[key], "valor": value, "season": row.season, "phase": row.phase, "game": row.game, "opponent": row.opponent})
    table(pd.DataFrame(recs), ["indicador", "valor", "season", "phase", "game", "opponent"], {**BASE, "indicador": "Recorde", "valor": "Marca"})
    best = games.dropna(subset=["player_impact"]).sort_values("player_impact", ascending=False)
    if not best.empty:
        row = best.iloc[0]
        st.subheader("Maior atuação registrada")
        st.write(f"**{row.opponent} · {row.season} · {row.phase} · Jogo {row.game}**")
        metrics([("Impacto", fmt(row.player_impact)), ("Pontos", fmt(row.player_points, 0)), ("Rebotes", fmt(row.player_rebounds, 0)), ("Assistências", fmt(row.player_assists, 0))])
    for phase in PHASES:
        st.subheader(f"Top 5 por impacto — {phase}")
        cols = ["season", "game", "round", "opponent", "player_points", "player_rebounds", "player_assists", "player_blocks", "player_impact"]
        table(best[best.phase.eq(phase)].head(5), cols, {**BASE, **{f"player_{k}": v for k, v in LABELS.items()}})
    st.caption("Recordes calculados diretamente dos campos numéricos do histórico; não incluem partidas de eventos que não estejam registradas no histórico.")


def main():
    st.set_page_config(page_title="NBA Analytics | Carreira", page_icon="🏀", layout="wide")
    st.title("NBA Analytics")
    games, awards = load_career()
    seasons = sorted(games.season.unique(), reverse=True)
    latest = games[games.season.eq(seasons[0])]
    last = latest.iloc[-1]
    st.caption(f"MATHEUS BARROS · {last.team.upper()} · MYCAREER ERAS")
    c1, c2, c3, c4 = st.columns([1, 1, 1.5, 1])
    season = c1.selectbox("Temporada", seasons + ["Todas"], key="filter_season")
    chosen = games if season == "Todas" else games[games.season.eq(season)]
    phase = c2.selectbox("Fase", ["Todas"] + PHASES, key="filter_phase")
    if phase != "Todas":
        chosen = chosen[chosen.phase.eq(phase)]
    opponent = c3.selectbox("Adversário", ["Todos"] + sorted(games.opponent.unique()), key="filter_opponent")
    venue = c4.selectbox("Mando", ["Todos", "Casa", "Fora", "Não informado"], key="filter_venue")
    if opponent != "Todos":
        chosen = chosen[chosen.opponent.eq(opponent)]
    if venue != "Todos":
        chosen = chosen[chosen.venue.eq(venue)]
    st.caption(f"{len(chosen)} partidas no recorte · Último registro da carreira: {last.season} · {last.phase} #{last.game} vs {last.opponent}")
    tabs = st.tabs(["Desempenho coletivo", "Meu jogador", "Rivais", "Companheiros", "Sala de troféus"])
    for tab, view in zip(tabs[:4], [lambda: overview(chosen, games), lambda: player_view(chosen), lambda: highlights(chosen, "rival"), lambda: highlights(chosen, "companion")]):
        with tab:
            if chosen.empty:
                st.info("Nenhuma partida corresponde aos filtros. Altere o recorte para ver os dados.")
            else:
                view()
    with tabs[1]:
        career_player_summary(games)
        season_goals(games)
    with tabs[4]:
        trophy_room(games, awards)
    st.divider()
    st.caption("V0.6 · Snapshot da planilha de carreira · Somente leitura · Sem API ou IA integrada")


if __name__ == "__main__":
    main()
