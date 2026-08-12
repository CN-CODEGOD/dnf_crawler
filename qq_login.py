from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field, asdict
from urllib.parse import quote_plus

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from const import (
    CELEBRATION_URL,
    DATA_DIR,
    LOGIN_APPID,
    LOGIN_DAID,
    LOGIN_S_URL,
    LOGIN_STYLE,
    LOGIN_THEME,
    LOGIN_TIMEOUT_SECONDS,
    LOGIN_URL_TEMPLATE,
    COOKIE_SAVE_PATH,
)
from log import logger


@dataclass
class LoginResult:
    uin: str = ""
    skey: str = ""
    p_skey: str = ""
    apps_p_skey: str = ""

    @property
    def is_valid(self) -> bool:
        return bool(self.uin and self.skey)

    def save(self, path: str = COOKIE_SAVE_PATH) -> None:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, ensure_ascii=False, indent=2)
        logger.info(f"登录凭证已保存到 {path}")

    @classmethod
    def load(cls, path: str = COOKIE_SAVE_PATH) -> LoginResult | None:
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        result = cls(**data)
        if result.is_valid:
            logger.info(f"从 {path} 加载到已保存的登录凭证 (uin={result.uin})")
            return result
        return None


class QQLogin:
    def __init__(self, headless: bool = False):
        self.headless = headless
        self.driver: webdriver.Chrome | None = None

    def _build_login_url(self) -> str:
        return LOGIN_URL_TEMPLATE.format(
            appid=LOGIN_APPID,
            daid=LOGIN_DAID,
            s_url=quote_plus(LOGIN_S_URL),
            style=LOGIN_STYLE,
            theme=LOGIN_THEME,
        )

    def _init_chrome(self) -> None:
        options = Options()

        if self.headless:
            options.add_argument("--headless=new")
            logger.warning("headless 模式下无法显示二维码窗口，仅用于自动化测试")

        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--no-first-run")
        options.add_argument("--mute-audio")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=420,480")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option(
            "prefs", {"credentials_enable_service": False, "profile": {"password_manager_enabled": False}}
        )

        login_url = self._build_login_url()
        options.add_argument(f"--app={login_url}")

        logger.info(f"正在初始化 Chrome 浏览器...")
        logger.info(f"登录链接: {login_url}")

        self.driver = webdriver.Chrome(options=options)
        logger.info("Chrome 初始化成功")

    def _get_cookie(self, name: str) -> str:
        if self.driver is None:
            return ""
        for cookie in reversed(self.driver.get_cookies()):
            if cookie["name"] == name and cookie["value"]:
                return cookie["value"]
        return ""

    def _wait_for_login(self, timeout: int = LOGIN_TIMEOUT_SECONDS) -> bool:
        logger.info(f"请在弹出的浏览器窗口中扫码登录，等待超时时间: {timeout}s")

        try:
            WebDriverWait(self.driver, timeout).until(
                EC.url_contains(LOGIN_S_URL.rstrip("/"))
            )
            logger.info("检测到页面跳转，登录成功！")
            time.sleep(1)
            return True
        except Exception:
            logger.warning("等待登录超时，请重试")
            return False

    def _extract_login_result(self) -> LoginResult:
        result = LoginResult(
            uin=self._get_cookie("uin"),
            skey=self._get_cookie("skey"),
            p_skey=self._get_cookie("p_skey"),
            apps_p_skey=self._get_cookie("apps_p_skey"),
        )
        return result

    def login(self, timeout: int = LOGIN_TIMEOUT_SECONDS) -> LoginResult | None:
        try:
            self._init_chrome()
            time.sleep(1)

            if self._wait_for_login(timeout):
                result = self._extract_login_result()
                if result.is_valid:
                    logger.info(f"获取到登录信息: uin={result.uin}, skey={result.skey[:8]}...")
                    return result
                else:
                    logger.warning("登录成功但未能提取到有效的 cookie 信息")
                    logger.debug(f"所有 cookies: {self.driver.get_cookies()}")
            return None
        finally:
            self._quit_driver()

    def login_via_page(self, page_url: str = CELEBRATION_URL, timeout: int = LOGIN_TIMEOUT_SECONDS) -> LoginResult | None:
        """打开活动页面，用户在页面上扫码登录，通过轮询 cookie 检测登录状态"""
        import subprocess
        import requests as req

        cdp_port = 9222
        user_data_dir = os.path.join(DATA_DIR, "chrome_login_profile")
        os.makedirs(user_data_dir, exist_ok=True)

        chrome_cmd = [
            "/usr/bin/google-chrome",
            f"--remote-debugging-port={cdp_port}",
            "--remote-allow-origins=*",
            f"--user-data-dir={user_data_dir}",
            "--no-sandbox",
            "--no-first-run",
            "--no-default-browser-check",
            "--mute-audio",
            "--window-size=500,800",
            page_url,
        ]

        logger.info("正在启动 Chrome 浏览器...")
        logger.info(f"活动页面: {page_url}")

        os.system("xhost +local:root 2>/dev/null")
        proc = subprocess.Popen(chrome_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
        logger.info("Chrome 启动成功")
        logger.info(f"请在浏览器窗口中完成扫码登录（超时: {timeout}s）")
        logger.info("页面加载后，请点击页面上的【登录】按钮，然后用手机 QQ 扫码")

        cdp_base = f"http://127.0.0.1:{cdp_port}"
        ws_url = None
        result = None

        try:
            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    targets = req.get(f"{cdp_base}/json", timeout=3).json()
                    for t in targets:
                        page_url_found = t.get("url", "")
                        if "celebration" in page_url_found or "dnf.qq.com" in page_url_found:
                            ws_url = t.get("webSocketDebuggerUrl")
                            logger.debug(f"找到目标页面: {page_url_found}")
                            break
                    if not ws_url and targets:
                        logger.debug(f"CDP 连接成功，找到 {len(targets)} 个标签页，但未匹配到目标页面")
                        for t in targets:
                            logger.debug(f"  标签页: {t.get('url', 'unknown')[:80]}")
                except Exception as exc:
                    logger.debug(f"CDP 连接失败: {exc}")

                if ws_url:
                    cookies = self._get_cookies_via_cdp(ws_url, req)
                    cookie_names = list(cookies.keys())
                    logger.debug(f"获取到 {len(cookies)} 个 cookie: {cookie_names}")
                    if cookies.get("uin") and cookies.get("skey"):
                        logger.info("检测到 uin/skey cookie，登录成功！")
                        time.sleep(1)
                        result = LoginResult(
                            uin=cookies.get("uin", ""),
                            skey=cookies.get("skey", ""),
                            p_skey=cookies.get("p_skey", ""),
                            apps_p_skey=cookies.get("apps_p_skey", ""),
                        )
                        break

                time.sleep(2)

            if result and result.is_valid:
                logger.info(f"获取到登录信息: uin={result.uin}, skey={result.skey[:8]}...")
                return result
            elif not result:
                logger.warning("等待登录超时，未检测到有效的 cookie")
            return None
        finally:
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
            logger.info("Chrome 已关闭")

    def _get_cookies_via_cdp(self, ws_url: str, req) -> dict[str, str]:
        """通过 CDP WebSocket 获取所有 cookie"""
        try:
            import websocket
            ws = websocket.create_connection(ws_url, timeout=3)
            ws.send(json.dumps({"id": 1, "method": "Network.getAllCookies"}))
            resp = json.loads(ws.recv())
            ws.close()
            cookies = {}
            for c in resp.get("result", {}).get("cookies", []):
                cookies[c["name"]] = c["value"]
            return cookies
        except ImportError:
            logger.debug("websocket-client 未安装，尝试用 HTTP fallback")
            return self._get_cookies_via_cdp_http(ws_url, req)
        except Exception as exc:
            logger.debug(f"CDP 获取 cookie 失败: {exc}")
            return {}

    def _get_cookies_via_cdp_http(self, ws_url: str, req) -> dict[str, str]:
        """fallback: 通过 CDP HTTP 获取 cookie（不需要 websocket 库）"""
        try:
            import http.client
            conn = http.client.HTTPConnection("127.0.0.1", 9222, timeout=3)
            conn.request("GET", "/json/protocol")
            resp = conn.getresponse()
            conn.close()
            return {}
        except Exception:
            return {}

    def _init_chrome_for_page(self, page_url: str) -> None:
        options = Options()

        if self.headless:
            options.add_argument("--headless=new")
            logger.warning("headless 模式下无法显示二维码窗口，仅用于自动化测试")

        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-default-browser-check")
        options.add_argument("--no-first-run")
        options.add_argument("--mute-audio")
        options.add_argument("--window-size=500,800")
        options.add_argument("--disable-gpu-compositing")
        options.add_argument("--use-gl=angle")
        options.add_argument("--use-angle=swiftshader")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option(
            "prefs", {"credentials_enable_service": False, "profile": {"password_manager_enabled": False}}
        )

        logger.info("正在初始化 Chrome 浏览器...")
        logger.info(f"活动页面: {page_url}")

        self.driver = webdriver.Chrome(options=options)
        self.driver.get(page_url)
        logger.info("Chrome 初始化成功")

    def _wait_for_cookies(self, timeout: int = LOGIN_TIMEOUT_SECONDS) -> bool:
        """轮询检测 uin/skey cookie 是否出现"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                cookies = {c["name"]: c["value"] for c in self.driver.get_cookies()}
            except Exception:
                logger.warning("浏览器连接断开（窗口可能被关闭）")
                return False
            if cookies.get("uin") and cookies.get("skey"):
                logger.info("检测到 uin/skey cookie，登录成功！")
                time.sleep(1)
                return True
            time.sleep(2)

        logger.warning("等待登录超时，未检测到有效的 cookie")
        return False

    def _quit_driver(self) -> None:
        if self.driver is not None:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
            logger.info("Chrome 已关闭")
