#!/usr/bin/env python3
"""在本機檢查模型回的事件 JSON。零依賴,可當 CLI 也可 import。

給「只在 prompt 裡要 JSON、不開 --json-schema」的呼叫用。只檢查,不寫行事曆。
用法:validate_event_json.py [檔案]   (省略或 - 就讀 stdin)
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime

ACTIONS = ("create", "pending", "skip")
CALENDARS = ("Work", "Personal", "School", "None")
NULL = type(None)
# 型別用 type() 精確比對:bool 是 int 的子類別,isinstance 會讓 true 混進 alarm_minutes。
FIELDS = {
    "action": (str,),
    "title": (str,),
    "calendar": (str,),
    "start_iso": (str, NULL),
    "end_iso": (str, NULL),
    "all_day": (bool,),
    "alarm_minutes": (int, NULL),
    "reason": (str,),
}
TYPE_NAMES = {str: "string", bool: "boolean", int: "integer", NULL: "null"}
FENCE = re.compile(r"\A```[\w-]*[ \t]*\r?\n(.*?)\r?\n?```\Z", re.DOTALL)
# 先用 regex 固定格式:fromisoformat 的寬鬆程度每個 Python 版本不一樣。
ISO = re.compile(r"\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2})?(Z|[+-]\d{2}:\d{2})?)?", re.ASCII)


def extract_json(raw_text: str) -> str:
    """整段被 markdown code fence 包住就剝掉;前後有閒聊文字則不猜,原樣回傳。"""
    text = raw_text.strip().lstrip("﻿")
    m = FENCE.match(text)
    return m.group(1).strip() if m else text


def _is_iso(value) -> bool:
    if not isinstance(value, str) or not ISO.fullmatch(value):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def validate_event(obj) -> tuple[bool, list[str]]:
    if not isinstance(obj, dict):
        return False, ["payload must be a JSON object"]

    errors = [f"missing key: {k}" for k in FIELDS if k not in obj]
    errors += [f"extra key: {k}" for k in obj if k not in FIELDS]
    for key, types in FIELDS.items():
        if key in obj and type(obj[key]) not in types:
            expected = " or ".join(TYPE_NAMES[t] for t in types)
            errors.append(f"{key}: expected {expected}, got {json.dumps(obj[key])}")

    for key, allowed in (("action", ACTIONS), ("calendar", CALENDARS)):
        if isinstance(obj.get(key), str) and obj[key] not in allowed:
            errors.append(f"{key}: must be one of {', '.join(allowed)}")

    action = obj.get("action")
    for key in ("start_iso", "end_iso"):
        if key not in obj:
            continue
        if action == "create" and not _is_iso(obj[key]):
            errors.append(f"{key}: create needs an ISO-8601 date or datetime")
        elif action in ("pending", "skip") and obj[key] is not None:
            errors.append(f"{key}: must be null when action is {action}")

    return not errors, errors


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) > 1:
        print("usage: validate_event_json.py [file]", file=sys.stderr)
        return 1
    try:
        # 讀寫都走 bytes + UTF-8:launchd 環境沒有 LANG,中文標題會炸。
        if argv and argv[0] != "-":
            with open(argv[0], "rb") as f:
                data = f.read()
        else:
            data = sys.stdin.buffer.read()
        obj = json.loads(extract_json(data.decode("utf-8-sig")))
    except (OSError, ValueError) as e:
        print(f"cannot read JSON: {e}", file=sys.stderr)
        return 1

    ok, errors = validate_event(obj)
    if not ok:
        print("\n".join(errors), file=sys.stderr)
        return 1
    out = json.dumps({k: obj[k] for k in FIELDS}, ensure_ascii=False)
    sys.stdout.buffer.write((out + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
