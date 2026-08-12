python#!/usr/bin/env python3
"""用 Chrome 打开指定链接"""
import signal
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

url = "https://dnf.qq.com/cp/celebration/guest.html?sInvite=MDcxeW1TQXFZSFBaV1FOdGphOVFHUT09"

options = Options()
options.binary_location = "/usr/bin/google-chrome"

# 1. 基础容器与沙盒环境配置
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--disable-gpu")

# 2. 显式指定窗口大小，防止部分元素因视口为 0 无法渲染
options.add_argument("--window-size=1280,800")

# 3. 绕过腾讯等大厂的自动化特征检测 (关键)
options.add_argument("--disable-blink-features=AutomationControlled")
options.add_experimental_option("excludeSwitches", ["enable-automation"])
options.add_experimental_option('useAutomationExtension', False)

# 初始化 WebDriver (推荐显式传入 options)
driver = webdriver.Chrome(options=options)

# 4. 移除 --app 参数，改用标准的 get() 方法导航，确保 WebDriver 能够正确追踪渲染状态
driver.get(url)

def cleanup(sig, frame):
    print("\n正在关闭浏览器...")
    driver.quit()
    exit(0)

signal.signal(signal.SIGTERM, cleanup)
signal.signal(signal.SIGINT, cleanup)

print("页面已指令加载，正在保持运行状态...")
while True:
    time.sleep(60)