# colg 登录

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


@dataclass
class LoginResult:
    uin: str
    identification: str
    st_p: str
    client_token: str
    web_user_token: str
    
    @property
    def is_valid(self) -> bool:
        return all([self.uin, self.identification, self.st_p, self.client_token, self.web_user_token])
    @classmethod
    def load(cls) -> LoginResult | None:
        if not os.path.exists("login_result.json"):
            return None
        with open("login_result.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls(**data)

    def save(self) -> None:
        with open("login_result.json", "w", encoding="utf-8") as f:
            json.dump(asdict(self), f, ensure_ascii=False, indent=4)
class colglogin:
    def __init__(self, headless: bool = True):
        self.headless = headless
        self.driver = None

    def _setup_driver(self) -> None:
        options = Options()
        if self.headless:
            options.add_argument("--headless")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        service = Service()
        self.driver = webdriver.Chrome(service=service, options=options)

    def login(self, timeout: int = 60) -> LoginResult | None:
        self._setup_driver()
        try:
            self.driver.get("https://www.colg.cn/login")
            WebDriverWait(self.driver, timeout).until(
                EC.presence_of_element_located((By.ID, "login-form"))
            )
            print("请在浏览器中完成登录操作...")
            WebDriverWait(self.driver, timeout).until(
                EC.url_contains("https://www.colg.cn/")
            )
            cookies = {cookie['name']: cookie['value'] for cookie in self.driver.get_cookies()}
            login_result = LoginResult(
                uin=cookies.get("6KaR_be18_connect_uin", ""),
                identification=cookies.get("6KaR_be18_dz_identification", ""),
                st_p=cookies.get("6KaR_be18_st_p", ""),
                client_token=cookies.get("6KaR_be18_client_token", ""),
                web_user_token=cookies.get("6KaR_be18_web_user_token", ""),

            )
            if login_result.is_valid:
                return login_result
            else:
                print("登录失败，未获取到有效凭证")
                return None
        finally:
            if self.driver:
                self.driver.quit()
    
