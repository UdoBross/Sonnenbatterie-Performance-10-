"""Small sensor-path regression tests."""
from custom_components.sonnenbatterie_local.model import get_path


def test_get_path_returns_value() -> None:
    payload = {"status": {"usoc": 75}}
    assert get_path(payload, "status.usoc") == 75


def test_get_path_returns_none_for_unknown_path() -> None:
    assert get_path({"status": {}}, "status.usoc") is None
