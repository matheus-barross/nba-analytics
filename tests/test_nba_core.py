from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from nba_core import Game, add_game, add_games, delete_game, list_games, summarize, validate_game


class GameTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.db = Path(self.temp_dir.name) / "test.db"
        self.win = Game("Temporada regular", 1, "Denver", "Casa", 102, 76)
        self.loss = Game("Temporada regular", 2, "Phoenix", "Fora", 80, 90)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_empty_summary(self):
        self.assertEqual(summarize([]).games, 0)
        self.assertEqual(summarize([]).win_pct, 0)

    def test_summary(self):
        result = summarize([self.win, self.loss])
        self.assertEqual((result.games, result.wins, result.losses), (2, 1, 1))
        self.assertEqual(result.win_pct, 50)
        self.assertEqual(result.avg_for, 91)
        self.assertEqual(result.avg_against, 83)
        self.assertEqual(result.avg_margin, 8)

    def test_persistence(self):
        add_game(self.db, self.loss)
        add_game(self.db, self.win)
        self.assertEqual(list_games(self.db), [self.win, self.loss])

    def test_duplicate_number_same_phase(self):
        add_game(self.db, self.win)
        with self.assertRaises(ValueError):
            add_game(self.db, self.win)
        self.assertEqual(len(list_games(self.db)), 1)

    def test_same_number_in_other_phase(self):
        add_game(self.db, self.win)
        playoff = Game("Playoffs", 1, "Phoenix", "Casa", 100, 90)
        add_game(self.db, playoff)
        self.assertEqual(len(list_games(self.db)), 2)

    def test_unknown_venue(self):
        unknown = Game("Temporada regular", 1, "Denver", "Não informado", 102, 76)
        add_game(self.db, unknown)
        self.assertEqual(list_games(self.db), [unknown])

    def test_bulk_import_atomic(self):
        add_game(self.db, self.win)
        with self.assertRaises(ValueError):
            add_games(self.db, [self.loss, self.win])
        self.assertEqual(list_games(self.db), [self.win])

    def test_invalid_games(self):
        invalid = [
            Game("Temporada regular", 1, "", "Casa", 102, 76),
            Game("Temporada regular", 83, "Denver", "Casa", 102, 76),
            Game("Playoffs", 29, "Denver", "Casa", 102, 76),
            Game("Temporada regular", 1, "Denver", "Casa", 80, 80),
            Game("Temporada regular", 1, "Denver", "Casa", -1, 80),
            Game("Incorreta", 1, "Denver", "Casa", 102, 76),
            Game("Temporada regular", 1, "Denver", "Neutro", 102, 76),
        ]
        for game in invalid:
            with self.subTest(game=game), self.assertRaises(ValueError):
                validate_game(game)

    def test_delete(self):
        add_game(self.db, self.win)
        self.assertTrue(delete_game(self.db, self.win.phase, self.win.number))
        self.assertFalse(delete_game(self.db, self.win.phase, self.win.number))
        self.assertEqual(list_games(self.db), [])


if __name__ == "__main__":
    unittest.main()
