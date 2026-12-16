"""NBA Analytics: painel coletivo, individual e cadastro de jogos."""

import os
from pathlib import Path

import streamlit as st

from nba_core import Game, PHASES, VENUES, delete_game, list_games, summarize
from player_core import PlayerStats, list_player_stats, register_game, summarize_player
from ui_charts import player_chart, score_chart, win_rate_chart


DB_PATH = Path(os.environ.get("NBA_ANALYTICS_DB", Path(__file__).resolve().parent / "data" / "games_2003-04_v02.db"))

def fmt(value: float | None) -> str:
    return "—" if value is None else f"{value:.1f}".replace(".", ",")


def team_dashboard(games: list[Game]) -> None:
    summary = summarize(games)
    cols = st.columns(4)
    cols[0].metric("Jogos", summary.games)
    cols[1].metric("Vitórias", summary.wins)
    cols[2].metric("Derrotas", summary.losses)
    cols[3].metric("Aproveitamento", f"{fmt(summary.win_pct)}%" if games else "—")
    cols = st.columns(3)
    cols[0].metric("Pontos marcados / jogo", fmt(summary.avg_for) if games else "—")
    cols[1].metric("Pontos sofridos / jogo", fmt(summary.avg_against) if games else "—")
    cols[2].metric("Saldo médio", fmt(summary.avg_margin) if games else "—")

    if not games:
        st.info("Nenhuma partida neste recorte.")
        return
    left, right = st.columns(2)
    with left:
        st.subheader("Pontos marcados e sofridos")
        st.altair_chart(score_chart(games), width="stretch")
    with right:
        st.subheader("Aproveitamento acumulado")
        st.altair_chart(win_rate_chart(games), width="stretch")

    st.subheader("Histórico de partidas")
    st.dataframe([
        {"Fase": g.phase, "Jogo": g.number, "Adversário": g.opponent,
         "Mando": g.venue, "Lakers": g.points_for, "Adversário (pts)": g.points_against,
         "Resultado": "V" if g.won else "D", "Saldo": g.margin}
        for g in games
    ], hide_index=True, width="stretch")


def player_dashboard(games: list[Game], all_records: dict[tuple[str, int], PlayerStats]) -> None:
    records = [all_records[(g.phase, g.number)] for g in games if (g.phase, g.number) in all_records]
    summary = summarize_player(records)
    st.caption(f"Estatísticas individuais disponíveis em {summary.games} de {len(games)} partidas no recorte.")
    metrics = [("PTS / jogo", "points"), ("REB / jogo", "rebounds"), ("AST / jogo", "assists"),
               ("BLK / jogo", "blocks"), ("STL / jogo", "steals"), ("TO / jogo", "turnovers"),
               ("FGM / jogo", "fgm"), ("FGA / jogo", "fga"), ("Impacto médio", "impact")]
    cols = st.columns(5)
    for col, (label, field) in zip(cols, metrics[:5]):
        col.metric(label, fmt(summary.averages[field]))
    cols = st.columns(5)
    for col, (label, field) in zip(cols, metrics[5:]):
        col.metric(label, fmt(summary.averages[field]))
    cols[4].metric("FG%", f"{fmt(summary.fg_pct)}%" if summary.fg_pct is not None else "—",
                   help="Total de arremessos convertidos dividido pelo total de tentativas nos jogos com ambos os campos.")
    if not records:
        st.info("Não há estatísticas individuais neste recorte.")
        return

    coverage_labels = {"points": "PTS", "rebounds": "REB", "assists": "AST", "fgm": "FGM",
                       "fga": "FGA", "blocks": "BLK", "turnovers": "TO", "steals": "STL", "impact": "Impacto"}
    missing = [f"{coverage_labels[field]}: {count}/{len(games)}" for field, count in summary.counts.items()
               if count < len(games)]
    if missing:
        st.caption("Dados disponíveis por indicador — " + " · ".join(missing) +
                   ". Ausências não são tratadas como zero.")

    left, right = st.columns(2)
    with left:
        st.subheader("Pontos por partida")
        st.altair_chart(player_chart(games, all_records, [("points", "Pontos")], ["#D9AE46"]), width="stretch")
    with right:
        st.subheader("Rebotes e assistências")
        st.altair_chart(player_chart(games, all_records, [("rebounds", "Rebotes"), ("assists", "Assistências")],
                                    ["#7395E9", "#43B5A0"]), width="stretch")

    st.subheader("Estatísticas individuais por partida")
    table = []
    for g in games:
        record = all_records.get((g.phase, g.number))
        if record is None:
            continue
        table.append({
            "Fase": g.phase, "Jogo": g.number, "Adversário": g.opponent, "PTS": record.points,
            "REB": record.rebounds, "AST": record.assists, "FGM": record.fgm, "FGA": record.fga,
            "FG%": record.fg_pct, "BLK": record.blocks, "TO": record.turnovers,
            "STL": record.steals, "Impacto": record.impact,
        })
    st.dataframe(table, hide_index=True, width="stretch",
                 column_config={"FG%": st.column_config.NumberColumn(format="%.1f%%"),
                                "Impacto": st.column_config.NumberColumn(format="%.1f")})


