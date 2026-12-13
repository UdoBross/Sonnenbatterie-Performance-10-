"""Host validation tests; the API client must never send tokens to public hosts."""
from __future__ import annotations

import pytest

from custom_components.sonnenbatterie_local.api import is_local_host, normalize_host


@pytest.mark.parametrize(
    "host",
    ["192.168.178.48", "10.0.0.5", "172.16.0.2", "localhost", "battery.local"],
)
def test_private_host_is_allowed(host: str) -> None:
    assert is_local_host(host)


@pytest.mark.parametrize(
    "host",
    ["8.8.8.8", "example.com", "battery.example.org"],
)
def test_public_host_is_rejected(host: str) -> None:
    assert not is_local_host(host)
    with pytest.raises(ValueError):
        normalize_host(host)


def test_pasted_local_url_is_normalized() -> None:
    assert normalize_host(" http://192.168.178.48/ ") == "192.168.178.48"
