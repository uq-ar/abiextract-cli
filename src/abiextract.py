#!/usr/bin/env python3
"""Extract function selectors and event topics from an Ethereum ABI JSON file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

MASK = (1 << 64) - 1
RATE = 136
ROTATION = (
    (0, 36, 3, 41, 18),
    (1, 44, 10, 45, 2),
    (62, 6, 43, 15, 61),
    (28, 55, 25, 21, 56),
    (27, 20, 39, 8, 14),
)
ROUND_CONSTANTS = (
    0x0000000000000001,
    0x0000000000008082,
    0x800000000000808A,
    0x8000000080008000,
    0x000000000000808B,
    0x0000000080000001,
    0x8000000080008081,
    0x8000000000008009,
    0x000000000000008A,
    0x0000000000000088,
    0x0000000080008009,
    0x000000008000000A,
    0x000000008000808B,
    0x800000000000008B,
    0x8000000000008089,
    0x8000000000008003,
    0x8000000000008002,
    0x8000000000000080,
    0x000000000000800A,
    0x800000008000000A,
    0x8000000080008081,
    0x8000000000008080,
    0x0000000080000001,
    0x8000000080008008,
)


class ABIError(Exception):
    """Raised when an ABI file cannot be read or parsed."""


def _rotl(value: int, amount: int) -> int:
    if amount == 0:
        return value & MASK
    return ((value << amount) | (value >> (64 - amount))) & MASK


def _keccak_f(state: list[int]) -> None:
    for constant in ROUND_CONSTANTS:
        columns = [
            state[x] ^ state[x + 5] ^ state[x + 10] ^ state[x + 15] ^ state[x + 20]
            for x in range(5)
        ]
        delta = [columns[(x - 1) % 5] ^ _rotl(columns[(x + 1) % 5], 1) for x in range(5)]
        for y in range(5):
            for x in range(5):
                state[x + 5 * y] ^= delta[x]
        lanes = [0] * 25
        for y in range(5):
            for x in range(5):
                lanes[y + 5 * ((2 * x + 3 * y) % 5)] = _rotl(
                    state[x + 5 * y], ROTATION[x][y]
                )
        for y in range(5):
            for x in range(5):
                left = lanes[((x + 1) % 5) + 5 * y]
                right = lanes[((x + 2) % 5) + 5 * y]
                state[x + 5 * y] = lanes[x + 5 * y] ^ ((~left) & right)
        state[0] ^= constant


def keccak256(data: bytes) -> bytes:
    state = [0] * 25
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % RATE != RATE - 1:
        padded.append(0x00)
    padded.append(0x80)
    for offset in range(0, len(padded), RATE):
        block = padded[offset : offset + RATE]
        for lane in range(RATE // 8):
            state[lane] ^= int.from_bytes(block[lane * 8 : (lane + 1) * 8], "little")
        _keccak_f(state)
    output = bytearray()
    for lane in range(4):
        output.extend(state[lane].to_bytes(8, "little"))
    return bytes(output)


def canonical_type(param: dict[str, Any]) -> str:
    type_name = str(param.get("type", ""))
    if type_name.startswith("tuple"):
        components = param.get("components") or []
        inner = ",".join(canonical_type(component) for component in components)
        return f"({inner}){type_name[5:]}"
    return type_name


def signature(entry: dict[str, Any]) -> str:
    inputs = entry.get("inputs") or []
    rendered = ",".join(canonical_type(item) for item in inputs)
    return f"{entry.get('name', '')}({rendered})"


def selector_for(entry: dict[str, Any]) -> str:
    digest = keccak256(signature(entry).encode("utf-8"))
    return "0x" + digest.hex()[:8]


def topic_for(entry: dict[str, Any]) -> str:
    digest = keccak256(signature(entry).encode("utf-8"))
    return "0x" + digest.hex()


def extract_functions(abi: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for entry in abi:
        if entry.get("type") != "function":
            continue
        sig = signature(entry)
        results.append(
            {"name": entry.get("name", ""), "signature": sig, "selector": selector_for(entry)}
        )
    return results


def extract_events(abi: list[dict[str, Any]]) -> list[dict[str, Any]]:
    results = []
    for entry in abi:
        if entry.get("type") != "event":
            continue
        sig = signature(entry)
        inputs = entry.get("inputs") or []
        indexed = sum(1 for item in inputs if item.get("indexed"))
        results.append(
            {
                "name": entry.get("name", ""),
                "signature": sig,
                "topic0": topic_for(entry),
                "indexed": indexed,
            }
        )
    return results


def load_abi(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ABIError(f"cannot read {path}: {exc}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ABIError(f"invalid JSON in {path}: {exc.msg}") from exc
    if not isinstance(data, list):
        raise ABIError("ABI root must be a JSON array")
    return data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="abiextract",
        description="Extract function selectors and event topics from ABI JSON.",
    )
    parser.add_argument("abi", type=Path, help="path to an ABI JSON file")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--selectors", action="store_true", help="print function selectors (default)")
    group.add_argument("--events", action="store_true", help="print event signatures and topic0 hashes")
    group.add_argument("--topics", action="store_true", help="print event topic0 hashes only")
    parser.add_argument("--json", action="store_true", dest="as_json", help="emit JSON instead of text")
    parser.add_argument("--no-sort", action="store_false", dest="sort", help="keep ABI declaration order")
    parser.add_argument("--version", action="version", version="abiextract 0.1.0")
    parser.set_defaults(sort=True)
    return parser


def _render_text(mode: str, items: list[dict[str, Any]]) -> list[str]:
    lines = []
    for item in items:
        if mode == "selectors":
            lines.append(f"{item['selector']}  {item['signature']}")
        elif mode == "events":
            lines.append(f"{item['topic0']}  {item['signature']}")
        else:
            lines.append(item["topic0"])
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        abi = load_abi(args.abi)
    except ABIError as exc:
        print(f"abiextract: {exc}", file=sys.stderr)
        return 2
    mode = "selectors"
    if args.events:
        mode = "events"
    elif args.topics:
        mode = "topics"
    if mode == "selectors":
        items = extract_functions(abi)
    else:
        items = extract_events(abi)
    if args.sort:
        items = sorted(items, key=lambda item: item["signature"])
    if args.as_json:
        print(json.dumps(items, indent=2))
    else:
        for line in _render_text(mode, items):
            print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
