from __future__ import annotations

import json
import random
import time
from typing import Callable
from urllib.parse import unquote_plus

import requests

from const import DEFAULT_HTTP_TIMEOUT, DEFAULT_RETRY_COUNT, DEFAULT_RETRY_WAIT_TIME
from log import logger


def check_tencent_game_common_status_code(response: requests.Response) -> Exception | None:
    """
    检查是否属于腾讯游戏接口返回请求过快/网关超时的情况（参考 djc_helper/network.py）
    """
    if response.status_code == 401 and "您的速度过快或参数非法，请重试哦" in response.text:
        wait_seconds = 0.1 + random.random()
        logger.warning(f"请求过快，等待 {wait_seconds:.2f} 秒后重试")
        time.sleep(wait_seconds)
        return Exception("请求过快")
    elif response.status_code == 504 and "504 Gateway Time-out" in response.text:
        wait_seconds = 0.1 + random.random()
        logger.warning(f"网关超时，等待 {wait_seconds:.2f} 秒后重试")
        time.sleep(wait_seconds)
        return Exception("网关超时")

    return None


def fix_encoding(res: requests.Response) -> None:
    if res.encoding not in ["gbk"]:
        res.encoding = "utf-8"


def is_request_ok(data) -> bool:
    success = True
    try:
        if type(data) is dict:
            return_code_keys = ["ret", "code", "iRet", "status", "ecode"]
            for key in return_code_keys:
                if key in data:
                    val = data[key]
                    if key == "status":
                        if type(val) is str and not val.isdigit():
                            success = False
                        else:
                            success = int(val) in [0, 1, 200]
                    else:
                        success = int(val) == 0
                    break
        elif type(data) is int:
            success = data == 0
    except Exception as e:
        logger.error(f"is_request_ok parse failed data={data}, exception={e}")

    return success


def jsonp2json(jsonp_str: str, is_normal_jsonp: bool = True, need_unquote: bool = True) -> dict:
    """解析 jsonp 响应（参考 djc_helper/network.py 的 jsonp2json）"""
    if is_normal_jsonp:
        left_idx = jsonp_str.index("(")
        right_idx = jsonp_str.rindex(")")
        return json.loads(jsonp_str[left_idx + 1 : right_idx])

    # dnf 返回的 jsonp 比较诡异，需要特殊处理
    left_idx = jsonp_str.index("{")
    right_idx = jsonp_str.rindex("}")
    jsonp_str = jsonp_str[left_idx + 1 : right_idx]

    json_res = {}
    for kv in jsonp_str.split(","):
        try:
            k, v = kv.strip().split(":", 1)
            if v[0] == "'":
                v = v[1:-1]  # 去除前后的''
            if need_unquote:
                json_res[k] = unquote_plus(v)
            else:
                json_res[k] = v
        except Exception:
            pass

    return json_res


def pretty_json(data, pretty: bool = False, need_unquote: bool = True) -> str:
    if data is None:
        return str(data)

    json_str = json.dumps(data, ensure_ascii=False, indent=2) if pretty else json.dumps(data, ensure_ascii=False)
    if need_unquote:
        json_str = unquote_plus(json_str)

    return json_str


def process_result(
    ctx: str,
    res: requests.Response,
    pretty: bool = False,
    print_res: bool = True,
    is_jsonp: bool = False,
    is_normal_jsonp: bool = False,
    need_unquote: bool = True,
    prefix_to_remove: str = "",
    suffix_to_remove: str = "",
) -> dict:
    fix_encoding(res)

    if is_jsonp:
        data = jsonp2json(res.text, is_normal_jsonp, need_unquote)
    else:
        json_text = res.text

        if prefix_to_remove != "":
            json_text = json_text[len(prefix_to_remove) :] if json_text.startswith(prefix_to_remove) else json_text
        if suffix_to_remove != "":
            json_text = json_text[: -len(suffix_to_remove)] if json_text.endswith(suffix_to_remove) else json_text

        for _ in range(10):
            try:
                data = json.loads(json_text)
                break
            except json.JSONDecodeError as e:
                if e.msg == "Extra data":
                    # 道聚城偶尔会在末尾多加一个 json 串，尝试移除最后一个左括号及之后的内容
                    logger.debug(f"响应末尾有额外数据，尝试清理: {json_text[-60:]}")
                    json_text = json_text[: json_text.rindex("{")]
                else:
                    raise e

    success = is_request_ok(data)
    log_func = logger.info if (success or not print_res) else logger.error
    log_func(f"{ctx}\t{pretty_json(data, pretty)}")

    return data


