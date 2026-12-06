import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import abiextract


class KeccakTests(unittest.TestCase):
    def test_empty_vector(self):
        self.assertEqual(
            abiextract.keccak256(b"").hex(),
            "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470",
        )

    def test_transfer_selector(self):
        entry = {
            "type": "function",
            "name": "transfer",
            "inputs": [
                {"name": "to", "type": "address"},
                {"name": "amount", "type": "uint256"},
            ],
        }
        self.assertEqual(abiextract.selector_for(entry), "0xa9059cbb")

    def test_transfer_topic(self):
        entry = {
            "type": "event",
            "name": "Transfer",
            "inputs": [
                {"name": "from", "type": "address", "indexed": True},
                {"name": "to", "type": "address", "indexed": True},
                {"name": "value", "type": "uint256", "indexed": False},
            ],
        }
        self.assertEqual(
            abiextract.topic_for(entry),
            "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef",
        )


class SignatureTests(unittest.TestCase):
    def test_tuple_array(self):
        param = {
            "type": "tuple[]",
            "components": [
                {"type": "address"},
                {"type": "uint256"},
            ],
        }
        self.assertEqual(abiextract.canonical_type(param), "(address,uint256)[]")

    def test_event_signature(self):
        entry = {
            "name": "Swap",
            "inputs": [
                {"type": "address"},
                {"type": "tuple", "components": [{"type": "uint256"}, {"type": "bool"}]},
            ],
        }
        self.assertEqual(abiextract.signature(entry), "Swap(address,(uint256,bool))")


class LoadTests(unittest.TestCase):
    def test_rejects_object_root(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.json"
            path.write_text(json.dumps({"type": "function"}), encoding="utf-8")
            with self.assertRaises(abiextract.ABIError):
                abiextract.load_abi(path)


class CliTests(unittest.TestCase):
    def test_selectors_output(self):
        abi = [
            {
                "type": "function",
                "name": "transfer",
                "inputs": [
                    {"type": "address"},
                    {"type": "uint256"},
                ],
            }
        ]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "token.json"
            path.write_text(json.dumps(abi), encoding="utf-8")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = abiextract.main([str(path), "--selectors"])
            self.assertEqual(code, 0)
            self.assertIn("0xa9059cbb  transfer(address,uint256)", buffer.getvalue())

    def test_json_output(self):
        abi = [{"type": "event", "name": "Ping", "inputs": []}]
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "ping.json"
            path.write_text(json.dumps(abi), encoding="utf-8")
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = abiextract.main([str(path), "--events", "--json"])
            self.assertEqual(code, 0)
            payload = json.loads(buffer.getvalue())
            self.assertEqual(payload[0]["name"], "Ping")


if __name__ == "__main__":
    unittest.main()
