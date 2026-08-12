#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys

from auth import AuthChecker
from config import config
from crawlers.activity import ActivityCrawler
from log import setup_logging, logger
from qq_login import QQLogin, LoginResult


def _login_or_load(force: bool, headless: bool, timeout: int, page: bool) -> LoginResult:
    login_result = LoginResult.load()
    if login_result and not force:
        logger.info(f"已有有效登录凭证 (uin={login_result.uin})，直接复用当前凭证")
        return login_result

    qq = QQLogin(headless=headless)
    if page:
        from const import CELEBRATION_URL
        result = qq.login_via_page(page_url=CELEBRATION_URL, timeout=timeout)
    else:
        result = qq.login(timeout=timeout)

    if result is None:
        logger.error("登录失败，未获取到有效凭证")
        raise RuntimeError("登录失败，未获取到有效凭证")

    result.save()
    logger.info("登录流程完成，凭证已保存")
    return result



def cmd_login(args: argparse.Namespace) -> None:
    login_result = _login_or_load(force=args.force, headless=args.headless, timeout=args.timeout, page=getattr(args, "page", False))
    if getattr(args, "verify", False):
        _verify_auth(login_result)
    _run_crawlers(login_result, getattr(args, "targets", None), getattr(args, "loop", False))


def _verify_auth(login_result: LoginResult) -> None:
    logger.info("正在验证鉴权状态...")
    checker = AuthChecker(login_result)
    status = checker.check()
    if status.valid:
        logger.info(f"鉴权有效: uin={status.uin}")
    else:
        logger.warning(f"鉴权失败: {status.reason}")


def cmd_check(args: argparse.Namespace) -> None:
    result = LoginResult.load()
    if result:
        logger.info(f"已登录: uin={result.uin}")
        logger.info(f"  skey:       {result.skey[:12]}..." if len(result.skey) > 12 else f"  skey:       {result.skey}")
        logger.info(f"  p_skey:     {result.p_skey[:12]}..." if len(result.p_skey) > 12 else f"  p_skey:     {result.p_skey}")
        if getattr(args, "verify", False):
            _verify_auth(result)
    else:
        logger.info("未找到有效的登录凭证，请先运行: python main.py login")


def cmd_crawl(args: argparse.Namespace) -> None:
    login_result = LoginResult.load()
    if not login_result:
        logger.error("未登录，请先运行: python main.py login")
        sys.exit(1)

    _run_crawlers(login_result, getattr(args, "targets", None), getattr(args, "loop", False))


def _run_crawlers(login_result: LoginResult, targets: list[str] | None, loop: bool) -> None:
    targets = targets or ["activity"]

    crawler_map = {
        "activity": ActivityCrawler,
    }
    interval_map = {
        "activity": config.activity_crawler.interval_seconds,
    }

    for target in targets:
        if target not in crawler_map:
            logger.warning(f"未知爬虫目标: {target}，可选项: {', '.join(crawler_map)}")
            continue

        crawler = crawler_map[target](login_result)
        interval = interval_map[target] if loop else 0
        if interval == 0:
            crawler.run_once()
        else:
            crawler._loop(interval)


def _run_default_flow(force: bool = False, headless: bool = False, timeout: int = 180, verify: bool = True, page: bool = False, targets: list[str] | None = None, loop: bool = False) -> None:
    logger.info("启动默认流程： 验证 （登录）-> 爬取")
    login_result = _login_or_load(force=force, headless=headless, timeout=timeout, page=page)
    if verify:
        _verify_auth(login_result)
    _run_crawlers(login_result, targets or ["activity"], loop)
def _login_flow (force: bool = False, headless: bool = False, timeout: int = 180, verify: bool = True, page: bool = False, targets: list[str] | None = None, loop: bool = False) -> None:
     logger.info("启动默认流程：重新登录 -> 验证 -> 爬取")
     login_result = _login_or_load(force=force, headless=headless, timeout=timeout, page=page)
     if verify:
            _verify_auth(login_result)
     _run_crawlers(login_result, targets or ["activity"], loop)
def main() -> None:
    parser = argparse.ArgumentParser(description="DNF 爬虫工具")
    parser.add_argument("--log-level", default="info", choices=["debug", "info", "warning", "error"])
    sub = parser.add_subparsers(dest="command")

    p_login = sub.add_parser("login", help="QQ 扫码登录并爬取")
    p_login.add_argument("--force", action="store_true", help="强制重新登录（忽略已保存的凭证）")
    p_login.add_argument("--headless", action="store_true", help="无头模式（不显示浏览器窗口）")
    p_login.add_argument("--timeout", type=int, default=180, help="登录超时时间（秒），默认 180")
    p_login.add_argument("--verify", action="store_true", help="登录后验证鉴权状态")
    p_login.add_argument("--page", action="store_true", help="打开活动页面扫码登录（而非直接打开 QQ 登录页）")
    p_login.add_argument("targets", nargs="*", help="登录后爬取的目标: activity")
    p_login.add_argument("--loop", action="store_true", help="循环执行（按配置的间隔）")

    p_check = sub.add_parser("check", help="检查当前登录状态")
    p_check.add_argument("--verify", action="store_true", help="在线验证 skey 是否有效")

    p_crawl = sub.add_parser("crawl", help="运行爬虫")
    p_crawl.add_argument("targets", nargs="*", help="爬虫目标: activity")
    p_crawl.add_argument("--loop", action="store_true", help="循环执行（按配置的间隔）")

    args = parser.parse_args()
    setup_logging(args.log_level)

    if args.command == "login":
     _login_flow(force=True, headless=False, timeout=180, verify=True, page=False, targets=["activity"], loop=False)
    else:
     _run_default_flow(force=False, headless=False, timeout=180, verify=True, page=False, targets=["activity"], loop=False)


if __name__ == "__main__":
    main()
