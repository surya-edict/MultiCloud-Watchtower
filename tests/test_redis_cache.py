from __future__ import annotations

import sys
import unittest
from datetime import timedelta
from unittest import mock

from src.storage.redis_cache import RedisAlertCache

REDIS_URL = "redis://localhost:6379/0"


def make_redis_module(client: mock.MagicMock) -> mock.MagicMock:
    module = mock.MagicMock()
    module.Redis.from_url.return_value = client
    return module


class RedisAlertCacheTests(unittest.TestCase):
    def test_uses_redis_when_available(self) -> None:
        client = mock.MagicMock()
        client.exists.return_value = 1
        module = make_redis_module(client)
        with mock.patch.dict(sys.modules, {"redis": module}):
            cache = RedisAlertCache(REDIS_URL)
            cache.set_alert("aws:EC2", timedelta(hours=6))
            self.assertTrue(cache.has_alert("aws:EC2"))

        module.Redis.from_url.assert_called_once_with(REDIS_URL, decode_responses=True)
        client.set.assert_called_once_with(name="aws:EC2", value="1", ex=21600)
        client.exists.assert_called_once_with("aws:EC2")
        self.assertEqual(cache._memory, {})

    def test_reports_missing_key_from_redis(self) -> None:
        client = mock.MagicMock()
        client.exists.return_value = 0
        with mock.patch.dict(sys.modules, {"redis": make_redis_module(client)}):
            self.assertFalse(RedisAlertCache(REDIS_URL).has_alert("gcp:BigQuery"))

    def test_falls_back_to_memory_when_redis_is_unreachable(self) -> None:
        client = mock.MagicMock()
        client.set.side_effect = ConnectionError("Redis is unavailable")
        client.exists.side_effect = ConnectionError("Redis is unavailable")
        with mock.patch.dict(sys.modules, {"redis": make_redis_module(client)}):
            cache = RedisAlertCache(REDIS_URL)
            self.assertFalse(cache.has_alert("azure:Storage"))
            cache.set_alert("azure:Storage", timedelta(minutes=5))
            self.assertTrue(cache.has_alert("azure:Storage"))

    def test_falls_back_to_memory_without_redis_package(self) -> None:
        with mock.patch.dict(sys.modules, {"redis": None}):
            cache = RedisAlertCache(REDIS_URL)
            cache.set_alert("aws:S3", timedelta(minutes=5))
            self.assertTrue(cache.has_alert("aws:S3"))

    def test_memory_fallback_expires_entries(self) -> None:
        with mock.patch.dict(sys.modules, {"redis": None}):
            cache = RedisAlertCache(REDIS_URL)
            with mock.patch("src.storage.redis_cache.time.time", return_value=1000.0):
                cache.set_alert("aws:Lambda", timedelta(seconds=60))
                self.assertTrue(cache.has_alert("aws:Lambda"))
            with mock.patch("src.storage.redis_cache.time.time", return_value=1061.0):
                self.assertFalse(cache.has_alert("aws:Lambda"))
            self.assertNotIn("aws:Lambda", cache._memory)


if __name__ == "__main__":
    unittest.main()
