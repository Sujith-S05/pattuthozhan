import unittest
from datetime import date, datetime, timezone

from app.models.common import AlertType
from app.services.market_routing import haversine_km, origin_grid, round_trip_cost
from app.services.price_pipeline import parse_price_html, validate_price_rows
from app.services.weather_rules import evaluate_weather_alerts
from jobs.ingest_prices import _published_auction_date


class PricePipelineTests(unittest.TestCase):
    def test_html_table_normalizes_market_alias_and_parses_rates(self):
        html = """
        <table>
          <tr><th>Market</th><th>Variety</th><th>Min Rate</th><th>Max Rate</th>
              <th>Average Rate</th><th>Quantity</th></tr>
          <tr><td>Vaniambadi</td><td>Bivoltine CSR</td><td>550</td><td>720</td>
              <td>640</td><td>1250</td></tr>
        </table>
        """
        rows = parse_price_html(html, "2026-12-19")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["market_code"], "TN_VANIYAMBADI")
        self.assertEqual(rows[0]["avg_rate_inr"], 640)
        self.assertEqual(rows[0]["auction_date"], "2026-12-19")

    def test_invalid_rate_rows_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "outside the valid range"):
            validate_price_rows(
                [
                    {
                        "market_code": "TN_HOSUR",
                        "auction_date": "2026-12-19",
                        "variety": "BIVOLTINE_CSR",
                        "min_rate_inr": 90,
                        "avg_rate_inr": 600,
                        "max_rate_inr": 700,
                    }
                ]
            )

    def test_grouped_official_market_table_parses_each_variety(self):
        html = """
        <table>
          <tr><th>S No</th><th>Market Name</th><th>Hybrid Bivoltine</th><th>Cross Breed</th></tr>
          <tr><th>Min</th><th>Max</th><th>Avg</th><th>Min</th><th>Max</th><th>Avg</th></tr>
          <tr><td>1</td><td>Dharmapuri</td><td>580</td><td>700</td><td>640</td><td>-</td><td>-</td><td>-</td></tr>
          <tr><td>2</td><td>Coimbatore</td><td>600</td><td>800</td><td>720</td><td>620</td><td>890</td><td>745</td></tr>
        </table>
        """
        rows = parse_price_html(html, "2026-12-19")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["market_code"], "TN_DHARMAPURI")
        self.assertEqual(rows[0]["avg_rate_inr"], 640)
        self.assertEqual(rows[2]["variety"].value, "CROSS_BREED")
        self.assertEqual(rows[2]["avg_rate_inr"], 745)

    def test_official_bulletin_date_overrides_scheduled_fallback(self):
        published = _published_auction_date("<h2>Date : 18-12-2026</h2>", date(2026, 12, 19))
        self.assertEqual(published, date(2026, 12, 18))


class MarketRoutingTests(unittest.TestCase):
    def test_grid_cache_key_and_round_trip_cost(self):
        key, lat, lon = origin_grid(12.74, 77.8253)
        self.assertEqual(key, "12.700:77.800")
        self.assertAlmostEqual(lat, 12.725)
        self.assertAlmostEqual(lon, 77.825)
        self.assertEqual(round_trip_cost(10, 18), 360)
        self.assertGreater(haversine_km(12.74, 77.82, 12.75, 77.83), 0)


class WeatherRuleTests(unittest.TestCase):
    def _hours(self, count, **values):
        return [
            {"time": datetime(2026, 12, 19, hour, tzinfo=timezone.utc), **values}
            for hour in range(count)
        ]

    def test_chawki_alerts_at_thresholds(self):
        alerts = evaluate_weather_alerts(
            self._hours(1, temperature_c=22, relative_humidity_pct=69),
            "INSTAR_1",
        )
        self.assertEqual(alerts, {AlertType.CHAWKI_LOW_TEMP, AlertType.CHAWKI_LOW_HUMIDITY})

    def test_consecutive_heat_and_rain_rules(self):
        hot = self._hours(3, temperature_c=32, relative_humidity_pct=60, precipitation_probability_pct=0, is_day=True)
        self.assertIn(AlertType.HEATWAVE_SHIELD, evaluate_weather_alerts(hot, "INSTAR_4"))
        wet = self._hours(6, temperature_c=25, relative_humidity_pct=86, precipitation_probability_pct=60, is_day=False)
        self.assertIn(AlertType.MUSCARDINE_FUNGAL_RISK, evaluate_weather_alerts(wet, "INSTAR_4"))

    def test_spinning_quality_rule(self):
        hours = self._hours(1, temperature_c=25, relative_humidity_pct=81, precipitation_probability_pct=0, is_day=False)
        self.assertIn(AlertType.COCOON_QUALITY_RISK, evaluate_weather_alerts(hours, "SPINNING"))


if __name__ == "__main__":
    unittest.main()
