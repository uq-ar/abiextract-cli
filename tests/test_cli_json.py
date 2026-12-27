import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import abiextract


class JsonCliTests(unittest.TestCase):
    def test_event_json_payload(self):
        abi = [
            {
                "type": "event",
                "name": "Ping",
                "inputs": [{"name": "sender", "type": "address", "indexed": True}],
            }
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "ping.json"
            path.write_text(json.dumps(abi), encoding="utf-8")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = abiextract.main([str(path), "--events", "--json"])
            self.assertEqual(code, 0)
            payload = json.loads(buffer.getvalue())
            self.assertEqual(payload[0]["name"], "Ping")
            self.assertEqual(payload[0]["indexed"], 1)


if __name__ == "__main__":
    unittest.main()
