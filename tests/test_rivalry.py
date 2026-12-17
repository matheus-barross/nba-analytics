"""Reconciliação dos confrontos e filtros da V0.7, sem modificar dados."""

import unittest
from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from career_core import load_career, paired_summary
from rivalry_core import (franchise_ranking, franchise_splits, recorded_streak,
                          performance_vs_others, rival_ranking, rival_splits)


ROOT = Path(__file__).resolve().parents[1]


class RivalryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games, _ = load_career()

    def test_franchise_reconciliation(self):
        rank = franchise_ranking(self.games)
        self.assertEqual(len(rank), self.games.opponent.nunique())
        self.assertEqual(rank.games.sum(), len(self.games))
        self.assertEqual(rank.wins.sum(), int(self.games.result.eq("W").sum()))
        self.assertEqual(rank.losses.sum(), int(self.games.result.eq("L").sum()))
        self.assertTrue(rank.margin.is_monotonic_increasing)
        for row in rank.itertuples(index=False):
            group = self.games[self.games.opponent.eq(row.opponent)]
            self.assertAlmostEqual(row.margin, (group.team_points - group.opp_points).mean())

    def test_home_away_and_unknown_reconcile(self):
        splits = franchise_splits(self.games, ["venue"])
        self.assertEqual(splits.games.sum(), len(self.games))
        self.assertEqual(splits.venue_known.sum(), self.games.venue.isin(["Casa", "Fora"]).sum())
        for row in splits.itertuples(index=False):
            self.assertEqual(row.games, int(self.games.venue.eq(row.venue).sum()))
        self.assertGreater(int(self.games.venue.eq("Não informado").sum()), 0)

    def test_weighted_fg_and_nonoverlapping_baseline(self):
        name = "Dallas Mavericks"
        compare = performance_vs_others(self.games, name).set_index("stat")
        a = self.games[self.games.opponent.eq(name)]
        b = self.games[~self.games.opponent.eq(name)]
        self.assertEqual(compare.loc["margin", "selected_games"] + compare.loc["margin", "other_games"], len(self.games))
        for col, frame in [("selected", a), ("others", b)]:
            paired = frame.dropna(subset=["player_fgm", "player_fga"])
            self.assertAlmostEqual(compare.loc["player_fg_pct", col], 100 * paired.player_fgm.sum() / paired.player_fga.sum())
        self.assertAlmostEqual(compare.loc["player_points", "delta"], a.player_points.mean() - b.player_points.mean())
        without_others = performance_vs_others(a, name).set_index("stat")
        self.assertEqual(without_others.loc["player_points", "other_games"], 0)
        self.assertTrue(pd.isna(without_others.loc["player_points", "others"]))

    def test_streak_is_ordered_by_season_phase_and_game(self):
        games = pd.DataFrame({"season": ["2004-05", "2003-04", "2004-05", "2004-05", "2003-04"],
                              "phase_order": [1, 0, 0, 0, 1], "game": [1, 82, 2, 1, 4], "result": ["L", "W", "L", "W", "W"]})
        self.assertEqual(recorded_streak(games), {"last_result": "L", "last_length": 2, "longest_win": 3, "longest_loss": 2})
        self.assertEqual(recorded_streak(games.iloc[:0])["last_length"], 0)

    def test_rivals_count_only_recorded_highlights(self):
        rank = rival_ranking(self.games)
        self.assertEqual(rank.games.sum(), self.games.rival_name.notna().sum())
        self.assertEqual(rank.losses.sum(), int((self.games.rival_name.notna() & self.games.result.eq("L")).sum()))
        name = "Dirk Nowitzki"
        matches = self.games[self.games.rival_name.eq(name)]
        row = rank[rank.name.eq(name)].iloc[0]
        paired = paired_summary(matches, "rival").set_index("stat")
        self.assertEqual(row.paired_points, paired.loc["points", "games"])
        self.assertAlmostEqual(row.points_delta, paired.loc["points", "player"] - paired.loc["points", "other"])
        self.assertAlmostEqual(row.impact_delta, paired.loc["impact", "player"] - paired.loc["impact", "other"])

    def test_paired_splits_use_identical_games_for_each_stat(self):
        matches = self.games[self.games.rival_name.eq("Dirk Nowitzki")]
        splits = rival_splits(matches, ["season", "phase", "opponent"])
        self.assertEqual(splits.games.sum(), len(matches))
        self.assertEqual(splits.n_points.sum(), matches.dropna(subset=["player_points", "rival_points"]).shape[0])
        for row in splits.itertuples(index=False):
            group = matches[matches.season.eq(row.season) & matches.phase.eq(row.phase) & matches.opponent.eq(row.opponent)]
            paired = paired_summary(group, "rival").set_index("stat")
            self.assertEqual(row.n_fg_pct, paired.loc["fg_pct", "games"])
            self.assertAlmostEqual(row.player_fg_pct, paired.loc["fg_pct", "player"])
            self.assertAlmostEqual(row.rival_fg_pct, paired.loc["fg_pct", "other"])

    def test_missing_and_empty_samples_are_safe(self):
        empty = self.games.iloc[:0]
        self.assertTrue(franchise_ranking(empty).empty)
        self.assertTrue(rival_ranking(empty).empty)
        self.assertTrue(rival_splits(empty, ["season"]).empty)
        # Record with one known athlete stat and one missing must not create a comparison.
        game = self.games[self.games.rival_name.notna()].iloc[[0]].copy()
        game.loc[:, "rival_points"] = float("nan")
        result = rival_splits(game, ["season"]).iloc[0]
        self.assertEqual(result.n_points, 0)
        self.assertTrue(pd.isna(result.player_points))

    def test_new_tab_and_filters(self):
        app = AppTest.from_file(str(ROOT / "career_app.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="filter_season").set_value("Todas").run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="franchise_choice").set_value("Dallas Mavericks").run()
        self.assertEqual(len(app.exception), 0)
        metrics = {m.label: m.value for m in app.metric}
        self.assertEqual(metrics["Confrontos"], str(int(self.games.opponent.eq("Dallas Mavericks").sum())))
        app.selectbox(key="rival_choice").set_value("Dirk Nowitzki").run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="rival_ranking").set_value("Menor vantagem de pontos (pareado)").run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="franchise_order").set_value("Mais confrontos").run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="filter_opponent").set_value("Dallas Mavericks").run()
        self.assertEqual(len(app.exception), 0)
        app.selectbox(key="filter_venue").set_value("Fora").run()
        self.assertEqual(len(app.exception), 0)
        scope = self.games[self.games.venue.eq("Fora")]
        metrics = {m.label: m.value for m in app.metric}
        self.assertEqual(metrics["Partidas no recorte"], str(len(scope)))
        self.assertEqual(metrics["Confrontos"], str(int(scope.opponent.eq("Dallas Mavericks").sum())))


if __name__ == "__main__":
    unittest.main()
