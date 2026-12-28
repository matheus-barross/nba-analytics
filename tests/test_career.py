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
        self.assertGreaterEqual(len(self.games), 201)
        results = season_summary(self.games)
        archived = results[results.season.eq("2003-04")]
        self.assertEqual(list(zip(archived.games, archived.wins, archived.losses)), [(82, 75, 7), (17, 16, 1)])
        second = results[results.season.eq("2004-05")]
        self.assertEqual(list(zip(second.games, second.wins, second.losses)), [(82, 77, 5), (20, 16, 4)])
        self.assertEqual(results.games.sum(), len(self.games))
        self.assertEqual(team_summary(self.games)["wins"], int(self.games.team_points.gt(self.games.opp_points).sum()))
        self.assertTrue((results.games == results.wins + results.losses).all())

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
        self.assertEqual(len(regular), 82)
        for stat in ("points", "rebounds", "assists", "blocks"):
            values = regular[f"player_{stat}"].dropna()
            self.assertAlmostEqual(stats[stat], values.sum() / len(values))
        paired = regular.dropna(subset=["player_fgm", "player_fga"])
        self.assertAlmostEqual(stats["fg_pct"], 100 * paired.player_fgm.sum() / paired.player_fga.sum())

    def test_kobe_score_matches_registered_highlights(self):
        current = self.games[self.games.season.eq("2004-05")]
        ranked = highlight_ranking(current, "companion")
        kobe = ranked[ranked.name.eq("Kobe Bryant")].iloc[0]
        matches = current[current.companion_name.eq("Kobe Bryant")]
        self.assertEqual(kobe.games, len(matches))
        self.assertAlmostEqual(kobe.score, matches.companion_impact.mean() * len(matches) ** 0.5)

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
        earned = self.awards[self.awards.status.eq("Conquistado") & self.awards.season.eq("2003-04")]
        self.assertEqual(earned.award.value_counts().loc[["Campeão da NBA", "MVP", "DPOY", "ROY", "MVP das Finais"]].tolist(), [1, 1, 1, 1, 1])

    def test_ui_filters_and_comparisons(self):
        app = AppTest.from_file(str(ROOT / "career_app.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="filter_season").set_value("2004-05").run()
        app.selectbox(key="filter_phase").set_value("Playoffs").run()
        self.assertEqual(len(app.exception), 0)
        playoffs = self.games[self.games.season.eq("2004-05") & self.games.phase.eq("Playoffs")]
        self.assertEqual(app.metric[0].value, str(len(playoffs)))
        app.selectbox(key="rival_choice").set_value(playoffs.rival_name.dropna().iloc[0]).run()
        self.assertEqual(len(app.exception), 0)
        absent = sorted(set(self.games.opponent) - set(playoffs.opponent))[0]
        app.selectbox(key="filter_opponent").set_value(absent).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any("Nenhuma partida" in box.value for box in app.info))


if __name__ == "__main__":
    unittest.main()
