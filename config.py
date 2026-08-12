from __future__ import annotations

import os
import toml
from const import DEFAULT_HTTP_TIMEOUT, DEFAULT_RETRY_COUNT, DEFAULT_RETRY_WAIT_TIME, DATA_DIR


class RetryConfig:
    def __init__(self, data: dict | None = None):
        data = data or {}
        self.max_retry_count: int = data.get("max_retry_count", DEFAULT_RETRY_COUNT)
        self.retry_wait_time: float = data.get("retry_wait_time", DEFAULT_RETRY_WAIT_TIME)


class CrawlerConfig:
    def __init__(self, data: dict | None = None):
        data = data or {}
        self.enabled: bool = data.get("enabled", True)
        self.interval_seconds: float = data.get("interval_seconds", 60.0)


class Config:
    def __init__(self, path: str | None = None):
        self.path = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.toml")
        self._raw: dict = {}
        self.load()

    def load(self) -> None:
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                self._raw = toml.load(f)
        else:
            self._raw = {}

        common = self._raw.get("common", {})
        self.http_timeout: int = common.get("http_timeout", DEFAULT_HTTP_TIMEOUT)
        self.log_level: str = common.get("log_level", "info")
        self.data_dir: str = common.get("data_dir", DATA_DIR)
        self.retry = RetryConfig(self._raw.get("retry"))

        self.activity_crawler = CrawlerConfig(self._raw.get("crawler_activity"))
        self.auction_crawler = CrawlerConfig(self._raw.get("crawler_auction"))
        self.market_crawler = CrawlerConfig(self._raw.get("crawler_market"))

        auth = self._raw.get("auth", {})
        self.uin: str = auth.get("uin", "")
        self.skey: str = auth.get("skey", "")

    def save_default(self) -> None:
        default = {
            "common": {
                "http_timeout": DEFAULT_HTTP_TIMEOUT,
                "log_level": "info",
                "data_dir": DATA_DIR,
            },
            "retry": {
                "max_retry_count": DEFAULT_RETRY_COUNT,
                "retry_wait_time": DEFAULT_RETRY_WAIT_TIME,
            },
            "auth": {
                "uin": "",
                "skey": "",
            },
            "crawler_activity": {"enabled": True, "interval_seconds": 60},
            "crawler_auction": {"enabled": True, "interval_seconds": 30},
            "crawler_market": {"enabled": True, "interval_seconds": 60},
        }
        with open(self.path, "w", encoding="utf-8") as f:
            toml.dump(default, f)


config = Config()
