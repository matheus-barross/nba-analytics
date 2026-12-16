"""Importa as partidas históricas de um CSV local para o SQLite."""

import csv
from pathlib import Path

from nba_core import Game, add_games, list_games, summarize

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "data" / "season_2003-04.csv"
DB_PATH = ROOT / "data" / "games_2003-04.db"


def load_csv(path: Path) -> list[Game]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        return [Game(row["phase"], int(row["number"]), row["opponent"], row["venue"],
                     int(row["points_for"]), int(row["points_against"]))
                for row in csv.DictReader(file)]


if __name__ == "__main__":
    games = load_csv(CSV_PATH)
    add_games(DB_PATH, games)
    result = summarize(list_games(DB_PATH))
    print(f"Importados: {len(games)} jogos. Total: {result.games} | "
          f"Vitórias: {result.wins} | Derrotas: {result.losses}")
