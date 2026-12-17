"""Testes da camada visual: dados reais, sem mutação do histórico."""

import json
import tomllib
import unittest
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
from streamlit.testing.v1 import AppTest

from career_core import load_career
from career_ui import GOLD, PURPLE, hero_html, award_cards_html, best_game_html
from version import VERSION


ROOT = Path(__file__).resolve().parents[1]


class VisualTests(unittest.TestCase):
    def test_theme_and_responsive_assets_local(self):
        theme = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
        self.assertEqual(theme["base"], "dark")
        self.assertEqual(theme["primaryColor"], GOLD)
        self.assertIn(PURPLE, theme["chartCategoricalColors"])
        style = (ROOT / "assets" / "career.css").read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 680px)", style)
        self.assertIn("repeat(2, minmax(0, 1fr))", style)
        self.assertIn("overflow-x: auto", style)
        self.assertNotIn("@import", style)
        self.assertNotIn("url(http", style)

    def test_hero_reflects_latest_game_and_escapes_content(self):
        games, _ = load_career()
        last = games.iloc[-1]
        html = hero_html(last)
        self.assertIn(str(last.team_points), html)
        self.assertIn(str(last.opp_points), html)
        self.assertIn(str(last.opponent), html)
        self.assertIn("Vitória" if last.result == "W" else "Derrota", html)
        synthetic = SimpleNamespace(team="<team>", opponent="<opponent>", phase="Playoffs", season="2005-06", game=1,
                                    result="L", team_points=95, opp_points=101)
        escaped = hero_html(synthetic)
        self.assertIn("&lt;opponent&gt;", escaped)
        self.assertIn('nba-result loss', escaped)
        self.assertNotIn("<team>", escaped)
        self.assertIn("Derrota", best_game_html(synthetic))

    def test_award_cards_keep_status_separate(self):
        fixture = pd.DataFrame([{"award": "MVP", "category": "Prêmio", "status": "Conquistado", "context": "Confirmado"},
                                {"award": "Título", "category": "Título principal", "status": "Em disputa", "context": "<sem confirmação>"},
                                {"award": "Rebotes", "category": "Liderança", "status": "Não conquistado", "context": "2º lugar"}])
        html = award_cards_html(fixture)
        for state in ("earned", "pending", "missed"):
            self.assertEqual(html.count(f'nba-award-card {state}'), 1)
        self.assertIn("&lt;sem confirmação&gt;", html)
        self.assertNotIn("<sem confirmação>", html)

    def test_dashboard_retains_data_and_visual_components(self):
        games, awards = load_career()
        app = AppTest.from_file(str(ROOT / "demo_app.py"), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.tabs), 7)
        self.assertEqual(len(app.button), 0)
        newest = games[games.season.eq(games.season.max())]
        self.assertEqual(app.metric[0].value, str(len(newest)))
        all_metrics = {m.label: m.value for m in app.metric}
        earned = awards[awards.status.eq("Conquistado")]
        for award, label in [("Campeão da NBA", "Títulos NBA"), ("MVP", "MVPs"), ("DPOY", "DPOYs"), ("MVP das Finais", "Finals MVP"), ("ROY", "ROY")]:
            self.assertEqual(all_metrics[label], str(int(earned.award.eq(award).sum())))
        # O módulo separado de st.html pode falhar ao carregar no navegador hospedado.
        self.assertEqual(len(app.get("html")), 0)
        bodies = [el.proto.body for el in app.markdown if el.proto.allow_html]
        self.assertEqual(len(bodies), 2 + awards.season.nunique() + 1)
        self.assertTrue(any("<style>" in b and ".nba-hero" in b for b in bodies))
        self.assertTrue(any('class="nba-hero"' in b for b in bodies))
        self.assertTrue(any(f"V{VERSION}" in b and 'class="nba-hero"' in b for b in bodies))
        self.assertTrue(any(f"NBA Analytics V{VERSION}" in el.value for el in app.caption))
        self.assertEqual(sum(b.count('class="nba-award-card ') for b in bodies), len(awards))
        self.assertTrue(any('class="nba-best-game"' in b for b in bodies))
        charts = app.get("vega_lite_chart")
        self.assertGreaterEqual(len(charts), 8)
        spec = json.loads(charts[0].proto.spec)
        self.assertEqual(spec["config"]["title"]["fontWeight"], 700)
        self.assertEqual(spec["config"]["view"]["stroke"], None)


if __name__ == "__main__":
    unittest.main()
