"""Leitura e métricas do histórico de carreira (snapshot, somente leitura)."""

from pathlib import Path

import pandas as pd
from game_source import MODES, ORIGINS, UNKNOWN


ROOT = Path(__file__).resolve().parent / "career_data"
PHASES = ["Temporada regular", "Playoffs"]
STATS = ["points", "rebounds", "assists", "fgm", "fga", "blocks", "turnovers", "steals", "impact"]
ROLES = ["player", "companion", "rival"]
KEY = ["season", "phase", "game"]
GAME_COLUMNS = ["season", "team", "phase", "game", "round", "opponent", "venue", "result", "team_points", "opp_points",
                *[f"player_{s}" for s in STATS], "companion_name", *[f"companion_{s}" for s in STATS],
                "rival_name", *[f"rival_{s}" for s in STATS], "mode", "origin"]
AWARD_COLUMNS = ["season", "award", "category", "status", "context"]


def valid_seasons(series):
    values = series.astype("string")
    if not values.str.fullmatch(r"\d{4}-\d{2}").fillna(False).all():
        return False
    return bool(((values.str[:4].astype(int) + 1) % 100 == values.str[-2:].astype(int)).all())


def load_career(root=ROOT):
    games = pd.read_csv(root / "games.csv", keep_default_na=True)
    awards = pd.read_csv(root / "awards.csv")
    return validate_career(games, awards)


def validate_career(games, awards):
    """Valida uma proposta em memória, sem alterar os arquivos originais."""
    games = games.copy()
    required = KEY + ["team", "round", "opponent", "venue", "result", "team_points", "opp_points", "companion_name", "rival_name"]
    numeric = ["game", "team_points", "opp_points"] + [f"{r}_{s}" for r in ROLES for s in STATS]
    if not set(required + numeric).issubset(games.columns):
        raise ValueError("Campos obrigatórios ausentes no histórico.")
    if not set(AWARD_COLUMNS).issubset(awards.columns):
        raise ValueError("Campos obrigatórios ausentes no registro de conquistas.")
    # Snapshots anteriores continuam legíveis; ausência de classificação não é evidência.
    for column, options in [("mode", MODES), ("origin", ORIGINS)]:
        if column not in games:
            games[column] = UNKNOWN
        else:
            games[column] = games[column].astype("string").fillna(UNKNOWN).replace("", UNKNOWN)
        if not games[column].isin(options).all():
            raise ValueError(f"Classificação inválida: {column}")
    for col in numeric:
        games[col] = pd.to_numeric(games[col], errors="raise")
        values = games[col].dropna()
        if values.isin([float("inf"), float("-inf")]).any():
            raise ValueError(f"Estatística não finita: {col}")
        if not col.endswith("impact") and ((values < 0) | (values % 1 != 0)).any():
            raise ValueError(f"Estatística inválida: {col}")
    if games[KEY + ["team", "opponent", "venue", "result", "team_points", "opp_points"]].isna().any().any():
        raise ValueError("Identificação ou placar ausente.")
    if not valid_seasons(games.season) or any(games[col].astype("string").str.strip().eq("").any() for col in ("team", "opponent")):
        raise ValueError("Temporada, equipe ou adversário inválido.")
    if games.duplicated(KEY).any() or not games.phase.isin(PHASES).all() or (games.game < 1).any():
        raise ValueError("Identificadores de partidas inválidos ou duplicados.")
    if (games.game > games.phase.map({"Temporada regular": 82, "Playoffs": 28})).any():
        raise ValueError("Número de jogo fora dos limites da fase.")
    playoff_rounds = games.loc[games.phase.eq("Playoffs"), "round"].astype("string")
    if playoff_rounds.isna().any() or playoff_rounds.str.strip().eq("").any():
        raise ValueError("Rodada dos playoffs ausente.")
    if not games.venue.isin(["Casa", "Fora", "Não informado"]).all():
        raise ValueError("Mando de quadra inválido.")
    if ((games.team_points == games.opp_points) | (games.result != games.team_points.gt(games.opp_points).map({True: "W", False: "L"}))).any():
        raise ValueError("Resultado incompatível com placar.")
    for role in ROLES:
        if (games[f"{role}_fgm"] > games[f"{role}_fga"]).any():
            raise ValueError(f"Arremessos inválidos: {role}")
        limit = "opp_points" if role == "rival" else "team_points"
        if (games[f"{role}_points"] > games[limit]).any():
            raise ValueError(f"Pontos individuais incompatíveis: {role}")
    if (not valid_seasons(awards.season) or awards[["award", "category"]].isna().any().any()
            or any(awards[col].astype("string").str.strip().eq("").any() for col in ("award", "category"))
            or awards.duplicated(["season", "award"]).any()
            or not awards.status.isin(["Conquistado", "Não conquistado", "Em disputa"]).all()):
        raise ValueError("Registro de conquistas inválido.")
    games["game"] = games.game.astype(int)
    games["phase_order"] = games.phase.map(dict(zip(PHASES, range(len(PHASES)))))
    games = games.sort_values(["season", "phase_order", "game"]).reset_index(drop=True)
    games["margin"] = games.team_points - games.opp_points
    games["match"] = games.season + " · " + games.phase + " #" + games.game.astype(str)
    return games, awards


