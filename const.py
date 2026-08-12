from __future__ import annotations

import os

APP_NAME = "dnf_crawler"
APP_VERSION = "0.1.0"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

DEFAULT_HTTP_TIMEOUT = 10
DEFAULT_RETRY_COUNT = 3
DEFAULT_RETRY_WAIT_TIME = 1.0

# QQ 登录相关
# appid=21000127, daid=8 对应 DNF 普通游戏活动
LOGIN_APPID = 21000127
LOGIN_DAID = 8
LOGIN_S_URL = "https://dnf.qq.com/"
LOGIN_STYLE = 23
LOGIN_THEME = 2

LOGIN_URL_TEMPLATE = (
    "https://xui.ptlogin2.qq.com/cgi-bin/xlogin"
    "?appid={appid}&daid={daid}&s_url={s_url}&style={style}&theme={theme}&target=self"
)

LOGIN_TIMEOUT_SECONDS = 180
COOKIE_SAVE_PATH = os.path.join(DATA_DIR, "cookies.json")

# 活动页面（落地页）登录
CELEBRATION_URL = "https://dnf.qq.com/cp/celebration/guest.html?sInvite=MDcxeW1TQXFZSFBaV1FOdGphOVFHUT09"
CELEBRATION_DOMAIN = "dnf.qq.com"
# COLG 活动页面（落地页）登录
COLG_URL  = "https://graph.qq.com/oauth2.0/show?which=Login&display=pc&response_type=code&client_id=10023324&redirect_uri=https%3A%2F%2Fbbs.colg.cn%2Fconnect.php%3Fmod%3Dlogin%26op%3Dcallback%26referer%3Dforum.php%253Fmod%253Dindex_v2&state=a8037ac4ed0e0387c00d6d8291041078&scope=get_user_info%2Cadd_share%2Cadd_t%2Cadd_pic_t%2Cget_repost_list"
COLG_DOMAIN = "bbs.colg.cn"