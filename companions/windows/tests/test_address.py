"""The laptop's key travels only over https, except to A1 on this same laptop."""

import pytest

from link import address


@pytest.mark.parametrize("typed, full", [
    ("a1-vcej.onrender.com", "https://a1-vcej.onrender.com"),
    ("127.0.0.1:8000", "http://127.0.0.1:8000"),
    ("localhost:8000/", "http://localhost:8000"),
    ("192.168.1.5:8000", "https://192.168.1.5:8000"),
    ("https://a1.example", "https://a1.example"),
])
def test_addresses(typed, full):
    assert address(typed) == full


@pytest.mark.parametrize("typed", [
    "http://a1-vcej.onrender.com", "http://192.168.1.5:8000", "http://localhost.evil.com",
    "ftp://a1.example", "https://a1.example/path/more",
])
def test_unsafe_addresses_are_refused(typed):
    with pytest.raises(ValueError):
        address(typed)