def try_request(
    request_fn: Callable[[], requests.Response],
    max_retry_count: int = DEFAULT_RETRY_COUNT,
    retry_wait_time: float = DEFAULT_RETRY_WAIT_TIME,
    check_fn: Callable[[requests.Response], Exception | None] | None = check_tencent_game_common_status_code,
) -> requests.Response | None:
    """带重试的请求封装（参考 djc_helper/network.py 的 try_request）"""
    for i in range(max_retry_count):
        try:
            response: requests.Response = request_fn()
            fix_encoding(response)

            if check_fn is not None:
                check_exception = check_fn(response)
                if check_exception is not None:
                    raise check_exception

            return response
        except Exception as exc:
            wait_time = retry_wait_time
            logger.warning(f"{i + 1}/{max_retry_count}: request failed: {exc}, 等待 {wait_time}s 后重试")
            if i + 1 != max_retry_count:
                time.sleep(wait_time)

    logger.error(f"重试 {max_retry_count} 次后仍失败")
    return None


class Network:
    """带登录态的 HTTP 请求封装（参考 djc_helper/network.py 的 Network 类）"""

    def __init__(
        self,
        uin: str = "",
        skey: str = "",
        p_skey: str = "",
        http_timeout: int = DEFAULT_HTTP_TIMEOUT,
        max_retry_count: int = DEFAULT_RETRY_COUNT,
        retry_wait_time: float = DEFAULT_RETRY_WAIT_TIME,
    ):
        self.uin = uin
        self.skey = skey
        self.p_skey = p_skey
        self.http_timeout = http_timeout
        self.max_retry_count = max_retry_count
        self.retry_wait_time = retry_wait_time

        self.base_cookies = f"uin={uin}; skey={skey}; p_skey={p_skey};"
        self.base_headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Referer": "https://dnf.qq.com/",
            "Connection": "Keep-Alive",
            "Accept-Encoding": "gzip",
            "Cookie": self.base_cookies,
        }

    @property
    def is_logged_in(self) -> bool:
        return bool(self.uin and self.skey)

    def get(
        self,
        ctx: str,
        url: str,
        pretty: bool = False,
        print_res: bool = True,
        is_jsonp: bool = False,
        is_normal_jsonp: bool = False,
        need_unquote: bool = True,
        extra_cookies: str = "",
        extra_headers: dict[str, str] | None = None,
        use_this_cookies: str = "",
        prefix_to_remove: str = "",
        suffix_to_remove: str = "",
    ) -> dict:
        cookies = self.base_cookies + extra_cookies
        if use_this_cookies != "":
            cookies = use_this_cookies

        get_headers = {**self.base_headers, "Cookie": cookies}
        if extra_headers is not None:
            get_headers = {**get_headers, **extra_headers}

        res = try_request(
            lambda: requests.get(url, headers=get_headers, timeout=self.http_timeout),
            self.max_retry_count,
            self.retry_wait_time,
        )
        if res is None:
            return {}

        return process_result(
            ctx, res, pretty, print_res, is_jsonp, is_normal_jsonp, need_unquote, prefix_to_remove, suffix_to_remove
        )

    def post(
        self,
        ctx: str,
        url: str,
        data=None,
        json=None,
        pretty: bool = False,
        print_res: bool = True,
        is_jsonp: bool = False,
        is_normal_jsonp: bool = False,
        need_unquote: bool = True,
        extra_cookies: str = "",
        extra_headers: dict[str, str] | None = None,
        use_this_cookies: str = "",
        prefix_to_remove: str = "",
        suffix_to_remove: str = "",
    ) -> dict:
        cookies = self.base_cookies + extra_cookies
        if use_this_cookies != "":
            cookies = use_this_cookies

        content_type = "application/json" if (data is None and json is not None) else "application/x-www-form-urlencoded"
        post_headers = {**self.base_headers, "Content-Type": content_type, "Cookie": cookies}
        if extra_headers is not None:
            post_headers = {**post_headers, **extra_headers}

        res = try_request(
            lambda: requests.post(url, data=data, json=json, headers=post_headers, timeout=self.http_timeout),
            self.max_retry_count,
            self.retry_wait_time,
        )
        if res is None:
            return {}

        return process_result(
            ctx, res, pretty, print_res, is_jsonp, is_normal_jsonp, need_unquote, prefix_to_remove, suffix_to_remove
        )