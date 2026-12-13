from custom_components.sonnenbatterie_local.sensor import _get_path


def test_get_path_returns_value():
    payload = {"status": {"usoc": 75}}
    assert _get_path(payload, "status.usoc") == 75


def test_get_path_returns_none_for_unknown_path():
    assert _get_path({"status": {}}, "status.usoc") is None
