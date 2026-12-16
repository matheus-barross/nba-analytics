"""Estatísticas individuais, vinculadas ao jogo pelo par fase/número."""

from contextlib import closing
from dataclasses import dataclass
import math
from pathlib import Path
import sqlite3

from nba_core import Game, PHASES, add_game, initialize_db, validate_game


COUNT_FIELDS = ("points", "rebounds", "assists", "fgm", "fga", "blocks", "turnovers", "steals")
STAT_FIELDS = (*COUNT_FIELDS, "impact")


@dataclass(frozen=True)
class PlayerStats:
    phase: str
    number: int
    points: int | None = None
    rebounds: int | None = None
    assists: int | None = None
    fgm: int | None = None
    fga: int | None = None
    blocks: int | None = None
    turnovers: int | None = None
    steals: int | None = None
    impact: float | None = None

    @property
    def key(self) -> tuple[str, int]:
        return self.phase, self.number

    @property
    def fg_pct(self) -> float | None:
        if self.fgm is None or self.fga is None or self.fga == 0:
            return None
        return self.fgm / self.fga * 100


@dataclass(frozen=True)
class PlayerSummary:
    games: int
    averages: dict[str, float | None]
    counts: dict[str, int]
    fg_pct: float | None
    fg_games: int


def validate_player(stats: PlayerStats) -> None:
    limit = 82 if stats.phase == PHASES[0] else 28
    if stats.phase not in PHASES or type(stats.number) is not int or not 1 <= stats.number <= limit:
        raise ValueError("Partida inválida para o registro individual.")
    for field in COUNT_FIELDS:
        value = getattr(stats, field)
        if value is not None and (type(value) is not int or value < 0):
            raise ValueError(f"Valor inválido para {field}.")
    if stats.fgm is not None and stats.fga is not None and stats.fgm > stats.fga:
        raise ValueError("Arremessos convertidos não podem superar os tentados.")
    if stats.impact is not None and (type(stats.impact) not in (int, float) or not math.isfinite(stats.impact)):
        raise ValueError("Impacto deve ser um número finito.")
    if all(getattr(stats, field) is None for field in STAT_FIELDS):
        raise ValueError("Informe ao menos uma estatística individual.")


def summarize_player(records: list[PlayerStats]) -> PlayerSummary:
    averages = {}
    counts = {}
    for field in STAT_FIELDS:
        valid = [getattr(record, field) for record in records if getattr(record, field) is not None]
        counts[field] = len(valid)
        averages[field] = sum(valid) / len(valid) if valid else None
    paired = [record for record in records if record.fgm is not None and record.fga is not None]
    attempts = sum(record.fga for record in paired)
    converted = sum(record.fgm for record in paired)
    return PlayerSummary(len(records), averages, counts,
                         converted / attempts * 100 if attempts else None, len(paired))


def initialize_player_db(db_path: Path) -> None:
    initialize_db(db_path)
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS player_stats (
                phase TEXT NOT NULL,
                number INTEGER NOT NULL,
                points INTEGER CHECK (points >= 0),
                rebounds INTEGER CHECK (rebounds >= 0),
                assists INTEGER CHECK (assists >= 0),
                fgm INTEGER CHECK (fgm >= 0),
                fga INTEGER CHECK (fga >= 0),
                blocks INTEGER CHECK (blocks >= 0),
                turnovers INTEGER CHECK (turnovers >= 0),
                steals INTEGER CHECK (steals >= 0),
                impact REAL,
                CHECK (fgm <= fga),
                PRIMARY KEY (phase, number),
                FOREIGN KEY (phase, number) REFERENCES games (phase, number) ON DELETE CASCADE
            )
        """)


def _insert_players(conn: sqlite3.Connection, records: list[PlayerStats]) -> None:
    conn.executemany("""
        INSERT INTO player_stats (phase, number, points, rebounds, assists, fgm, fga,
                                  blocks, turnovers, steals, impact)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, [(record.phase, record.number, *(getattr(record, field) for field in STAT_FIELDS))
          for record in records])


def add_player_stats(db_path: Path, records: list[PlayerStats]) -> None:
    for record in records:
        validate_player(record)
    initialize_player_db(db_path)
    try:
        with closing(sqlite3.connect(db_path)) as conn, conn:
            conn.execute("PRAGMA foreign_keys = ON")
            parents = {(p, n): points for p, n, points in conn.execute("SELECT phase, number, points_for FROM games")}
            for record in records:
                if record.key not in parents:
                    raise ValueError(f"Jogo não encontrado: {record.phase} {record.number}.")
                if record.points is not None and record.points > parents[record.key]:
                    raise ValueError(f"Pontos individuais superiores ao placar da equipe: {record.phase} {record.number}.")
            _insert_players(conn, records)
    except sqlite3.IntegrityError as exc:
        raise ValueError("Já existem estatísticas individuais para um dos jogos.") from exc


def list_player_stats(db_path: Path) -> dict[tuple[str, int], PlayerStats]:
    initialize_player_db(db_path)
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute("""
            SELECT phase, number, points, rebounds, assists, fgm, fga, blocks, turnovers, steals, impact
            FROM player_stats
        """).fetchall()
    return {record.key: record for record in (PlayerStats(*row) for row in rows)}


def register_game(db_path: Path, game: Game, stats: PlayerStats | None = None) -> None:
    """Registra o placar e, opcionalmente, o jogador na mesma transação."""
    if stats is None:
        add_game(db_path, game)
        return
    validate_game(game)
    validate_player(stats)
    if stats.key != (game.phase, game.number):
        raise ValueError("As estatísticas individuais precisam pertencer ao jogo informado.")
    if stats.points is not None and stats.points > game.points_for:
        raise ValueError("Os pontos do jogador não podem superar o placar da equipe.")
    initialize_player_db(db_path)
    try:
        with closing(sqlite3.connect(db_path)) as conn, conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("""
                INSERT INTO games (phase, number, opponent, venue, points_for, points_against)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (game.phase, game.number, game.opponent.strip(), game.venue,
                  game.points_for, game.points_against))
            _insert_players(conn, [stats])
    except sqlite3.IntegrityError as exc:
        raise ValueError("Já existe um jogo com esse número nessa fase.") from exc
