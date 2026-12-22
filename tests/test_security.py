import pytest

from src.common.security import hash_pin, mask_entered_code, verify_pin


def test_pin_hashing_and_verification():
    first = hash_pin("1234")
    second = hash_pin("1234")
    assert first != "1234" and first != second
    assert verify_pin("1234", first)
    assert not verify_pin("4321", first)
    assert not verify_pin("1234", "invalid hash")


@pytest.mark.parametrize(("code", "length", "expected"), [
    ("12340023", None, "****0023"), ("0023", None, "****"),
    ("12", None, "**"), ("", None, ""), ("123456", 2, "****56"),
])
def test_masking(code, length, expected):
    assert mask_entered_code(code, length) == expected