def registration(all_games: list[Game], db_path: Path) -> None:
    st.subheader("Cadastrar partida")
    include_stats = st.checkbox("Incluir estatísticas individuais do jogador", key="include_player")
    with st.form("game_form", clear_on_submit=True):
        col1, col2, col3 = st.columns(3)
        phase = col1.selectbox("Fase", PHASES, key="game_phase")
        number = col2.number_input("Número do jogo na fase", min_value=1, max_value=82, step=1)
        venue = col3.selectbox("Mando de quadra", VENUES, key="game_venue")
        opponent = st.text_input("Adversário", placeholder="Ex.: Denver Nuggets")
        score1, score2 = st.columns(2)
        points_for = score1.number_input("Pontos do Lakers", min_value=0, step=1)
        points_against = score2.number_input("Pontos do adversário", min_value=0, step=1)
        player_values = {}
        if include_stats:
            st.markdown("**Estatísticas do jogador**")
            st.caption("Deixe campos sem registro vazios.")
            definitions = [( "points", "PTS"), ("rebounds", "REB"), ("assists", "AST"),
                           ("fgm", "FGM"), ("fga", "FGA"), ("blocks", "BLK"),
                           ("turnovers", "TO"), ("steals", "STL")]
            for offset in (0, 4):
                cols = st.columns(4)
                for col, (field, label) in zip(cols, definitions[offset:offset + 4]):
                    player_values[field] = col.number_input(label, min_value=0, value=None, step=1, key=f"player_{field}")
            player_values["impact"] = st.number_input("Impacto", value=None, step=0.1, key="player_impact")
        submitted = st.form_submit_button("Salvar partida", type="primary")

    if submitted:
        try:
            game = Game(phase, int(number), opponent, venue, int(points_for), int(points_against))
            stats = PlayerStats(phase, int(number), **player_values) if include_stats else None
            register_game(db_path, game, stats)
            st.session_state["notice"] = "Partida cadastrada com sucesso."
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

    if all_games:
        with st.expander("Remover uma partida"):
            with st.form("delete_form"):
                game_to_delete = st.selectbox("Partida", all_games,
                    format_func=lambda g: f"{g.phase} • Jogo {g.number} • {g.opponent}")
                confirmed = st.checkbox("Confirmo a exclusão do jogo e de suas estatísticas individuais.")
                remove = st.form_submit_button("Excluir partida")
            if remove:
                if not confirmed:
                    st.warning("Confirme a exclusão antes de continuar.")
                elif delete_game(db_path, game_to_delete.phase, game_to_delete.number):
                    st.session_state["notice"] = "Partida excluída."
                    st.rerun()


def render_app(all_games: list[Game], all_records: dict[tuple[str, int], PlayerStats],
               db_path: Path | None = None) -> None:
    """Renderiza os painéis. Sem db_path, a interface é somente leitura."""
    st.set_page_config(page_title="NBA Analytics", page_icon="🏀", layout="wide")
    st.title("NBA Analytics")
    st.caption("Lakers • Temporada 2003–04")
    if db_path is None:
        st.caption("Demonstração • Dados somente leitura")

    if notice := st.session_state.pop("notice", None):
        st.success(notice)

    col1, col2, col3 = st.columns(3)
    selected_phase = col1.selectbox("Filtrar por fase", ["Todas", *PHASES], key="filter_phase")
    selected_opponent = col2.selectbox("Adversário", ["Todos", *sorted({g.opponent for g in all_games})],
                                       key="filter_opponent")
    selected_venue = col3.selectbox("Mando de quadra", ["Todos", *VENUES], key="filter_venue")
    games = [g for g in all_games if (selected_phase == "Todas" or g.phase == selected_phase)
             and (selected_opponent == "Todos" or g.opponent == selected_opponent)
             and (selected_venue == "Todos" or g.venue == selected_venue)]

    tab_names = ["Desempenho coletivo", "Meu jogador"]
    if db_path is not None:
        tab_names.append("Registro de partidas")
    tabs = st.tabs(tab_names)
    with tabs[0]:
        team_dashboard(games)
    with tabs[1]:
        player_dashboard(games, all_records)
    if db_path is not None:
        with tabs[2]:
            registration(all_games, db_path)

    st.caption("V0.4 • Demonstração hospedada, somente leitura." if db_path is None
               else "V0.4 • Dados armazenados localmente neste computador.")


if __name__ == "__main__":
    render_app(list_games(DB_PATH), list_player_stats(DB_PATH), DB_PATH)
