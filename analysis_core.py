"""Análises adicionais da V1.1, sem imputação de estatísticas."""

from pathlib import Path
from datetime import datetime
import csv
import io
import os
import tempfile
import pandas as pd
from career_core import ROOT, PHASES, STATS, KEY, valid_seasons, player_summary, team_summary
from game_source import UNKNOWN, MODES, ORIGINS
from records_core import ordered, record_board


ORIGIN_FILTERS = ["Todas", "Sem estimativas", *ORIGINS]
TREND_METRICS = {"player_points": "Pontos", "player_rebounds": "Rebotes", "player_assists": "Assistências",
                 "player_blocks": "Tocos", "player_impact": "Impacto", "fg_pct": "FG%", "margin": "Saldo do time", "win_rate": "Aproveitamento (%)"}


def filter_source(games, mode="Todas", origin="Todas"):
    filtered = games if mode == "Todas" else games[games['mode'].eq(mode)]
    if origin == "Sem estimativas":
        return filtered[~filtered.origin.eq("Estimado")]
    return filtered if origin == "Todas" else filtered[filtered.origin.eq(origin)]


def rolling_trends(games, metric):
    """Janelas de 5/10 partidas do recorte, reiniciadas por temporada e fase.

    Janela somente quando todos os N valores necessários são conhecidos; FG ponderado.
    """
    if metric not in TREND_METRICS:
        raise ValueError("Indicador de tendência inválido.")
    frames = []
    for (_, _), source in ordered(games).groupby(["season", "phase"], sort=False):
        group = source.copy()
        if metric == "win_rate":
            values = group.result.eq("W").astype(float) * 100
        elif metric == "fg_pct":
            paired = group.player_fgm.notna() & group.player_fga.notna()
            makes, attempts = group.player_fgm.where(paired), group.player_fga.where(paired)
            values = makes / attempts.where(attempts.gt(0)) * 100
        else:
            values = group[metric]
        group["raw"] = values
        for n in (5, 10):
            if metric == "fg_pct":
                denom = attempts.rolling(n, min_periods=n).sum()
                group[f"ma{n}"] = makes.rolling(n, min_periods=n).sum() / denom.where(denom.gt(0)) * 100
            else:
                group[f"ma{n}"] = values.rolling(n, min_periods=n).mean()
        group["campaign"] = group.season + " · " + group.phase
        frames.append(group)
    if not frames:
        return games.assign(raw=float("nan"), ma5=float("nan"), ma10=float("nan"), campaign="")
    return pd.concat(frames, ignore_index=True)


def series_summary(games):
    rows = []
    for (season, round_, opponent), group in games[games.phase.eq("Playoffs")].groupby(["season", "round", "opponent"], sort=False):
        team, player = team_summary(group), player_summary(group)
        rows.append({"season": season, "round": round_, "opponent": opponent,
                     "series": f"{season} · {round_}", **team, "ppg": player['points'], "rpg": player['rebounds'],
                     "apg": player['assists'], "fg_pct": player['fg_pct'], "impact": player['impact'],
                     "estimated": int(group.origin.eq('Estimado').sum())})
    return pd.DataFrame(rows, columns=["season", "round", "opponent", "series", "games", "wins", "losses", "win_rate", "points_for", "points_against", "margin", "ppg", "rpg", "apg", "fg_pct", "impact", "estimated"])


def coverage_detail(games):
    result = games.copy()
    result["player_known"] = result[[f"player_{s}" for s in STATS]].notna().sum(axis=1)
    result["companion_known"] = result[[f"companion_{s}" for s in STATS]].notna().sum(axis=1)
    result["rival_known"] = result[[f"rival_{s}" for s in STATS]].notna().sum(axis=1)
    result["complete"] = (result.player_known.eq(len(STATS)) & result.companion_known.eq(len(STATS)) & result.rival_known.eq(len(STATS))
                          & result.companion_name.notna() & result.rival_name.notna() & result.venue.ne("Não informado"))
    return result


def coverage_summary(games):
    data = coverage_detail(games)
    rows = []
    for (season, phase), group in data.groupby(["season", "phase"], sort=False):
        rows.append({"season": season, "phase": phase, "games": len(group), "venue_known": int(group.venue.ne("Não informado").sum()),
                     "mode_known": int(group['mode'].ne(UNKNOWN).sum()), "player_complete": int(group.player_known.eq(len(STATS)).sum()),
                     "companion_named": int(group.companion_name.notna().sum()), "rival_named": int(group.rival_name.notna().sum()),
                     "complete": int(group.complete.sum()), "estimated": int(group.origin.eq("Estimado").sum()),
                     "reconstructed": int(group.origin.str.startswith("Reconstruído").sum()),
                     "gaps": len(set(range(1, int(group.game.max()) + 1)) - set(group.game))})
    return pd.DataFrame(rows)


