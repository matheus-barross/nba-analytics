"""Entrada da demonstração hospedada; não abre nem grava bancos SQLite."""

from pathlib import Path

from app import render_app
from import_history import load_csv
from import_player_history import load_player_csv
from nba_core import validate_game
from player_core import validate_player


def load_demo_data(root: Path):
    games = load_csv(root / "games.csv")
    stats = load_player_csv(root / "player_stats.csv")
    for game in games:
        validate_game(game)
    for record in stats:
        validate_player(record)
    game_keys = {(game.phase, game.number): game for game in games}
    player_records = {record.key: record for record in stats}
    if len(game_keys) != len(games) or len(player_records) != len(stats):
        raise ValueError("O conjunto de demonstração contém jogos duplicados.")
    if set(game_keys) != set(player_records):
        raise ValueError("Os jogos e as estatísticas individuais não coincidem.")
    for key, record in player_records.items():
        if record.points is not None and record.points > game_keys[key].points_for:
            raise ValueError("Existe uma pontuação individual superior à pontuação coletiva.")
    return games, player_records


if __name__ == "__main__":
    games, records = load_demo_data(Path(__file__).resolve().parent / "demo_data")
    render_app(games, records)
