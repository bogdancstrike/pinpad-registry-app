"""Acceptance checks for the lock's configuration docs and kiosk copy.

Stand-in client: these read the shipped files (.env.example, README.md and the
locale JSON), not the rendered kiosk. The rendered kiosk path (PinpadPage ->
submitAccessAttempt -> result screen) is covered by the Vitest suite in
frontend/, which the implementation task adds; it is outside the protected
acceptance paths, so it is not listed here.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIMITS = {
    "ROOM_LOCK_MAX_WRONG_PINS": "5",
    "ROOM_LOCK_WINDOW_SECONDS": "300",
    "ROOM_LOCK_DURATION_SECONDS": "300",
}


def _locale(name):
    return json.loads((ROOT / "frontend/src/i18n/locales" / name).read_text(encoding="utf-8"))


# ── limits-documented ───────────────────────────────────────────────────────
def test_env_example_lists_limits_with_defaults():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    for name, default in LIMITS.items():
        assert re.search(rf"^{name}={default}\s*$", text, re.M), name


def test_readme_configuration_lists_limits_with_defaults():
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    for name, default in LIMITS.items():
        rows = [line for line in lines if name in line]
        assert rows, f"{name} missing from README"
        assert any(re.search(rf"\b{default}\b", row) for row in rows), name


# ── kioskWaitEnglish / kioskWaitRomanian ────────────────────────────────────
def test_kiosk_wait_message_english():
    en = _locale("en.json")
    assert "locked" in en["reason.ROOM_LOCKED"]
    assert "too many wrong PINs" in en["reason.ROOM_LOCKED"]
    assert en["pinpad.kiosk.retryIn"].replace("{{time}}", "4:32") == "Try again in 4:32."


def test_kiosk_wait_message_romanian():
    ro = _locale("ro.json")
    reason = ro["reason.ROOM_LOCKED"]
    assert "blocat" in reason and "PIN-uri greșite" in reason
    assert any(ch in reason for ch in "ăâîșț")
    assert ro["pinpad.kiosk.retryIn"].replace("{{time}}", "4:32") == "Reîncercați peste 4:32."


# ── locale-keys-in-step ─────────────────────────────────────────────────────
def test_locale_files_define_the_same_keys_including_the_lock_keys():
    en, ro = _locale("en.json"), _locale("ro.json")
    assert set(en) == set(ro)
    for key in ("reason.ROOM_LOCKED", "pinpad.kiosk.retryIn"):
        assert key in en and key in ro