SCOUT_COLUMNS = ["season", "report", "reported_at", "report_phase", "regular_games", "playoff_games", "regular_record", "total_record", "margin", "score", "grade", "title_score", "mvp_score", "dpoy_score", "goals_score", "confidence"]
SCORES = ["score", "title_score", "mvp_score", "dpoy_score", "goals_score", "confidence"]


def validate_scouts(scouts):
    if not set(SCOUT_COLUMNS).issubset(scouts.columns):
        raise ValueError("Campos do histórico de Scouts ausentes.")
    scouts = scouts[SCOUT_COLUMNS].copy()
    if scouts.empty:
        return scouts
    if scouts.isna().any().any() or not valid_seasons(scouts.season):
        raise ValueError("Identificação ou valores do Scout ausentes/inválidos.")
    for column in ["report", "regular_games", "playoff_games", "margin", *SCORES]:
        scouts[column] = pd.to_numeric(scouts[column], errors="raise")
    for column, maximum in [("regular_games", 82), ("playoff_games", 28), *[(c, 100) for c in SCORES]]:
        if not scouts[column].between(0, maximum).all():
            raise ValueError(f"Valor de Scout inválido: {column}")
    for col in ["report", "regular_games", "playoff_games"]:
        if (scouts[col] % 1 != 0).any() or (col == "report" and scouts[col].lt(1).any()):
            raise ValueError(f"Identificador de Scout inválido: {col}")
        scouts[col] = scouts[col].astype(int)
    if scouts.duplicated(["season", "report"]).any() or scouts.margin.isin([float('inf'), float('-inf')]).any():
        raise ValueError("Scout duplicado ou margem inválida.")
    if pd.to_datetime(scouts.reported_at, format="%Y-%m-%d %H:%M", errors="coerce").isna().any():
        raise ValueError("Data de Scout inválida.")
    return scouts.sort_values(["season", "report"]).reset_index(drop=True)


def load_scouts(root=ROOT):
    p = Path(root) / "scout_history.csv"
    return validate_scouts(pd.read_csv(p)) if p.exists() else pd.DataFrame(columns=SCOUT_COLUMNS)


def scout_outcomes(scouts, games, awards):
    rows = []
    for row in scouts.itertuples(index=False):
        season_games = games[games.season.eq(row.season)]
        regular = season_games[season_games.phase.eq(PHASES[0])]
        playoffs = season_games[season_games.phase.eq(PHASES[1])]
        checkpoint = pd.concat([regular[regular.game.le(row.regular_games)], playoffs[playoffs.game.le(row.playoff_games)]])
        later = pd.concat([regular[regular.game.gt(row.regular_games)], playoffs[playoffs.game.gt(row.playoff_games)]])
        declared = row.regular_games + row.playoff_games
        complete = len(checkpoint) == declared
        results = team_summary(checkpoint)
        record = f"{results['wins']}–{results['losses']}"
        later_stats = team_summary(later)
        status = ("Amostra incompleta" if not complete else "Recorde divergente" if record.replace('–','-') != str(row.total_record).replace('–','-') else "Recorde reconciliado")
        won = awards[awards.season.eq(row.season)].set_index("award").status.to_dict()
        rows.append({**row._asdict(), "checkpoint": declared, "record_actual": record if complete else None, "check_status": status,
                     "estimated": int(checkpoint.origin.eq("Estimado").sum()), "later_games": len(later),
                     "later_record": f"{later_stats['wins']}–{later_stats['losses']}" if len(later) else None,
                     "later_margin": later_stats['margin'], "title_result": won.get("Campeão da NBA", "Não registrado"),
                     "mvp_result": won.get("MVP", "Não registrado"), "dpoy_result": won.get("DPOY", "Não registrado")})
    return pd.DataFrame(rows)


EVENT_COLUMNS = ["season", "phase", "game", "category", "event", "source"]
EVENT_TYPES = ["Jogo marcante", "Lesão", "Troca", "Conquista", "Outro"]


def load_events(games, root=ROOT):
    path = Path(root) / "events.csv"
    if not path.exists():
        return pd.DataFrame(columns=EVENT_COLUMNS)
    return validate_events(pd.read_csv(path), games)


def validate_events(events, games):
    if not set(EVENT_COLUMNS).issubset(events.columns):
        raise ValueError("Campos de eventos ausentes.")
    events = events[EVENT_COLUMNS].copy()
    if not valid_seasons(events.season) or events[["category", "event", "source"]].isna().any().any() or not events.category.isin(EVENT_TYPES).all():
        raise ValueError("Evento inválido.")
    events["game"] = pd.to_numeric(events.game, errors="raise")
    if any(events[col].astype("string").str.strip().eq("").any() for col in ("event", "source")) or events.duplicated(EVENT_COLUMNS).any():
        raise ValueError("Evento vazio ou duplicado.")
    for row in events.itertuples(index=False):
        if pd.notna(row.game) and not ((games.season.eq(row.season) & games.phase.eq(row.phase) & games.game.eq(row.game)).any()):
            raise ValueError("Evento vinculado a partida inexistente.")
        if pd.notna(row.phase) and row.phase not in PHASES:
            raise ValueError("Fase do evento inválida.")
    return events


