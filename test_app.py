"""OpenAI Codex generated these Discovery regression tests."""

import json
import os
import uuid
import re
import unittest
from io import BytesIO
from unittest.mock import patch

from psycopg.conninfo import make_conninfo

with patch.dict("os.environ", DATABASE_URL="", SECRET_KEY="test", SERPAPI_KEY="",
                BRAVE_SEARCH_API_KEY="", OPENAI_API_KEY="", PERPLEXITY_API_KEY=""):
    import app


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.client = app.app.test_client()
        self.form = dict(term="Noida Web Studio", website="www.studio.example")

    def post(self, **changes):
        page = self.client.get("/").text
        token = re.search('name="csrf_token" value="([^"]+)"', page)[1]
        return self.client.post("/", data={**self.form, **changes, "csrf_token": token})

    @patch("app.connect")
    @patch("search.urlopen")
    def test_public_pages(self, network, connect):
        for url in ("/", "/discovery", "/privacy", "/sample"):
            page = self.client.get(url)
            self.assertEqual(page.status_code, 200)
            self.assertNotIn('type="password"', page.text)
        sample = self.client.get("/sample").text
        self.assertIn("Google · #2", sample)
        self.assertIn("Brave · #4", sample)
        self.assertIn("Cited in 1/2", sample)
        self.assertEqual(self.client.post("/", data=self.form).status_code, 400)
        page = self.post(country="IN", state="IN-DL")
        self.assertIn("Delhi%2C+India+site%3Astudio.example", page.text)
        self.assertEqual(page.headers["Cache-Control"], "no-store")
        connect.assert_not_called()
        network.assert_not_called()

    def test_routes_and_input(self):
        endpoints = {r.rule for r in app.app.url_map.iter_rules() if r.endpoint != "static"}
        self.assertEqual(endpoints, {"/", "/discovery", "/sample", "/privacy"})
        for invalid in (dict(term=""), dict(website=""), dict(website="https://foo@studio.example"),
                        dict(phone="invalid"), dict(email="bad"), dict(state="IN-DL"), dict(extra="x")):
            self.assertEqual(self.post(**invalid).status_code, 400)

    @patch("app.api_key", "test")
    @patch("app.brave_key", "test")
    @patch("app.connect")
    @patch("search.urlopen")
    def test_rankings_contacts_and_citations(self, network, connect):
        db = connect.return_value.__enter__.return_value
        db.execute.return_value.fetchone.side_effect = [(0, 0), None]
        site = "https://studio.example/"
        google = dict(search_metadata={"status": "Success"},
                      organic_results=[dict(link=site, position=2, title="Noida", snippet="info@studio.example"),
                                       dict(link=site+"work", position=4, title="Call 9876543210")],
                      ai_overview=dict(references=[dict(link=site), dict(link=site+"work")]))
        brave = dict(web=dict(results=[dict(url=site, title="Studio")]))
        network.side_effect = [BytesIO(json.dumps(data).encode()) for data in (google, brave)]
        page = self.post(phone="9876543210", email="info@studio.example")
        self.assertEqual(page.status_code, 200)
        for label in ("Google · #2", "Brave · #1", "Top 10 in 2/2", "Cited in 1/1", "Email matches", "Phone matches"):
            self.assertIn(label, page.text)
        self.assertNotIn("9876543210", str(network.call_args_list))
        self.assertNotIn("info@", str(network.call_args_list))

    @patch("app.brave_key", "test")
    @patch("app.connect")
    @patch("search.brave_search", return_value=[])
    @patch("search.ask", return_value=["https://studio.example/"])
    @patch.dict("os.environ", OPENAI_API_KEY="test", PERPLEXITY_API_KEY="")
    def test_quota_and_ai_opt_in(self, ask, brave, connect):
        db = connect.return_value.__enter__.return_value
        db.execute.return_value.fetchone.side_effect = [(5, 0), (0, 5), (1, 1), (2, 2)]
        for _ in range(2):
            self.assertEqual(self.post(ai="on").status_code, 429)
        brave.assert_not_called()
        self.assertEqual(self.post().status_code, 200)
        ask.assert_not_called()
        self.assertIn("Cited in 1/1", self.post(ai="on").text)
        ask.assert_called_once_with("OpenAI", "test", self.form["term"], "")

    @patch("app.api_key", "test")
    @patch("app.brave_key", "test")
    @patch("app.connect")
    @patch("search.google_search", side_effect=TimeoutError)
    @patch("search.brave_search", return_value=[])
    def test_provider_failure(self, brave, google, connect):
        db = connect.return_value.__enter__.return_value
        db.execute.return_value.fetchone.return_value = (1, 1)
        self.assertIn("Google unavailable", self.post().text)
        brave.side_effect = TimeoutError
        self.assertEqual(self.post().status_code, 502)

    @unittest.skipUnless(os.getenv("TEST_POSTGRES_URL"), "Requires a disposable PostgreSQL database")
    @patch("app.api_key", "test")
    @patch("search.urlopen")
    def test_postgres_cache_and_limits(self, network):
        url = os.environ["TEST_POSTGRES_URL"]
        schema = "lite_test_" + uuid.uuid4().hex
        with app.psycopg.connect(url, autocommit=True) as admin:
            admin.execute(f"CREATE SCHEMA {schema}")
            try:
                isolated = make_conninfo(url, options=f"-c search_path={schema}")
                with patch("app.database", isolated):
                    with app.connect() as db:
                        self.assertEqual(db.execute("SELECT current_schema()").fetchone()[0], schema)
                    app.initialize()
                    app.initialize()
                    network.return_value = BytesIO(b'{"search_metadata":{"status":"Success"}}')
                    for _ in range(5):
                        self.assertEqual(self.post().status_code, 200)
                    self.assertEqual(self.post().status_code, 429)
                    self.client = app.app.test_client()
                    self.assertEqual(self.post().status_code, 429)
                    network.assert_called_once()
            finally:
                admin.execute(f"DROP SCHEMA {schema} CASCADE")
