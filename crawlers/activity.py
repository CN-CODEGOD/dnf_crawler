from __future__ import annotations

import json
import random
import string
import time
from urllib.parse import quote_plus

import requests

from const import CELEBRATION_URL
from log import logger
from qq_login import LoginResult


class ActivityCrawler:
    def __init__(self, login_result: LoginResult):
        
        self.login_result = login_result

    def _build_cookie_string(self) -> str:
        cookies = []
        for name in ["RK", "ptcz", "eas_sid", "o2_uin", "uin", "skey", "p_uin", "pt4_token", "p_skey"]:
            value = ""
            if hasattr(self.login_result, name.lower()):
                value = getattr(self.login_result, name.lower(), "")
            if value:
                cookies.append(f"{name}={value}")
        return "; ".join(cookies)

    def _build_milo_tag(self) -> str:
        stamp = int(time.time() * 1000)
        suffix = "".join(random.choices(string.ascii_letters + string.digits, k=6))
        return f"AMS-dnf-{stamp}-{suffix}"

    def _fetch_ams_ide(
        self,
        iChartId: str = "593736",
        iSubChartId: str = "593736",
        sIdeToken: str = "bmbBAw",
        sInvite: str = "b0VuTDk4Um1aRmxRSXl2dm9vZkNsQT09",
        eas_url: str = "http%3A%2F%2Fdnf.qq.com%2Fcp%2Fcelebration%2Fguest.html",
        eas_refer: str = "http%3A%2F%2Fdnf.qq.com%2Fcp%2Fcelebration%2Fguest.html%3Freqid%3D3b7b2d24-39dd-412f-8934-e1d6ede47c07%26version%3D27",

    ) -> dict:
        """向 AMS IDE 接口发起活动请求，并返回原始 JSON 结果。"""
        url = "https://comm.ams.game.qq.com/ide/"

        cookie_string = self._build_cookie_string()
        if not cookie_string:
            logger.warning("登录态中缺少 AMS 需要的 cookie，IDE 请求可能会被拒绝")

        eas_url_encoded = quote_plus(eas_url)
        eas_refer = f"{eas_url}?reqid={int(time.time() * 1000)}&version=27"
        eas_refer_encoded = quote_plus(eas_refer)

        payload = {
            "iChartId": str(iChartId),
            "iSubChartId": str(iSubChartId),
            "sIdeToken": sIdeToken,
            "e_code": "0",
            "g_code": "0",
            "eas_url": eas_url_encoded,
            "eas_refer": eas_refer_encoded,
            "sMiloTag": self._build_milo_tag(),
            "sInvite": sInvite,
        }

        headers = {
            "accept": "application/json, text/plain, */*",
            "accept-language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "content-type": "application/x-www-form-urlencoded",
            "priority": "u=1, i",
            "sec-ch-ua": '"Google Chrome";v="149", "Chromium";v="149", "Not)A;Brand";v="24"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Linux"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-site",
            "Referer": "https://dnf.qq.com/",
            "Cookie": cookie_string,
        }

        body = "&".join(f"{key}={value}" for key, value in payload.items())
        logger.info(f"ActivityCrawler: POST {url}")
        logger.debug(f"IDE body: {body}")

        response = requests.post(url, headers=headers, data=body, timeout=20)
        logger.info(f"ActivityCrawler: HTTP {response.status_code}")

        try:
            data = response.json()
        except ValueError:
            text = response.text.strip()
            logger.warning(f"AMS IDE 返回非 JSON: {text[:500]}")
            data = {"raw": text}

        ret_code = data.get("ret", data.get("iRet"))
        if ret_code == 0:
            logger.info("AMS IDE 请求成功")
        elif str(ret_code) == "7002":
            logger.warning(f"AMS IDE 业务拒绝: {data.get('sMsg') or data.get('jData', {}).get('sMsg')}")
        else:
            logger.warning(f"AMS IDE 返回非成功状态: ret={ret_code}, body={data}")

        return data

    def run_once(self) -> dict:
        logger.info("ActivityCrawler run_once() 执行中...")
        logger.info(f"当前登录 uin={self.login_result.uin}")
        try:
            result = self._fetch_ams_ide()
            ret_code = result.get("ret", result.get("iRet"))
            status = "ok" if ret_code == 0 else "rejected" if str(ret_code) == "7002" else "error"
            return {
                "status": status,
                "uin": self.login_result.uin,
                "ret": ret_code,
                "msg": result.get("sMsg") or result.get("jData", {}).get("sMsg") or "",
                "data": result,
            }
        except Exception as exc:
            logger.exception("ActivityCrawler run_once() 失败")
            return {"status": "error", "uin": self.login_result.uin, "error": str(exc)}

    def _loop(self, interval: float) -> None:
        logger.info(f"ActivityCrawler 开始循环抓取，间隔: {interval}s")
        while True:
            try:
                self.run_once()
            except Exception:
                logger.exception("ActivityCrawler 循环抓取时发生异常")
            time.sleep(interval)

