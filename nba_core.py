"""Regras e persistência do NBA Analytics, independentes da interface."""

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3


PHASES = ("Temporada regular", "Playoffs")
VENUES = ("Casa", "Fora", "Não informado")


@dataclass(frozen=True)
class Game:
    phase: str
    number: int
    opponent: str
    venue: str
    points_for: int
    points_against: int

    @property
    def won(self) -> bool:
        return self.points_for > self.points_against

    @property
    def margin(self) -> int:
        return self.points_for - self.points_against


@dataclass(frozen=True)
class Summary:
    games: int
    wins: int
    losses: int
    win_pct: float
    avg_for: float
    avg_against: float
    avg_margin: float


def validate_game(game: Game) -> None:
    if game.phase not in PHASES:
        raise ValueError("Fase inválida.")
    max_number = 82 if game.phase == PHASES[0] else 28
    if type(game.number) is not int or not 1 <= game.number <= max_number:
        raise ValueError(f"O número do jogo deve estar entre 1 e {max_number}.")
    if not game.opponent.strip():
        raise ValueError("Informe o adversário.")
    if game.venue not in VENUES:
        raise ValueError("Mando de quadra inválido.")
    for points in (game.points_for, game.points_against):
        if type(points) is not int or points < 0:
            raise ValueError("Os placares devem ser números inteiros não negativos.")
    if game.points_for == game.points_against:
        raise ValueError("Uma partida concluída não pode terminar empatada.")


def summarize(games: list[Game]) -> Summary:
    total = len(games)
    if total == 0:
        return Summary(0, 0, 0, 0.0, 0.0, 0.0, 0.0)
    wins = sum(game.won for game in games)
    return Summary(
        games=total,
        wins=wins,
        losses=total - wins,
        win_pct=wins / total * 100,
        avg_for=sum(game.points_for for game in games) / total,
        avg_against=sum(game.points_against for game in games) / total,
        avg_margin=sum(game.margin for game in games) / total,
    )


def initialize_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS games (
                phase TEXT NOT NULL CHECK (phase IN ('Temporada regular', 'Playoffs')),
                number INTEGER NOT NULL CHECK (number BETWEEN 1 AND 82),
                opponent TEXT NOT NULL CHECK (length(trim(opponent)) > 0),
                venue TEXT NOT NULL CHECK (venue IN ('Casa', 'Fora', 'Não informado')),
                points_for INTEGER NOT NULL CHECK (points_for >= 0),
                points_against INTEGER NOT NULL CHECK (points_against >= 0),
                CHECK (phase != 'Playoffs' OR number <= 28),
                CHECK (points_for != points_against),
                PRIMARY KEY (phase, number)
            )
        """)


def add_game(db_path: Path, game: Game) -> None:
    add_games(db_path, [game])


def add_games(db_path: Path, games: list[Game]) -> None:
    """Insere todos os jogos em uma única transação, sem importação parcial."""
    for game in games:
        validate_game(game)
    initialize_db(db_path)
    try:
        with closing(sqlite3.connect(db_path)) as conn, conn:
            conn.executemany("""
                INSERT INTO games (phase, number, opponent, venue, points_for, points_against)
                VALUES (?, ?, ?, ?, ?, ?)
            """, [(game.phase, game.number, game.opponent.strip(), game.venue,
                    game.points_for, game.points_against) for game in games])
    except sqlite3.IntegrityError as exc:
        raise ValueError("Já existe um jogo com esse número nessa fase.") from exc


def list_games(db_path: Path) -> list[Game]:
    initialize_db(db_path)
    with closing(sqlite3.connect(db_path)) as conn:
        rows = conn.execute("""
            SELECT phase, number, opponent, venue, points_for, points_against
            FROM games
            ORDER BY CASE WHEN phase = 'Temporada regular' THEN 0 ELSE 1 END, number
        """).fetchall()
    return [Game(*row) for row in rows]


def delete_game(db_path: Path, phase: str, number: int) -> bool:
    initialize_db(db_path)
    with closing(sqlite3.connect(db_path)) as conn, conn:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.execute("DELETE FROM games WHERE phase = ? AND number = ?", (phase, number))
        return cursor.rowcount == 1
