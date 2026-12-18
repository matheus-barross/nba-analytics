"""Recordes, sequências e marcos calculados sobre o histórico registrado."""

import pandas as pd

from career_core import PHASES, team_summary, player_summary


RECORDS = {
    "player_points": "Pontos individuais", "player_rebounds": "Rebotes",
    "player_assists": "Assistências", "player_blocks": "Tocos",
    "player_steals": "Roubos", "player_impact": "Impacto",
    "team_points": "Pontos do time", "margin": "Maior saldo",
}
MATCH = ["season", "phase", "game", "opponent", "result"]
MILESTONES = {
    "games": ("Partidas", 50), "wins": ("Vitórias", 25),
    "player_points": ("Pontos", 1000), "player_rebounds": ("Rebotes", 500),
    "player_assists": ("Assistências", 500), "player_blocks": ("Tocos", 250),
}


def ordered(games):
    return (games.assign(_phase=games.phase.map(dict(zip(PHASES, range(len(PHASES))))))
            .sort_values(["season", "_phase", "game"], kind="stable").drop(columns="_phase"))


def record_board(games):
    """Todas as partidas empatadas na maior marca de cada indicador; nulos são excluídos."""
    rows = []
    for column, label in RECORDS.items():
        known = ordered(games.dropna(subset=[column]))
        if known.empty:
            continue
        value = known[column].max()
        for row in known[known[column].eq(value)].itertuples(index=False):
            rows.append({"indicator": label, "value": value, "coverage": len(known), "origin": getattr(row, 'origin', 'Desconhecido'), "mode": getattr(row, 'mode', 'Desconhecido'),
                         **{key: getattr(row, key) for key in MATCH}})
    return pd.DataFrame(rows, columns=["indicator", "value", "coverage", *MATCH, "origin", "mode"])


def top_games(games, column, limit=10):
    if column not in RECORDS:
        raise ValueError("Indicador de recorde inválido.")
    if limit < 1:
        raise ValueError("O limite deve ser positivo.")
    # Inclui os empates na marca de corte, em vez de escolher arbitrariamente um jogo.
    known = ordered(games.dropna(subset=[column])).sort_values(column, ascending=False, kind="stable")
    if known.empty:
        return known.assign(rank=pd.Series(dtype="int64"))
    cutoff = known[column].iloc[min(limit, len(known)) - 1]
    result = known[known[column].ge(cutoff)].copy()
    result["rank"] = result[column].rank(method="min", ascending=False).astype(int)
    return result


STREAK_COLUMNS = ["season", "phase", "result", "length", "first_game", "last_game", "first_opponent", "last_opponent"]


def streaks(games):
    """Sequências de jogos numericamente consecutivos, sem cruzar fases/temporadas."""
    rows = []
    for (season, phase), group in ordered(games).groupby(["season", "phase"], sort=False):
        current = None
        for row in group.itertuples(index=False):
            if current is not None and row.result == current["result"] and row.game == current["last_game"] + 1:
                current["length"] += 1
                current["last_game"] = row.game
                current["last_opponent"] = row.opponent
            else:
                if current is not None:
                    rows.append(current)
                current = {"season": season, "phase": phase, "result": row.result, "length": 1,
                           "first_game": row.game, "last_game": row.game,
                           "first_opponent": row.opponent, "last_opponent": row.opponent}
        if current is not None:
            rows.append(current)
    return pd.DataFrame(rows, columns=STREAK_COLUMNS)


def streak_campaigns(games):
    runs = streaks(games)
    rows = []
    for (season, phase), group in runs.groupby(["season", "phase"], sort=False):
        wins = group[group.result.eq("W")].length
        losses = group[group.result.eq("L")].length
        last = group.iloc[-1]
        rows.append({"season": season, "phase": phase, "longest_win": int(wins.max()) if len(wins) else 0,
                     "longest_loss": int(losses.max()) if len(losses) else 0,
                     "last_result": last.result, "last_length": last.length})
    return pd.DataFrame(rows, columns=["season", "phase", "longest_win", "longest_loss", "last_result", "last_length"])


def career_milestones(games):
    """Marcas atingidas na primeira partida registrada em que o acumulado cruza o limite."""
    games = ordered(games).reset_index(drop=True)
    totals, events = [], []
    for column, (label, step) in MILESTONES.items():
        values = (pd.Series(1, index=games.index) if column == "games" else
                  games.result.eq("W").astype(int) if column == "wins" else games[column])
        known = values.dropna()
        total = int(known.sum()) if len(known) else None
        target = (total // step + 1) * step if total is not None else None
        totals.append({"indicator": label, "total": total, "next": target,
                       "remaining": target - total if total is not None else None,
                       "coverage": len(known), "games": len(games)})
        cumulative = known.cumsum()
        for mark in range(step, (total or 0) + 1, step):
            idx = cumulative[cumulative.ge(mark)].index[0]
            row = games.loc[idx]
            events.append({"indicator": label, "mark": mark, "accumulated": int(cumulative.loc[idx]),
                           **{key: row[key] for key in MATCH}})
    event_columns = ["indicator", "mark", "accumulated", *MATCH]
    history = pd.DataFrame(events, columns=event_columns)
    if not history.empty:
        history = ordered(history).iloc[::-1].reset_index(drop=True)
    return pd.DataFrame(totals), history


def evolution(games):
    """Comparações equivalentes por temporada e fase; cobertura explícita por métrica."""
    rows = []
    stats = ["points", "rebounds", "assists", "blocks", "steals", "fg_pct", "impact"]
    for (season, phase), group in ordered(games).groupby(["season", "phase"], sort=False):
        team = team_summary(group)
        player = player_summary(group)
        rows.append({"season": season, "phase": phase, **team,
                     **{s: player[s] for s in stats}, **{f"n_{s}": player["coverage"][s] for s in stats}})
    return pd.DataFrame(rows, columns=["season", "phase", "games", "wins", "losses", "win_rate",
                                       "points_for", "points_against", "margin", *stats, *[f"n_{s}" for s in stats]])
