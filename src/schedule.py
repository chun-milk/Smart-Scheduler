"""
日程核心逻辑（纯 Python）。
零基础重点：这里只处理数据——一条日程长什么样、怎么校验、怎么排序。
不联网、不读密钥、不碰网页，所以可以单独、稳定地测试。
"""

from datetime import date, datetime

# 允许的日期格式，例如 2026-12-25
DATE_FORMAT = "%Y-%m-%d"


class ScheduleError(ValueError):
    """日程数据不合法时抛出，交给上层显示成友好提示。"""


def make_event(title, event_date, event_time, location=""):
    """
    造一条日程。校验不通过就抛 ScheduleError。
    - title: 非空、去掉首尾空格后 1~50 字
    - event_date: 严格 YYYY-MM-DD，且是真实存在的日期
    - event_time: 严格 HH:MM（24 小时制，00:00~23:59）
    - location: 可空，最长 50 字
    """
    if not isinstance(title, str) or not title.strip():
        raise ScheduleError("标题不能为空")
    title = title.strip()
    if len(title) > 50:
        raise ScheduleError("标题不能超过 50 个字")

    if not isinstance(event_date, str):
        raise ScheduleError("日期必须是 YYYY-MM-DD 格式")
    try:
        parsed = datetime.strptime(event_date.strip(), DATE_FORMAT).date()
    except ValueError:
        raise ScheduleError("日期不是有效的 YYYY-MM-DD，例如 2026-12-25")
    # strptime 对 "2026-2-5" 也会放过，这里要求严格补零格式
    if parsed.strftime(DATE_FORMAT) != event_date.strip():
        raise ScheduleError("日期必须补零，写成 YYYY-MM-DD，例如 2026-02-05")

    if not isinstance(event_time, str):
        raise ScheduleError("时间必须是 HH:MM 格式")
    time_text = event_time.strip()
    if len(time_text) != 5 or time_text[2] != ":":
        raise ScheduleError("时间必须写成 HH:MM，例如 09:30")
    try:
        hour = int(time_text[:2])
        minute = int(time_text[3:])
    except ValueError:
        raise ScheduleError("时间必须是数字，例如 09:30")
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ScheduleError("时间超出范围：小时 00-23，分钟 00-59")

    if location is None:
        location = ""
    if not isinstance(location, str):
        raise ScheduleError("地点必须是文字")
    location = location.strip()
    if len(location) > 50:
        raise ScheduleError("地点不能超过 50 个字")

    return {
        "title": title,
        "date": event_date.strip(),
        "time": time_text,
        "location": location,
    }


def sort_events(events):
    """按 (日期, 时间) 升序返回新列表，不改原列表。"""
    return sorted(events, key=lambda e: (e["date"], e["time"]))


def validate_event_dict(raw):
    """
    校验一条"来自模型"的日程字典。这是 F3 的安全闸门：
    模型输出不可信，字段缺失、类型不对、超范围一律拒绝。
    成功返回规范化的 dict，失败抛 ScheduleError。
    """
    if not isinstance(raw, dict):
        raise ScheduleError("一条日程必须是对象")
    required = ("title", "date", "time")
    for key in required:
        if key not in raw:
            raise ScheduleError("日程缺少必需字段：%s" % key)
    # 只挑白名单字段，忽略模型多塞的额外字段
    return make_event(
        raw["title"],
        raw["date"],
        raw["time"],
        raw.get("location", ""),
    )
