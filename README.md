# abiextract-cli

`abiextract-cli` reads a Solidity ABI JSON file and prints canonical function selectors or event topic hashes. It uses only the Python standard library and does not contact a node.

## Quick start

```bash
python src/abiextract.py examples/token.abi.json --selectors
```

```text
0x095ea7b3  approve(address,uint256)
0x70a08231  balanceOf(address)
0xa9059cbb  transfer(address,uint256)
```

Use `--events` for topic0 values and `--topics` when only the hashes are needed.

## Flags

| Flag | Default | Purpose |
| --- | --- | --- |
| `ABI` | required | Path to an ABI JSON array. |
| `--selectors` | active | Print 4-byte function selectors and signatures. |
| `--events` | off | Print event topic0 hashes and signatures. |
| `--topics` | off | Print event topic0 hashes only. |
| `--json` | off | Emit structured JSON instead of text. |
| `--no-sort` | off | Keep the order used in the ABI file. |
| `--version` | off | Print the tool version. |

`--selectors`, `--events`, and `--topics` are mutually exclusive. If none is supplied, selector mode is used.

## Sample input

```json
[
  {
    "type": "function",
    "name": "transfer",
    "inputs": [
      {"name": "to", "type": "address"},
      {"name": "amount", "type": "uint256"}
    ]
  }
]
```

```bash
python src/abiextract.py token.abi.json --selectors --json
```

```json
[
  {
    "name": "transfer",
    "signature": "transfer(address,uint256)",
    "selector": "0xa9059cbb"
  }
]
```

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Output produced successfully. |
| `1` | Reserved for unexpected runtime failures. |
| `2` | Invalid arguments, unreadable file, or invalid ABI JSON. |

## Tests

```bash
python -m unittest discover -s tests
```

The suite checks Keccak-256 vectors, canonical tuple types, selector output, event topics, and JSON mode.
