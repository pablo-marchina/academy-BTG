from __future__ import annotations

from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
import requests

from src.collectors.fundamentus import (
    _get_cache,
    _parse_float,
    _parse_int,
    _set_cache,
    coletar_fii,
)


class TestParse:
    def test_parse_float_real(self):
        assert _parse_float("R$ 101,20") == 101.20

    def test_parse_float_percent(self):
        assert _parse_float("9,84%") == 9.84

    def test_parse_float_thousands(self):
        assert _parse_float("R$ 4.200.000.000") == 4200000000.0

    def test_parse_float_empty(self):
        assert _parse_float("") is None

    def test_parse_float_none(self):
        assert _parse_float(None) is None

    def test_parse_int(self):
        assert _parse_int("1.500") == 1500

    def test_parse_int_empty(self):
        assert _parse_int("") is None

    def test_parse_int_clean(self):
        assert _parse_int("42") == 42


class TestCache:
    def test_cache_hit_returns_same_data(self):
        _set_cache("TEST11", {"ticker": "TEST11", "valor": 100})
        result = _get_cache("TEST11")
        assert result == {"ticker": "TEST11", "valor": 100}

    def test_cache_miss_unknown_ticker(self):
        assert _get_cache("UNKNOWNN") is None

    def test_cache_expired_returns_none(self):
        fake_time = datetime.now() - timedelta(hours=7)
        CACHE = {}
        from src.collectors.fundamentus import CACHE as global_cache
        global_cache["EXPIRED"] = ({"ticker": "EXPIRED"}, fake_time)
        result = _get_cache("EXPIRED")
        assert result is None


class TestColetarFii:
    def test_ticker_invalido_retorna_none(self):
        with patch("src.collectors.fundamentus.requests.get") as mock_get:
            mock_get.side_effect = requests.RequestException("offline")
            result = coletar_fii("INVALIDO")
            assert result is None

    def test_empty_ticker_retorna_none(self):
        with patch("src.collectors.fundamentus.requests.get") as mock_get:
            mock_get.side_effect = requests.RequestException("offline")
            result = coletar_fii("")
            assert result is None
