from __future__ import annotations

import time

init_token_value = 5381


def get_acs_rf_token_for_ams(skey: str) -> int:
    """根据 skey 计算 g_tk 值（参考 djc_helper/sign.py 的 getACSRFTokenForAMS）"""
    skey_bytes = skey.encode()
    token = init_token_value
    for byte in skey_bytes:
        token += byte + (token << 5 & 0x7FFFFFFF)

    return token & 0x7FFFFFFF


def get_mill_seconds_unix() -> int:
    return int(time.time() * 1000.0)