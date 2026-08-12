from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class LoginInfo:
    uin: str = ""
    skey: str = ""
    p_skey: str = ""
    apps_p_skey: str = ""


@dataclass
class ActInfo:
    """AMS 活动信息（参考 djc_helper/dao.py 的 AmsActInfo）"""

    iActivityId: str = ""
    sActivityName: str = ""
    dtBeginTime: str = ""
    dtEndTime: str = ""
    sPicUrl: str = ""
    sActUrl: str = ""
    sDesc: str = ""
    sArea: str = ""
    sRoleId: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> ActInfo:
        return cls(
            iActivityId=str(data.get("iActivityId", data.get("sActivityId", ""))),
            sActivityName=data.get("sActivityName", ""),
            dtBeginTime=data.get("dtBeginTime", data.get("sBeginTime", "")),
            dtEndTime=data.get("dtEndTime", data.get("sEndTime", "")),
            sPicUrl=data.get("sPicUrl", ""),
            sActUrl=data.get("sActUrl", ""),
            sDesc=data.get("sDesc", ""),
        )

    @property
    def is_expired(self) -> bool:
        if not self.dtEndTime:
            return False
        try:
            end = datetime.strptime(self.dtEndTime, "%Y-%m-%d %H:%M:%S")
            return datetime.now() > end
        except ValueError:
            return False

    def to_dict(self) -> dict:
        return {
            "iActivityId": self.iActivityId,
            "sActivityName": self.sActivityName,
            "dtBeginTime": self.dtBeginTime,
            "dtEndTime": self.dtEndTime,
            "sPicUrl": self.sPicUrl,
            "sActUrl": self.sActUrl,
            "sDesc": self.sDesc,
        }


@dataclass
class AuctionItem:
    """拍卖行商品信息"""

    item_id: str = ""
    item_name: str = ""
    price: int = 0
    count: int = 0
    seller: str = ""
    server: str = ""
    crawled_at: str = ""

    def to_dict(self) -> dict:
        return {
            "item_id": self.item_id,
            "item_name": self.item_name,
            "price": self.price,
            "count": self.count,
            "seller": self.seller,
            "server": self.server,
            "crawled_at": self.crawled_at,
        }


@dataclass
class CrawlRecord:
    """一次爬取任务的记录"""

    crawler_name: str = ""
    started_at: str = ""
    finished_at: str = ""
    item_count: int = 0
    success: bool = True
    error: str = ""
    data: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "crawler_name": self.crawler_name,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "item_count": self.item_count,
            "success": self.success,
            "error": self.error,
            "data": self.data,
        }