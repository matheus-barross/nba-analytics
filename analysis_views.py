"""Componentes analíticos da V1.1. Mantêm a demonstração somente leitura."""

import altair as alt
import pandas as pd
import streamlit as st
from career_core import PHASES, STATS
from career_ui import BASE, GOLD, PURPLE, BLUE, fmt, metrics, table, render_chart, LABELS
from game_source import UNKNOWN
from rivalry_core import rival_splits
from analysis_core import (TREND_METRICS, rolling_trends, series_summary, coverage_detail, coverage_summary,
                           load_scouts, scout_outcomes, load_events, timeline_events)


def trend_view(games):
    st.subheader("Tendências de 5 e 10 jogos")
    st.caption("Últimas 5/10 partidas do recorte: reinício por temporada e fase; lacunas de estatística não viram zero. FG% ponderado pelas tentativas da janela.")
    metric = st.selectbox("Indicador de tendência", list(TREND_METRICS), format_func=TREND_METRICS.get, key="trend_metric")
    data = rolling_trends(games, metric)
    if not data[["ma5", "ma10"]].notna().any().any():
        st.info("Ainda não há cinco partidas com dados suficientes na mesma campanha e fase do recorte.")
        return
    data["order"] = range(1, len(data) + 1)
    data = data.rename(columns={"ma5": "Média de 5 jogos", "ma10": "Média de 10 jogos"})
    cols = ["Média de 5 jogos", "Média de 10 jogos"]
    chart = alt.Chart(data).transform_fold(cols, as_=["Série", "Valor"]).mark_line(point=alt.OverlayMarkDef(size=28), strokeWidth=2).encode(
        x=alt.X("order:Q", title="Partida no recorte", axis=alt.Axis(tickMinStep=1)),
        y=alt.Y("Valor:Q", title=TREND_METRICS[metric], axis=alt.Axis(format=".1f")),
        color=alt.Color("Série:N", scale=alt.Scale(domain=cols, range=[GOLD, PURPLE]), legend=alt.Legend(title=None, orient="bottom")),
        detail="campaign:N", tooltip=[alt.Tooltip("match:N", title="Partida"), "Série:N", alt.Tooltip("Valor:Q", format=".1f")]
    ).properties(height=265, title=TREND_METRICS[metric])
    render_chart(chart)
    with st.expander("Dados das médias móveis"):
        table(data, ["season", "phase", "game", "opponent", "raw", *cols], {**BASE, "raw": TREND_METRICS[metric]})


def playoffs_comparison(games):
    st.subheader("Comparação histórica de séries de playoffs")
    st.caption("Todas as temporadas, respeitando os filtros gerais de modalidade e origem. Jogos registrados podem representar séries parciais.")
    summary = series_summary(games)
    if summary.empty:
        st.info("Não há séries de playoffs neste universo de dados.")
        return
    counts = summary.groupby("opponent").size().sort_values(ascending=False, kind="stable")
    name = st.selectbox("Adversário das séries", counts.index.tolist(), key="series_opponent")
    selected = summary[summary.opponent.eq(name)]
    fields = {"series": "Série", "games": "Jogos", "wins": "Vitórias", "losses": "Derrotas", "margin": "Saldo/j", "points_for": "PF/j", "points_against": "PS/j", "ppg": "Seu PPG", "rpg": "RPG", "apg": "APG", "fg_pct": "FG%", "impact": "Impacto", "estimated": "Jogos estimados"}
    table(selected, list(fields), fields)
    if len(selected) < 2:
        st.info("Há somente uma série registrada contra essa franquia neste universo. A comparação ficará disponível quando houver outra.")
        return
    options = {"ppg": "Seu PPG", "margin": "Saldo médio", "rpg": "RPG", "apg": "APG", "fg_pct": "FG%", "impact": "Impacto médio", "win_rate": "Aproveitamento (%)"}
    key = st.selectbox("Indicador das séries", list(options), format_func=options.get, key="series_metric")
    known = selected.dropna(subset=[key])
    if not known.empty:
        chart = alt.Chart(known).mark_bar(color=GOLD, cornerRadiusEnd=4).encode(
            y=alt.Y("series:N", title=None, sort=selected.series.tolist()), x=alt.X(f"{key}:Q", title=options[key]),
            tooltip=[alt.Tooltip("series:N", title="Série"), alt.Tooltip("games:Q", title="Jogos"), alt.Tooltip(f"{key}:Q", title=options[key], format=".1f")]
        ).properties(height=max(160, len(known)*48), title=f"{name} · {options[key]}")
        render_chart(chart)


