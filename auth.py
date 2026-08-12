from __future__ import annotations

import time
from dataclasses import dataclass

import requests

from const import DATA_DIR
from log import logger
from qq_login import LoginResult


@dataclass
class AuthStatus:
    valid: bool
    uin: str = ""
    reason: str = ""


_AUTH_CHECK_URLS = [
    "https://dnf.qq.com/cp/celebration/index.html",
    "https://act.dnf.qq.com/",
]


class AuthChecker:
    def __init__(self, login_result: LoginResult):
        self.lr = login_result
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Referer": "https://dnf.qq.com/",
        })
        self._inject_cookies()

    def _inject_cookies(self) -> None:
        domain = ".qq.com"
        for name, value in [
            ("uin", self.lr.uin),
            ("skey", self.lr.skey),
            ("p_skey", self.lr.p_skey),
            ("apps_p_skey", self.lr.apps_p_skey),
        ]:
            if value:
                self.session.cookies.set(name, value, domain=domain)

    def check(self) -> AuthStatus:
        if not self.lr.is_valid:
            return AuthStatus(valid=False, reason="登录凭证缺失 (uin/skey 为空)")

        for url in _AUTH_CHECK_URLS:
            status = self._check_url(url)
            if status.valid:
                return status

        return AuthStatus(
            valid=False,
            uin=self.lr.uin,
            reason="所有鉴权接口均验证失败，skey 可能已过期，请重新登录",
        )

    def _check_url(self, url: str) -> AuthStatus:
        try:
            resp = self.session.get(url, timeout=10, allow_redirects=True)
        except requests.RequestException as exc:
            logger.debug(f"鉴权请求失败 [{url}]: {exc}")
            return AuthStatus(valid=False, uin=self.lr.uin, reason=f"请求失败: {exc}")

        final_url = resp.url
        if "ptlogin2" in final_url or "login" in final_url.lower():
            logger.debug(f"skey 已失效，被重定向到登录页: {final_url}")
            return AuthStatus(valid=False, uin=self.lr.uin, reason="skey 已失效，被重定向到登录页")

        if resp.status_code == 200:
            return AuthStatus(valid=True, uin=self.lr.uin, reason=f"鉴权通过 ({url})")

        if resp.status_code in (403, 302):
            return AuthStatus(valid=False, uin=self.lr.uin, reason=f"HTTP {resp.status_code}，凭证可能已过期")

        return AuthStatus(valid=False, uin=self.lr.uin, reason=f"HTTP {resp.status_code}")