def team_summary(games):
    n = len(games)
    wins = int(games.result.eq("W").sum())
    return {"games": n, "wins": wins, "losses": n - wins,
            "win_rate": wins / n * 100 if n else None,
            "points_for": games.team_points.mean(), "points_against": games.opp_points.mean(),
            "margin": games.margin.mean()}


def player_summary(games, role="player"):
    """Médias apenas de valores conhecidos; FG% ponderado por tentativas."""
    stats = {}
    coverage = {}
    for s in STATS:
        col = games[f"{role}_{s}"]
        stats[s] = col.mean()
        coverage[s] = int(col.count())
    fgm, fga = f"{role}_fgm", f"{role}_fga"
    paired = games[[fgm, fga]].dropna()
    attempts = paired[fga].sum()
    stats["fg_pct"] = paired[fgm].sum() / attempts * 100 if attempts > 0 else None
    coverage["fg_pct"] = len(paired)
    stats["coverage"] = coverage
    return stats


def paired_summary(games, other):
    """Cada métrica compara apenas partidas em que AMBOS têm aquele dado."""
    if other not in ("companion", "rival"):
        raise ValueError("Papel inválido.")
    rows = []
    for stat in ["points", "rebounds", "assists", "fg_pct", "blocks", "steals", "turnovers", "impact"]:
        fields = [f"{role}_{field}" for role in ("player", other) for field in (["fgm", "fga"] if stat == "fg_pct" else [stat])]
        common = games.dropna(subset=fields)
        a, b = (player_summary(common, r)[stat] for r in ("player", other))
        rows.append({"stat": stat, "player": a, "other": b, "games": len(common)})
    return pd.DataFrame(rows)


def highlight_ranking(games, role):
    if role not in ("companion", "rival"):
        raise ValueError("Papel inválido.")
    rows = []
    for name, group in games.groupby(f"{role}_name", dropna=True):
        s = player_summary(group, role)
        n = len(group)
        rows.append({"name": name, "games": n, "wins": int(group.result.eq("W").sum()),
                     **{k: s[k] for k in ["points", "rebounds", "assists", "fg_pct", "impact"]},
                     "impact_games": s["coverage"]["impact"],
                     "score": s["impact"] * n ** 0.5 if s["coverage"]["impact"] else None})
    columns = ["name", "games", "wins", "points", "rebounds", "assists", "fg_pct", "impact", "impact_games", "score"]
    return pd.DataFrame(rows, columns=columns).sort_values(["score", "games", "name"], ascending=[False, False, True], na_position="last")


def season_summary(games):
    rows = []
    for (season, phase), group in games.groupby(["season", "phase"], sort=False):
        team = team_summary(group)
        player = player_summary(group)
        rows.append({"season": season, "phase": phase, **team, **{k: player[k] for k in ["points", "rebounds", "assists", "fg_pct", "blocks"]}})
    return pd.DataFrame(rows)