def rival_evolution(games):
    st.subheader("Evolução histórica da rivalidade individual")
    st.caption("Todas as temporadas, respeitando modalidade e origem. Amostra apenas dos jogos em que o atleta foi registrado como destaque rival; comparação pareada por indicador.")
    names = sorted(games.rival_name.dropna().unique())
    if not names:
        st.info("Não há rivais identificados neste universo.")
        return
    current = st.session_state.get("rival_choice")
    name = st.selectbox("Rival no histórico completo", names, index=names.index(current) if current in names else 0, key="historical_rival")
    matches = games[games.rival_name.eq(name)]
    split = rival_splits(matches, ["season", "phase"])
    split["campaign"] = split.season + " · " + split.phase
    options = {"points": "Pontos", "rebounds": "Rebotes", "assists": "Assistências", "blocks": "Tocos", "fg_pct": "FG%", "impact": "Impacto"}
    metric = st.selectbox("Indicador do duelo histórico", list(options), format_func=options.get, key="historical_rival_metric")
    split["sample"] = split[f"n_{metric}"]
    split["Matheus"] = split[f"player_{metric}"]
    opponent_label = f"Rival: {name}"
    split[opponent_label] = split[f"rival_{metric}"]
    chart_data = split.dropna(subset=["Matheus", opponent_label])
    if not chart_data.empty:
        chart = alt.Chart(chart_data).transform_fold(["Matheus", opponent_label], as_=["Jogador", "Valor"]).mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X("campaign:N", title="Temporada e fase", sort=split.campaign.tolist(), axis=alt.Axis(labelAngle=-25)),
            xOffset="Jogador:N", y=alt.Y("Valor:Q", title=options[metric]),
            color=alt.Color("Jogador:N", scale=alt.Scale(domain=["Matheus", opponent_label], range=[GOLD, PURPLE])),
            tooltip=[alt.Tooltip("campaign:N", title="Campanha"), "Jogador:N", alt.Tooltip("Valor:Q", format=".1f"), alt.Tooltip("sample:Q", title="Jogos comparáveis")]
        ).properties(height=270)
        render_chart(chart)
    else:
        st.info("Não há amostra pareada suficiente para este indicador.")
    table(split, ["season", "phase", "games", "wins", "losses", "Matheus", opponent_label, "sample", f"delta_{metric}"],
          {**BASE, "games": "Destaques", "wins": "Vitórias", "losses": "Derrotas", "sample": "Jogos comparáveis", f"delta_{metric}": "Diferença"})


def data_quality(games):
    st.subheader("Qualidade e completude dos registros")
    if games.empty:
        st.info("Nenhuma partida no recorte de temporada e fase.")
        return
    detail = coverage_detail(games)
    n = len(detail)
    metrics([("Mando conhecido", f"{detail.venue.ne('Não informado').sum()}/{n}"),
             ("Modalidade confirmada", f"{detail['mode'].ne(UNKNOWN).sum()}/{n}"),
             ("Box score pessoal completo", f"{detail.player_known.eq(len(STATS)).sum()}/{n}"),
             ("Jogos estimados", int(detail.origin.eq('Estimado').sum()))])
    metrics([("Reconstruídos", int(detail.origin.str.startswith('Reconstruído').sum())),
             ("Com rival identificado", f"{detail.rival_name.notna().sum()}/{n}"),
             ("Com companheiro identificado", f"{detail.companion_name.notna().sum()}/{n}")])
    st.caption("Completude não é confiabilidade: números estimados podem estar preenchidos. Modalidade e origem são classificações independentes; desconhecido não implica manual, simulado ou direto.")
    summary = coverage_summary(games)
    labels = {**BASE, "games": "Jogos", "venue_known": "Mando conhecido", "mode_known": "Modalidade conhecida", "player_complete": "Box score pessoal completo", "companion_named": "Companheiro identificado", "rival_named": "Rival identificado", "complete": "Registro completo (estatísticas + mando)", "estimated": "Estimados", "reconstructed": "Reconstruídos", "gaps": "Lacunas até o último jogo"}
    table(summary, list(summary.columns), labels)
    for (season, phase), group in games.groupby(["season", "phase"], sort=False):
        gaps = sorted(set(range(1, int(group.game.max()) + 1)) - set(group.game))
        if gaps:
            st.warning(f"{season} · {phase}: jogos sem registro até a última partida: {', '.join(map(str, gaps))}.")
    st.caption("Lacunas referem-se aos números até o último jogo registrado; partidas futuras de playoffs não são consideradas ausentes.")
    counts = detail.groupby(["season", "phase", "mode", "origin"], sort=False).size().reset_index(name="games")
    table(counts, ["season", "phase", "mode", "origin", "games"], {**BASE, "games": "Jogos"})
    st.subheader("Partidas para revisão")
    issues = detail[~detail.complete | detail['mode'].eq(UNKNOWN) | detail.origin.eq('Estimado') | detail.origin.str.startswith('Reconstruído')]
    table(issues, ["season", "phase", "game", "opponent", "venue", "mode", "origin", "player_known", "companion_known", "rival_known"],
          {**BASE, "player_known": "Campos próprios (de 9)", "companion_known": "Campos companheiro (de 9)", "rival_known": "Campos rival (de 9)"})


