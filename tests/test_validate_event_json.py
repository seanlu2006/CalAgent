import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
from validate_event_json import extract_json, validate_event  # noqa: E402

CREATE = {
    "action": "create", "title": "跟教授 meeting", "calendar": "School",
    "start_iso": "2026-12-23T15:00:00+08:00", "end_iso": "2026-12-23T16:00:00+08:00",
    "all_day": False, "alarm_minutes": 30, "reason": "clear time",
}
ALL_DAY = dict(CREATE, start_iso="2026-12-30", end_iso="2026-12-31",
               all_day=True, alarm_minutes=None)
PENDING = dict(CREATE, action="pending", calendar="None",
               start_iso=None, end_iso=None, alarm_minutes=None)


def run_cli(text):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "validate_event_json.py")],
        input=text.encode("utf-8"), capture_output=True,
    )


class ValidateEventTest(unittest.TestCase):
    def assertInvalid(self, obj, key):
        ok, errors = validate_event(obj)
        self.assertFalse(ok)
        self.assertTrue(any(key in e for e in errors), errors)

    def test_valid_payloads(self):
        for obj in (CREATE, ALL_DAY, PENDING, dict(PENDING, action="skip")):
            self.assertEqual(validate_event(obj), (True, []))

    def test_strips_markdown_fence(self):
        body = json.dumps(CREATE, ensure_ascii=False)
        for raw in (body, f"```json\n{body}\n```", f"  ```\r\n{body}\r\n```\n"):
            self.assertEqual(json.loads(extract_json(raw)), CREATE)

    def test_missing_key(self):
        obj = dict(CREATE)
        del obj["reason"]
        self.assertInvalid(obj, "missing key: reason")

    def test_extra_key(self):
        self.assertInvalid(dict(CREATE, location="x"), "extra key: location")

    def test_bool_is_not_int(self):
        self.assertInvalid(dict(CREATE, alarm_minutes=True), "alarm_minutes")

    def test_int_is_not_bool(self):
        self.assertInvalid(dict(CREATE, all_day=0), "all_day")

    def test_invalid_enum(self):
        self.assertInvalid(dict(CREATE, calendar="school"), "calendar")
        self.assertInvalid(dict(CREATE, action="delete"), "action")

    def test_bad_iso_date(self):
        for bad in ("2026-02-30", "tomorrow 3pm", "20261223", None):
            self.assertInvalid(dict(CREATE, start_iso=bad), "start_iso")

    def test_pending_must_have_null_times(self):
        self.assertInvalid(dict(PENDING, end_iso="2026-12-30"), "end_iso")

    def test_non_object(self):
        self.assertInvalid([], "object")

    def test_cli_valid(self):
        r = run_cli(f"```json\n{json.dumps(CREATE, ensure_ascii=False)}\n```")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout.decode("utf-8")), CREATE)

    def test_cli_invalid(self):
        for text in (json.dumps(dict(CREATE, alarm_minutes=True)), "not json", ""):
            r = run_cli(text)
            self.assertEqual(r.returncode, 1)
            self.assertEqual(r.stdout, b"")
            self.assertTrue(r.stderr)


if __name__ == "__main__":
    unittest.main()
