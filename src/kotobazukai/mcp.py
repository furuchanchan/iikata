"""MCP の入口（stdio、1行に1つの JSON-RPC）。標準ライブラリだけで、道具は2つ。"""
from __future__ import annotations

import json
import sys

from . import __version__
from .engine import AUDIENCES, check
from .meaning import compare
from .shadow import FORMATS

_TEXT = {"type": "string"}
TOOLS = [
    {"name": "check_japanese", "description": "日本語のビジネス文の、敬語の誤り・相手への言葉遣い・簡体字や直訳調を指摘する。指摘された所だけを直すこと。",
     "inputSchema": {"type": "object", "required": ["text"], "properties": {
         "text": _TEXT, "format": {"enum": list(FORMATS)}, "audience": {"enum": list(AUDIENCES)}}}},
    {"name": "compare_meaning", "description": "直す前と後で、数字・日時・固有名詞・否定が変わっていないかを調べる。",
     "inputSchema": {"type": "object", "required": ["before", "after"], "properties": {"before": _TEXT, "after": _TEXT}}},
]


def _call(name: str, a: dict):
    if name == "check_japanese":
        return [f.to_dict() for f in check(a["text"], a.get("format", "text"), a.get("audience", "auto"))]
    if name == "compare_meaning":
        return compare(a["before"], a["after"])
    raise ValueError(f"道具 {name} はありません")


def handle(request: dict) -> dict | None:
    """1つの要求に答える。通知（id が無い物）には答えない。"""
    if "id" not in request:
        return None
    method, params = request.get("method"), request.get("params") or {}
    reply = {"jsonrpc": "2.0", "id": request["id"]}
    if method == "initialize":
        return {**reply, "result": {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                                    "serverInfo": {"name": "kotobazukai", "version": __version__}}}
    if method == "ping":
        return {**reply, "result": {}}
    if method == "tools/list":
        return {**reply, "result": {"tools": TOOLS}}
    if method == "tools/call":
        try:
            body, failed = json.dumps(_call(params.get("name"), params.get("arguments") or {}), ensure_ascii=False), False
        except Exception as error:
            body, failed = f"{type(error).__name__}: {error}", True
        return {**reply, "result": {"content": [{"type": "text", "text": body}], "isError": failed}}
    return {**reply, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def serve() -> int:
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        try:
            reply = handle(json.loads(line))
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        if reply is not None:
            sys.stdout.buffer.write(json.dumps(reply, ensure_ascii=False).encode("utf-8") + b"\n")
            sys.stdout.buffer.flush()
    return 0