def save_context(frame, path, expected):
    """Somente para o atualizador local: backup, verificação da prévia e troca atômica."""
    path = Path(path)
    before = path.read_bytes() if path.exists() else b""
    if before != expected:
        raise ValueError("O arquivo mudou desde a prévia. Reabra o atualizador e confira novamente.")
    backup_dir = path.parent.parent / "data" / "career_backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"{path.stem}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.csv"
    backup.write_bytes(before)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".context_", suffix=".tmp", delete=False) as f:
            temp = Path(f.name)
            f.write(frame.to_csv(index=False, lineterminator="\n").encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        if (path.read_bytes() if path.exists() else b"") != expected:
            raise ValueError("O arquivo mudou durante a gravação; nada foi substituído.")
        os.replace(temp, path)
    finally:
        if temp is not None and temp.exists():
            temp.unlink()
    return backup


SCOUT_EXPORT_HEADERS = ["Temporada", "Relatório #", "Data / Hora", "Fase", "GP Reg", "GP Playoffs", "Record Reg", "Record Total", "Margem média", "Nota Scout", "Grade", "Prontidão Título", "Prontidão MVP", "Prontidão DPOY", "Metas médias", "Confiança"]


def scout_export(content):
    """Importa apenas A:P do CSV BD Scout; jamais copia Q:V ou textos privados."""
    if len(content) > 5_000_000:
        raise ValueError("Exporte apenas a aba BD Scout (até 5 MB).")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV do Scout precisa estar em UTF-8.") from exc
    rows = None
    for delimiter in (",", ";", "\t"):
        candidate = list(csv.reader(io.StringIO(text), delimiter=delimiter))
        if candidate and candidate[0][:16] == SCOUT_EXPORT_HEADERS:
            rows = candidate[1:]
            break
    if rows is None:
        raise ValueError("Cabeçalhos do BD Scout não identificados.")
    parsed = []
    for row in rows:
        if not any(row[:16]):
            continue
        if len(row) < 16:
            raise ValueError("Checkpoint de Scout incompleto.")
        r = dict(zip(SCOUT_COLUMNS, row[:16]))
        r["reported_at"] = datetime.strptime(r["reported_at"], "%d/%m/%Y %H:%M").strftime("%Y-%m-%d %H:%M")
        for column in ["report", "regular_games", "playoff_games", "margin", *SCORES]:
            r[column] = str(r[column]).replace(",", ".")
        parsed.append(r)
    return validate_scouts(pd.DataFrame(parsed, columns=SCOUT_COLUMNS))


def merge_scouts(original, incoming):
    """Histórico imutável: novas chaves podem entrar; alterações antigas exigem revisão manual."""
    keys = ["season", "report"]
    old = original.set_index(keys)
    fresh = incoming.set_index(keys)
    for key in old.index.intersection(fresh.index):
        if not old.loc[key].equals(fresh.loc[key]):
            # Igualdade célula a célula tolera dtype numérico diferente sem alterar o valor.
            if not all(a == b for a, b in zip(old.loc[key], fresh.loc[key])):
                raise ValueError(f"Scout {key[0]} #{key[1]} diverge do arquivo histórico; revise a fonte.")
    additions = fresh.loc[~fresh.index.isin(old.index)].reset_index()
    return validate_scouts(pd.concat([original, additions], ignore_index=True)), additions


def timeline_events(games, awards, events):
    # A origem estimada não entra nos eventos derivados de marcas; prêmios são confirmados à parte.
    known = games[~games.origin.eq("Estimado")]
    board = record_board(known)
    rows = []
    for (season, phase, game), group in board.groupby(KEY, sort=False):
        marks = "; ".join(f"{r.indicator}: {r.value:g}" for r in group.itertuples(index=False))
        actual = known[known.season.eq(season) & known.phase.eq(phase) & known.game.eq(game)].iloc[0]
        rows.append({"season": season, "phase": phase, "game": game, "category": "Jogo marcante", "event": f"vs. {actual.opponent} · {marks}", "source": f"Recorde registrado ({actual.origin})"})
    for row in awards[awards.status.eq("Conquistado")].itertuples(index=False):
        rows.append({"season": row.season, "phase": None, "game": None, "category": "Conquista", "event": row.award, "source": "Sala de troféus"})
    result = pd.concat([pd.DataFrame(rows, columns=EVENT_COLUMNS), events], ignore_index=True)
    result["_phase"] = result.phase.map(dict(zip(PHASES, range(len(PHASES)))))
    return result.sort_values(["season", "_phase", "game"], na_position="last", kind="stable").drop(columns="_phase")