def scout_view(games, awards):
    st.subheader("Histórico dos Scouts")
    st.caption("Checkpoints arquivados na planilha: indicadores internos, não probabilidades nem notas oficiais. Metodologias podem ter evoluído; nenhum resumo narrativo ou recomendação privada foi publicado.")
    try:
        scouts = load_scouts()
    except (OSError, ValueError) as e:
        st.warning(f"Histórico de Scouts indisponível: {e}")
        return
    if scouts.empty:
        st.info("Nenhum checkpoint de Scout cadastrado.")
        return
    season = st.selectbox("Temporada do Scout", sorted(scouts.season.unique(), reverse=True), key="scout_season")
    history = scout_outcomes(scouts[scouts.season.eq(season)], games, awards)
    history["label"] = history.report.map(lambda v: f"#{v}") + " · " + history.checkpoint.astype(str) + " jogos"
    scores = {"score": "Nota Scout", "title_score": "Título", "mvp_score": "MVP", "dpoy_score": "DPOY", "goals_score": "Metas médias", "confidence": "Confiança"}
    selected = st.selectbox("Indicador histórico do Scout", list(scores), format_func=scores.get, key="scout_metric")
    chart = alt.Chart(history).mark_line(point=True, color=GOLD, strokeWidth=2).encode(
        x=alt.X("label:N", title="Checkpoint declarado", sort=history.label.tolist()),
        y=alt.Y(f"{selected}:Q", title=scores[selected], scale=alt.Scale(domain=[0,100]), axis=alt.Axis(format=".0f")),
        tooltip=[alt.Tooltip("reported_at:N", title="Data do relatório"), alt.Tooltip("checkpoint:Q", title="Jogos no checkpoint"), alt.Tooltip(f"{selected}:Q", title=scores[selected])]
    ).properties(height=260)
    render_chart(chart)
    cols = ["report", "reported_at", "report_phase", "checkpoint", "total_record", "margin", "score", "grade", "title_score", "mvp_score", "dpoy_score", "goals_score", "confidence"]
    table(history, cols, {**scores, "report": "Scout #", "reported_at": "Data", "report_phase": "Fase", "checkpoint": "Jogos", "total_record": "Campanha declarada", "margin": "Saldo declarado", "grade": "Grade"})
    st.subheader("Checkpoint × resultados posteriores registrados")
    st.caption("O confronto usa o número de jogos declarado por fase e o histórico total, inclusive estimativas sinalizadas. Não é medição de acurácia: readiness é nota interna, não previsão probabilística.")
    table(history, ["report", "total_record", "record_actual", "check_status", "estimated", "later_games", "later_record", "later_margin", "title_result", "mvp_result", "dpoy_result"],
          {"report": "Scout #", "total_record": "Campanha declarada", "record_actual": "Campanha no snapshot", "check_status": "Conciliação", "estimated": "Estimados no checkpoint", "later_games": "Jogos posteriores", "later_record": "V-D posteriores", "later_margin": "Saldo posterior/j", "title_result": "Título (atual)", "mvp_result": "MVP (atual)", "dpoy_result": "DPOY (atual)"})


def event_view(games, awards):
    st.subheader("Linha do tempo da carreira")
    st.caption("Conquistas confirmadas e melhores marcas registradas sem jogos estimados; eventos manuais podem registrar lesões, trocas e jogos icônicos. Conquistas sem data aparecem no resumo da temporada, sem inventar uma ordem.")
    try:
        events = timeline_events(games, awards, load_events(games))
    except (OSError, ValueError) as e:
        st.warning(f"Eventos indisponíveis: {e}")
        return
    if events.empty:
        st.info("Nenhum evento registrado.")
        return
    season = st.selectbox("Temporada dos eventos", ["Todas"] + sorted(events.season.unique(), reverse=True), key="event_season")
    scope = events if season == "Todas" else events[events.season.eq(season)]
    table(scope, ["season", "phase", "game", "category", "event", "source"], {**BASE, "category": "Tipo", "event": "Evento", "source": "Origem do evento"})


def history_view(games, awards, quality_scope):
    section = st.selectbox("Seção histórica", ["Qualidade dos dados", "Histórico dos Scouts", "Linha do tempo"], key="history_section")
    if section == "Qualidade dos dados":
        st.caption("Usa temporada e fase dos filtros gerais, antes dos recortes de adversário, mando, modalidade e origem.")
        data_quality(quality_scope)
    elif section == "Histórico dos Scouts":
        scout_view(games, awards)
    else:
        event_view(games, awards)
