from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from nba_core import Game, add_game, delete_game, list_games
from player_core import PlayerStats, add_player_stats, list_player_stats, register_game, summarize_player


class PlayerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = TemporaryDirectory()
        self.db = Path(self.temp_dir.name) / "test.db"
        self.game = Game("Temporada regular", 1, "Denver", "Casa", 100, 80)
        self.stats = PlayerStats("Temporada regular", 1, 30, 8, 6, 10, 20, None, 2, 1, 45.0)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_weighted_field_goal_and_missing_values(self):
        second = PlayerStats("Temporada regular", 2, 10, 4, 2, 1, 2, 4)
        result = summarize_player([self.stats, second])
        self.assertAlmostEqual(result.fg_pct, 50.0)
        self.assertEqual(result.averages["points"], 20)
        self.assertEqual(result.averages["blocks"], 4)
        self.assertEqual(result.counts["blocks"], 1)
        unequal = PlayerStats("Temporada regular", 3, fgm=1, fga=5)
        result = summarize_player([self.stats, unequal])
        self.assertAlmostEqual(result.fg_pct, 44.0)

    def test_empty_and_zero_attempts(self):
        self.assertIsNone(summarize_player([]).fg_pct)
        record = PlayerStats("Temporada regular", 1, points=0, fgm=0, fga=0)
        result = summarize_player([record])
        self.assertIsNone(result.fg_pct)
        self.assertEqual(result.averages["points"], 0)

    def test_register_and_cascade(self):
        register_game(self.db, self.game, self.stats)
        self.assertEqual(list_games(self.db), [self.game])
        self.assertEqual(list_player_stats(self.db), {self.stats.key: self.stats})
        delete_game(self.db, self.game.phase, self.game.number)
        self.assertEqual(list_player_stats(self.db), {})

    def test_invalid_stats_do_not_add_game(self):
        invalid = PlayerStats("Temporada regular", 1, points=30, fgm=21, fga=20)
        with self.assertRaises(ValueError):
            register_game(self.db, self.game, invalid)
        self.assertEqual(list_games(self.db), [])

    def test_missing_game_and_duplicate(self):
        with self.assertRaises(ValueError):
            add_player_stats(self.db, [self.stats])
        add_game(self.db, self.game)
        add_player_stats(self.db, [self.stats])
        with self.assertRaises(ValueError):
            add_player_stats(self.db, [self.stats])
        self.assertEqual(len(list_player_stats(self.db)), 1)


if __name__ == "__main__":
    unittest.main()
