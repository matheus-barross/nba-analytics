"""Cria uma cópia do banco V0.1 e importa o histórico individual na V0.2."""

import csv
from contextlib import closing
from pathlib import Path
import sqlite3

from player_core import PlayerStats, add_player_stats, list_player_stats

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / "data" / "player_2003-04.csv"
ORIGINAL_DB = ROOT / "data" / "games_2003-04.db"
TARGET_DB = ROOT / "data" / "games_2003-04_v02.db"


def load_player_csv(path: Path) -> list[PlayerStats]:
    def to_int(value: str) -> int | None:
        return int(value) if value.strip() else None

    with path.open(encoding="utf-8-sig", newline="") as file:
        return [PlayerStats(row["phase"], int(row["number"]),
                            *(to_int(row[field]) for field in
                              ("points", "rebounds", "assists", "fgm", "fga", "blocks", "turnovers", "steals")),
                            float(row["impact"]) if row["impact"].strip() else None)
                for row in csv.DictReader(file)]


if __name__ == "__main__":
    if not ORIGINAL_DB.exists():
        raise SystemExit("Banco V0.1 não encontrado. Execute import_history.py primeiro.")
    if not TARGET_DB.exists():
        with closing(sqlite3.connect(ORIGINAL_DB)) as source, closing(sqlite3.connect(TARGET_DB)) as target:
            source.backup(target)
    records = load_player_csv(CSV_PATH)
    add_player_stats(TARGET_DB, records)
    print(f"Importados: {len(records)} registros individuais. Total: {len(list_player_stats(TARGET_DB))}.")
