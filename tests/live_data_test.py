"""Live data tools (public deploy): off by default, one lookup per answer, fallbacks, daily caps,
and no key ever appears in returned text. Fake HTTP only; no network calls."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))
import live_data

ENV = {"AQUA_LIVE_TOOLS": "1", "FINNHUB_API_KEY": "fk-SECRET-1", "ALPHAVANTAGE_API_KEY": "ak-SECRET-2", "ODDS_API_KEY": "ok-SECRET-3", "TAVILY_API_KEY": "tk-SECRET-4"}


class Fake:
    def __init__(self, fail=()):
        self.calls, self.fail = [], fail

    def __call__(self, url, data=None, headers=None, timeout=10):
        self.calls.append(url)
        if any(f in url for f in self.fail):
            raise OSError("down")
        if "finnhub.io/api/v1/search" in url:
            return {"result": [{"symbol": "AAPL.MX", "type": "Common Stock"}, {"symbol": "AAPL", "type": "Common Stock"}]}
        if "finnhub.io/api/v1/quote" in url:
            return {"c": 231.5, "d": 1.25, "dp": 0.54, "o": 230, "h": 232, "l": 229.1, "pc": 230.25, "t": 1765800000}
        if "SYMBOL_SEARCH" in url:
            return {"bestMatches": [{"1. symbol": "AAPL"}]}
        if "GLOBAL_QUOTE" in url:
            return {"Global Quote": {"05. price": "231.40", "07. latest trading day": "2026-12-14", "09. change": "1.10", "10. change percent": "0.48%", "08. previous close": "230.30"}}
        if "the-odds-api.com" in url:
            return [{"home_team": "Lakers", "away_team": "Celtics", "commence_time": "2026-12-16T01:00:00Z",
                     "bookmakers": [{"title": "DraftKings", "markets": [{"outcomes": [{"name": "Lakers", "price": 120}, {"name": "Celtics", "price": -140}]}]}]}]
        if "api.tavily.com" in url:
            return {"results": [{"title": "SpaceX news", "url": "https://example.com/a", "content": "Starship flew."}]}
        raise AssertionError(url)


def secret_free(test, text):
    for v in ENV.values():
        if "SECRET" in v:
            test.assertNotIn(v, text)


class LiveDataTests(unittest.TestCase):
    def setUp(self):
        live_data._used.clear()

    def test_off_by_default(self):
        f = Fake()
        self.assertEqual(live_data.context("What is Apple's stock price?", f, dict(ENV, AQUA_LIVE_TOOLS="")), "")
        self.assertEqual(f.calls, [])

    def test_finance_finnhub_then_alpha_vantage(self):
        f = Fake()
        out = live_data.context("What is Apple's current stock price?", f, ENV)
        self.assertIn("Finnhub", out); self.assertIn("AAPL last price 231.50", out); secret_free(self, out)
        self.assertEqual(len(f.calls), 2)
        out = live_data.context("What is Apple's current stock price?", Fake(fail=("finnhub",)), ENV)
        self.assertIn("Alpha Vantage", out); self.assertIn("231.40", out); secret_free(self, out)
        self.assertIn("$TSLA", "$TSLA stock"); self.assertEqual(live_data.symbol_hint("price of $TSLA stock"), ("TSLA", True))

    def test_odds_and_search(self):
        out = live_data.context("What are the NBA odds for tonight?", Fake(), ENV)
        self.assertIn("Lakers +120", out); self.assertIn("basketball_nba", out); secret_free(self, out)
        out = live_data.context("What is the latest news about SpaceX this week?", Fake(), ENV)
        self.assertIn("Tavily", out); self.assertIn("https://example.com/a", out); secret_free(self, out)
        self.assertEqual(live_data.context("In one short sentence: what is the capital of Japan?", Fake(), ENV), "")

    def test_daily_cap_and_errors(self):
        env = dict(ENV, AQUA_LIVE_DAILY="1")
        self.assertTrue(live_data.context("latest news about Mars", Fake(), env))
        f = Fake()
        self.assertEqual(live_data.context("latest news about Mars", f, env), "")  # cap reached: no call made
        self.assertEqual(f.calls, [])
        live_data._used.clear()
        self.assertEqual(live_data.context("latest news about Mars", Fake(fail=("tavily",)), ENV), "")


if __name__ == "__main__":
    unittest.main()
