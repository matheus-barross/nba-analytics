"""Gráficos do dashboard, sem regras de persistência."""

import altair as alt
import pandas as pd

from nba_core import Game
from player_core import PlayerStats


def _game_row(index: int, game: Game) -> dict:
    return {"Ordem": index, "Fase": game.phase, "Jogo": game.number, "Adversário": game.opponent}


def _line_chart(data: pd.DataFrame, series: list[str], colors: list[str], y_title: str) -> alt.Chart:
    long_data = data.melt(id_vars=["Ordem", "Fase", "Jogo", "Adversário"],
                          value_vars=series, var_name="Indicador", value_name="Valor")
    return alt.Chart(long_data).mark_line(point=alt.OverlayMarkDef(size=24, filled=True)).encode(
        x=alt.X("Ordem:Q", title="Partida no recorte", axis=alt.Axis(tickMinStep=1, format="d"), scale=alt.Scale(zero=False)),
        y=alt.Y("Valor:Q", title=y_title),
        color=alt.Color("Indicador:N", title=None, scale=alt.Scale(domain=series, range=colors),
                        legend=alt.Legend(orient="top")),
        tooltip=["Fase:N", "Jogo:Q", "Adversário:N", "Indicador:N", alt.Tooltip("Valor:Q", format=".1f")],
    ).properties(height=265)


def score_chart(games: list[Game]) -> alt.Chart:
    rows = [{**_game_row(i, game), "Pontos marcados": game.points_for, "Pontos sofridos": game.points_against}
            for i, game in enumerate(games, 1)]
    return _line_chart(pd.DataFrame(rows), ["Pontos marcados", "Pontos sofridos"], ["#D9AE46", "#7395E9"], "Pontos")


def win_rate_chart(games: list[Game]) -> alt.Chart:
    wins = 0
    rows = []
    for i, game in enumerate(games, 1):
        wins += int(game.won)
        rows.append({**_game_row(i, game), "Aproveitamento (%)": wins / i * 100})
    return alt.Chart(pd.DataFrame(rows)).mark_line(color="#43B5A0", point=alt.OverlayMarkDef(size=24, filled=True)).encode(
        x=alt.X("Ordem:Q", title="Partida no recorte", axis=alt.Axis(tickMinStep=1, format="d"), scale=alt.Scale(zero=False)),
        y=alt.Y("Aproveitamento (%):Q", title="Aproveitamento acumulado (%)", scale=alt.Scale(domain=[0, 100])),
        tooltip=["Fase:N", "Jogo:Q", "Adversário:N", alt.Tooltip("Aproveitamento (%):Q", format=".1f")],
    ).properties(height=265)


def player_chart(games: list[Game], records: dict[tuple[str, int], PlayerStats],
                 fields: list[tuple[str, str]], colors: list[str]) -> alt.Chart:
    rows = []
    for i, game in enumerate(games, 1):
        record = records.get((game.phase, game.number))
        row = _game_row(i, game)
        row.update({label: getattr(record, field) if record else None for field, label in fields})
        rows.append(row)
    return _line_chart(pd.DataFrame(rows), [label for _, label in fields], colors, "Por partida")
