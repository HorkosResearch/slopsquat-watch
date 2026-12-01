import gzip
import json
import tempfile
import unittest
from pathlib import Path

from slopsquat_watch import USER_AGENT
from slopsquat_watch.http import Client, FetchError
from slopsquat_watch.storage import PartWriter, load_history
from tests.helpers import FakeResponse, Seq, fake_client, http_error

URL = "https://registry.npmjs.org/fixture-pkg"


class TestHttp(unittest.TestCase):
    def test_user_agent_has_contact(self):
        self.assertIn("researchhorkos@gmail.com", USER_AGENT)
        client, opener = fake_client({URL: {"ok": 1}})
        client.get_json(URL)
        self.assertEqual(opener.requests[0].get_header("User-agent"), USER_AGENT)

    def test_retries_then_succeeds(self):
        client, opener = fake_client({URL: Seq([503, 429, {"ok": 1}])})
        self.assertEqual(client.get_json(URL).data, {"ok": 1})
        self.assertEqual(len(opener.requests), 3)

    def test_gives_up(self):
        client, opener = fake_client({URL: 503})
        with self.assertRaises(FetchError):
            client.get_json(URL)
        self.assertEqual(len(opener.requests), 3)

    def test_no_retry_on_403(self):
        client, opener = fake_client({URL: 403})
        with self.assertRaises(FetchError):
            client.get_json(URL)
        self.assertEqual(len(opener.requests), 1)

    def test_404_is_answer(self):
        client, _ = fake_client({})
        self.assertEqual(client.get_json(URL).status, 404)

    def test_retry_after_respected(self):
        self.assertEqual(Client.backoff_delay(1, "7"), 7.0)
        self.assertEqual(Client.backoff_delay(1, "99999"), 300.0)
        self.assertGreaterEqual(Client.backoff_delay(3), 8.0)

    def test_pacing(self):
        slept = []
        now = [0.0]
        client = Client(min_interval=1.0, opener=lambda r, timeout=None: FakeResponse(b"{}"),
                        sleep=lambda s: slept.append(s), clock=lambda: now[0])
        client.get_json(URL)
        now[0] = 0.25
        client.get_json(URL)
        self.assertEqual(slept, [0.75])

    def test_gzip(self):
        body = gzip.compress(json.dumps({"z": 1}).encode())
        client = Client(min_interval=0, opener=lambda r, timeout=None: FakeResponse(body, headers={"Content-Encoding": "gzip"}))
        self.assertEqual(client.get_json(URL).data, {"z": 1})

    def test_invalid_json(self):
        client = Client(min_interval=0, max_attempts=1, opener=lambda r, timeout=None: FakeResponse(b"<html>"))
        with self.assertRaises(FetchError):
            client.get_json(URL)


class TestStorage(unittest.TestCase):
    def test_rotation_under_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = PartWriter(Path(tmp) / "runs" / "r1", max_bytes=200)
            for i in range(10):
                w.write({"i": i, "pad": "x" * 50})
            w.close()
            parts = sorted((Path(tmp) / "runs" / "r1").glob("part-*.jsonl"))
            self.assertGreater(len(parts), 1)
            self.assertTrue(all(p.stat().st_size <= 200 for p in parts))
            lines = [l for p in parts for l in p.read_text().splitlines()]
            self.assertEqual([json.loads(l)["i"] for l in lines], list(range(10)))

    def test_refuses_existing_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            PartWriter(Path(tmp) / "runs" / "r1").close()
            with self.assertRaises(FileExistsError):
                PartWriter(Path(tmp) / "runs" / "r1")

    def test_oversized_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = PartWriter(Path(tmp) / "r", max_bytes=10)
            with self.assertRaises(ValueError):
                w.write({"too": "big for ten bytes"})

    def test_history_first_seen(self):
        with tempfile.TemporaryDirectory() as tmp:
            for run, exists in (("20260101T000000Z", False), ("20260108T000000Z", None),
                                ("20260115T000000Z", True), ("20260122T000000Z", True)):
                w = PartWriter(Path(tmp) / "runs" / run)
                w.write({"ecosystem": "npm", "name_id": "abc", "exists": exists, "checked_at": run})
                w.close()
            h = load_history(Path(tmp))[("npm", "abc")]
            self.assertEqual(h["first_seen_registered"], "20260115T000000Z")
            self.assertTrue(h["last_exists"])


if __name__ == "__main__":
    unittest.main()
