"""Análise descritiva de franquias e rivalidades a partir dos jogos registrados."""

from itertools import groupby

import pandas as pd

from career_core import team_summary, player_summary, highlight_ranking


PLAYER_METRICS = ["points", "rebounds", "assists", "fg_pct", "blocks", "steals", "turnovers", "impact"]
TEAM_METRICS = ["games", "wins", "losses", "win_rate", "points_for", "points_against", "margin"]


def franchise_splits(games, by):
    """Uma linha por grupo; as médias são calculadas dos jogos, não de médias prévias."""
    rows = []
    for key, group in games.groupby(by, dropna=False, sort=False):
        key = key if isinstance(key, tuple) else (key,)
        collective = team_summary(group)
        player = player_summary(group)
        row = dict(zip(by, key))
        row.update(collective)
        row.update({f"player_{s}": player[s] for s in PLAYER_METRICS})
        row["rival_recorded"] = int(group.rival_name.notna().sum())
        row["venue_known"] = int(group.venue.isin(["Casa", "Fora"]).sum())
        row["points_games"] = player["coverage"]["points"]
        row["fg_games"] = player["coverage"]["fg_pct"]
        rows.append(row)
    return pd.DataFrame(rows, columns=[*by, *TEAM_METRICS, *[f"player_{s}" for s in PLAYER_METRICS],
                                       "rival_recorded", "venue_known", "points_games", "fg_games"])


def franchise_ranking(games):
    """Ranking por menor saldo médio, com critérios determinísticos de desempate."""
    return franchise_splits(games, ["opponent"]).sort_values(
        ["margin", "win_rate", "games", "opponent"], ascending=[True, True, False, True]).reset_index(drop=True)


def recorded_streak(games):
    """Sequências consecutivas entre os confrontos do recorte, não jogos da liga inteira."""
    ordered = games.sort_values(["season", "phase_order", "game"])
    runs = [(result, len(list(run))) for result, run in groupby(ordered.result)]
    return {"last_result": runs[-1][0] if runs else None, "last_length": runs[-1][1] if runs else 0,
            "longest_win": max((n for result, n in runs if result == "W"), default=0),
            "longest_loss": max((n for result, n in runs if result == "L"), default=0)}


def performance_vs_others(games, opponent):
    """Compara o time/jogador contra uma franquia e todas as demais no mesmo recorte."""
    selected = games[games.opponent.eq(opponent)]
    others = games[~games.opponent.eq(opponent)]
    team_a, team_b = team_summary(selected), team_summary(others)
    player_a, player_b = player_summary(selected), player_summary(others)
    rows = []
    for stat in ["win_rate", "points_for", "points_against", "margin"]:
        a, b = team_a[stat], team_b[stat]
        rows.append({"stat": stat, "selected": a, "others": b, "delta": a - b if a is not None and b is not None else None,
                     "selected_games": len(selected), "other_games": len(others)})
    for stat in PLAYER_METRICS:
        a, b = player_a[stat], player_b[stat]
        rows.append({"stat": f"player_{stat}", "selected": a, "others": b, "delta": a - b if a is not None and b is not None else None,
                     "selected_games": player_a["coverage"][stat], "other_games": player_b["coverage"][stat]})
    return pd.DataFrame(rows)


def _paired(games, stat):
    """Média comparável, ponderando FG pelos arremessos conhecidos de ambos."""
    if stat == "fg_pct":
        common = games.dropna(subset=["player_fgm", "player_fga", "rival_fgm", "rival_fga"])
        # Zero tentativas em uma amostra torna o percentual indefinido, nunca zero.
        a_attempts, b_attempts = common.player_fga.sum(), common.rival_fga.sum()
        a = 100 * common.player_fgm.sum() / a_attempts if a_attempts else float("nan")
        b = 100 * common.rival_fgm.sum() / b_attempts if b_attempts else float("nan")
    else:
        common = games.dropna(subset=[f"player_{stat}", f"rival_{stat}"])
        a, b = common[f"player_{stat}"].mean(), common[f"rival_{stat}"].mean()
    return a, b, len(common)


def rival_ranking(games):
    """Acrescenta derrotas e placares pessoais pareados ao ranking da V0.5."""
    rank = highlight_ranking(games, "rival")
    rows = []
    for name, group in games.groupby("rival_name", dropna=True):
        a, b, n = _paired(group, "points")
        p, r, m = _paired(group, "impact")
        rows.append({"name": name, "losses": int(group.result.eq("L").sum()), "team_win_rate": group.result.eq("W").mean() * 100,
                     "paired_points": n, "player_ppg": a, "paired_rival_ppg": b, "points_delta": a - b,
                     "paired_impact": m, "impact_delta": p - r})
    extra = pd.DataFrame(rows, columns=["name", "losses", "team_win_rate", "paired_points", "player_ppg", "paired_rival_ppg", "points_delta", "paired_impact", "impact_delta"])
    if rank.empty:
        for col in extra.columns[1:]:
            rank[col] = pd.Series(dtype="float64")
        return rank
    return rank.merge(extra, on="name", how="left", validate="one_to_one")


def rival_splits(matches, by):
    """Agrupa somente os jogos em que o rival selecionado foi registrado como destaque."""
    rows = []
    for key, group in matches.groupby(by, sort=False, dropna=False):
        key = key if isinstance(key, tuple) else (key,)
        row = {**dict(zip(by, key)), **team_summary(group)}
        for stat in ["points", "fg_pct", "rebounds", "assists", "blocks", "impact"]:
            a, b, n = _paired(group, stat)
            row.update({f"player_{stat}": a, f"rival_{stat}": b, f"delta_{stat}": a - b, f"n_{stat}": n})
        rows.append(row)
    cols = [*by, *TEAM_METRICS, *[f"{prefix}_{stat}" for stat in ["points", "fg_pct", "rebounds", "assists", "blocks", "impact"] for prefix in ["player", "rival", "delta", "n"]]]
    return pd.DataFrame(rows, columns=cols)
