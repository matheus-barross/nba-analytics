"""Reconciliação dos recordes, sequências e marcos da V0.9."""

from pathlib import Path
import re
import unittest

import pandas as pd
from streamlit.testing.v1 import AppTest

from career_core import load_career
from records_core import RECORDS, career_milestones, evolution, record_board, streaks, streak_campaigns, top_games


ROOT = Path(__file__).resolve().parents[1]


class RecordsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.games, _ = load_career()

    def test_all_record_marks_match_snapshot(self):
        original = self.games.copy(deep=True)
        board = record_board(self.games)
        for column, label in RECORDS.items():
            known = self.games[column].dropna()
            rows = board[board.indicator.eq(label)]
            self.assertEqual(len(rows), int(known.eq(known.max()).sum()))
            self.assertTrue(rows.value.eq(known.max()).all())
            self.assertTrue(rows.coverage.eq(len(known)).all())
        pd.testing.assert_frame_equal(self.games, original)

    def test_top_ranking_preserves_ties_and_excludes_unknowns(self):
        sample = self.games.iloc[:5].copy()
        sample["player_points"] = [11, 10, 10, None, 7]
        ranked = top_games(sample.sample(frac=1, random_state=4), "player_points", limit=2)
        self.assertEqual(ranked.player_points.tolist(), [11, 10, 10])
        self.assertEqual(ranked["rank"].tolist(), [1, 2, 2])
        self.assertEqual(ranked.game.tolist(), sample.game.iloc[:3].tolist())
        with self.assertRaises(ValueError):
            top_games(sample, "player_points", limit=0)

    def test_sequences_break_on_gap_phase_season_and_result(self):
        frame = pd.DataFrame({"season": ["2004-05", "2003-04", "2003-04", "2003-04", "2003-04", "2003-04", "2003-04"],
                              "phase": ["Temporada regular", "Temporada regular", "Temporada regular", "Temporada regular", "Temporada regular", "Playoffs", "Playoffs"],
                              "game": [1, 1, 2, 4, 5, 1, 2], "result": ["W", "W", "W", "W", "L", "W", "W"],
                              "opponent": list("ABCDEFG")})
        runs = streaks(frame)
        self.assertEqual(runs.length.tolist(), [2, 1, 1, 2, 1])
        self.assertEqual(runs.first_game.tolist(), [1, 4, 5, 1, 1])
        self.assertEqual(runs.last_game.tolist(), [2, 4, 5, 2, 1])
        self.assertEqual(runs.result.tolist(), ["W", "W", "L", "W", "W"])
        self.assertEqual(int(runs.length.sum()), len(frame))

    def test_actual_sequences_reconcile(self):
        sequence = streaks(self.games)
        self.assertEqual(sequence.length.sum(), len(self.games))
        self.assertEqual(sequence.loc[sequence.result.eq("W"), "length"].sum(), self.games.result.eq("W").sum())
        for row in streak_campaigns(self.games).itertuples(index=False):
            group = self.games[self.games.season.eq(row.season) & self.games.phase.eq(row.phase)]
            # Uma lacuna numérica equivale a uma quebra desconhecida, nunca a uma vitória.
            outcomes = "".join(("/" if position and game != prior + 1 else "") + result
                               for position, (prior, game, result) in enumerate(zip(
                                   group.game.shift(), group.game, group.result)))
            self.assertEqual(row.longest_win, max((len(x) for x in re.findall("W+", outcomes)), default=0))
            self.assertEqual(row.longest_loss, max((len(x) for x in re.findall("L+", outcomes)), default=0))

    def test_milestones_known_totals_and_first_crossing(self):
        sample = self.games.iloc[:4].copy()
        sample["player_points"] = [600, None, 500, 1000]
        totals, events = career_milestones(sample.sample(frac=1, random_state=4))
        points = totals[totals.indicator.eq("Pontos")].iloc[0]
        self.assertEqual((points.total, points.coverage, points.next, points.remaining), (2100, 3, 3000, 900))
        marks = events[events.indicator.eq("Pontos")].sort_values("mark")
        self.assertEqual(marks.mark.tolist(), [1000, 2000])
        self.assertEqual(marks.game.tolist(), [3, 4])
        self.assertEqual(marks.accumulated.tolist(), [1100, 2100])
        sample["player_points"] = float("nan")
        totals, events = career_milestones(sample)
        self.assertTrue(pd.isna(totals[totals.indicator.eq("Pontos")].iloc[0].total))
        self.assertFalse(events.indicator.eq("Pontos").any())

    def test_actual_totals_reconcile(self):
        totals, events = career_milestones(self.games)
        totals = totals.set_index("indicator")
        self.assertEqual(totals.loc["Partidas", "total"], len(self.games))
        self.assertEqual(totals.loc["Vitórias", "total"], self.games.result.eq("W").sum())
        for name, col in [("Pontos", "player_points"), ("Rebotes", "player_rebounds"), ("Assistências", "player_assists"), ("Tocos", "player_blocks")]:
            self.assertEqual(totals.loc[name, "total"], self.games[col].sum())
            self.assertEqual(totals.loc[name, "coverage"], self.games[col].count())
            for row in events[events.indicator.eq(name)].itertuples(index=False):
                ix = self.games.index[(self.games.season.eq(row.season)) & (self.games.phase.eq(row.phase)) & (self.games.game.eq(row.game))][0]
                self.assertLess(self.games.loc[:ix-1, col].sum(), row.mark)
                self.assertGreaterEqual(self.games.loc[:ix, col].sum(), row.mark)

    def test_evolution_preserves_phase_and_weighted_fg(self):
        summary = evolution(self.games)
        self.assertEqual(summary.games.sum(), len(self.games))
        for row in summary.itertuples(index=False):
            group = self.games[self.games.season.eq(row.season) & self.games.phase.eq(row.phase)]
            paired = group.dropna(subset=["player_fgm", "player_fga"])
            self.assertAlmostEqual(row.fg_pct, 100 * paired.player_fgm.sum() / paired.player_fga.sum())
            self.assertEqual(row.n_points, group.player_points.count())
            self.assertAlmostEqual(row.points, group.player_points.mean())
        self.assertTrue(evolution(self.games.iloc[:0]).empty)
        self.assertTrue(streaks(self.games.iloc[:0]).empty)

    def test_records_tab_filters_and_independence(self):
        app = AppTest.from_file(str(ROOT / "demo_app.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0)
        self.assertIn("Recordes", [tab.label for tab in app.tabs])
        metrics = {m.label: m.value for m in app.metric}
        self.assertEqual(metrics["Total registrado: Partidas"], str(len(self.games)))
        self.assertEqual(metrics["Recorde: Pontos individuais"], str(int(self.games.player_points.max())))
        app.selectbox(key="records_season").set_value("2004-05").run()
        app.selectbox(key="records_phase").set_value("Playoffs").run()
        app.selectbox(key="records_indicator").set_value("team_points").run()
        self.assertEqual(len(app.exception), 0)
        recorte = self.games[self.games.season.eq("2004-05") & self.games.phase.eq("Playoffs")]
        metrics = {m.label: m.value for m in app.metric}
        self.assertEqual(metrics["Recorde: Pontos individuais"], str(int(recorte.player_points.max())))
        self.assertEqual(metrics["Total registrado: Partidas"], str(len(self.games)))


if __name__ == "__main__":
    unittest.main()
