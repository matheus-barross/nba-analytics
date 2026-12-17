"""Reconciliação do snapshot e testes das métricas de carreira."""
from pathlib import Path
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

from career_core import (load_career, team_summary, player_summary, highlight_ranking,
                         paired_summary, season_summary)
from demo_app import load_demo_data


ROOT = Path(__file__).resolve().parents[1]


class CareerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games, cls.awards = load_career()

    def test_campaigns_and_scores(self):
        self.assertEqual(len(self.games), 185)
        results = season_summary(self.games)
        self.assertEqual(list(zip(results.games, results.wins, results.losses)),
                         [(82, 75, 7), (17, 16, 1), (82, 77, 5), (4, 4, 0)])
        self.assertEqual(team_summary(self.games)["wins"], 172)
        current_playoffs = self.games[self.games.season.eq("2004-05") & self.games.phase.eq("Playoffs")]
        self.assertEqual(set(current_playoffs.opponent), {"Dallas Mavericks"})
        self.assertEqual(list(current_playoffs.venue), ["Fora", "Fora", "Casa", "Casa"])

    def test_prior_demo_reconciliation(self):
        old, stats = load_demo_data(ROOT / "demo_data")
        indexed = self.games[self.games.season.eq("2003-04")].set_index(["phase", "game"])
        for game in old:
            row = indexed.loc[(game.phase, game.number)]
            self.assertEqual((row.opponent, row.venue, row.team_points, row.opp_points),
                             (game.opponent, game.venue, game.points_for, game.points_against))
        for key, record in stats.items():
            for stat in ["points", "rebounds", "assists", "fgm", "fga", "blocks", "turnovers", "steals", "impact"]:
                actual = indexed.loc[key, f"player_{stat}"]
                self.assertEqual(None if pd.isna(actual) else actual, getattr(record, stat))

    def test_current_regular_player(self):
        regular = self.games[self.games.season.eq("2004-05") & self.games.phase.eq("Temporada regular")]
        stats = player_summary(regular)
        self.assertAlmostEqual(stats["points"], 3167 / 82)
        self.assertAlmostEqual(stats["rebounds"], 1210 / 82)
        self.assertAlmostEqual(stats["assists"], 1145 / 82)
        self.assertAlmostEqual(stats["fg_pct"], 1466 / 2092 * 100)
        self.assertAlmostEqual(stats["blocks"], 724 / 82)
        self.assertTrue(pd.isna(regular.iloc[-1].rival_name))

    def test_kobe_score_matches_source(self):
        ranked = highlight_ranking(self.games[self.games.season.eq("2004-05")], "companion")
        kobe = ranked.iloc[0]
        self.assertEqual(kobe["name"], "Kobe Bryant")
        self.assertEqual(kobe.games, 73)
        self.assertAlmostEqual(kobe.score, 342.5, places=1)

    def test_comparison_uses_only_common_observations(self):
        matches = self.games[self.games.rival_name.eq("Elton Brand")]
        compared = paired_summary(matches, "rival").set_index("stat")
        complete = matches.dropna(subset=["player_impact", "rival_impact"])
        self.assertLess(len(complete), len(matches))
        self.assertEqual(compared.loc["impact", "games"], len(complete))
        if len(complete):
            self.assertAlmostEqual(compared.loc["impact", "player"], complete.player_impact.mean())
        fg = matches.dropna(subset=["player_fgm", "player_fga", "rival_fgm", "rival_fga"])
        self.assertEqual(compared.loc["fg_pct", "games"], len(fg))
        self.assertAlmostEqual(compared.loc["fg_pct", "other"], fg.rival_fgm.sum() / fg.rival_fga.sum() * 100)

    def test_confirmed_trophies(self):
        earned = self.awards[self.awards.status.eq("Conquistado")]
        self.assertEqual(earned.award.value_counts().loc[["Campeão da NBA", "MVP", "DPOY", "ROY", "MVP das Finais"]].tolist(), [1, 2, 2, 1, 1])
        self.assertEqual(len(self.awards[self.awards.status.eq("Em disputa")]), 2)
        self.assertEqual(self.games.player_impact.max(), 163.2)

    def test_ui_filters_and_comparisons(self):
        app = AppTest.from_file(str(ROOT / "career_app.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="filter_phase").set_value("Playoffs").run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(app.metric[0].value, "4")
        app.selectbox(key="rival_choice").set_value("Dirk Nowitzki").run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="filter_opponent").set_value("Milwaukee Bucks").run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("Nenhuma partida" in box.value for box in app.info))


if __name__ == "__main__":
    unittest.main()
