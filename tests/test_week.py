"""
F5 周视图 -> 测试。
纯函数测试，today 由参数固定，不依赖真实日期。
运行：pytest -q
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from schedule import ScheduleError, make_event, week_view


def test_week_returns_seven_days():
    """固定返回周一到周日 7 项。"""
    days = week_view([], "2026-12-20")  # 周日
    assert len(days) == 7
    assert days[0]["label"] == "周一"
    assert days[-1]["label"] == "周日"
    assert days[0]["date"] == "2026-12-14"
    assert days[-1]["date"] == "2026-12-20"


def test_week_monday_anchor():
    """参照日是周一时，那一周从当天开始。"""
    days = week_view([], "2026-12-21")  # 周一
    assert days[0]["date"] == "2026-12-21"
    assert days[-1]["date"] == "2026-12-27"


def test_week_groups_events_by_day():
    """日程归到对应那天，且当天内按时间升序。"""
    events = [
        make_event("班会", "2026-12-18", "09:00"),
        make_event("实验", "2026-12-18", "08:00"),
    ]
    days = week_view(events, "2026-12-20")
    friday = [d for d in days if d["date"] == "2026-12-18"][0]
    assert [e["title"] for e in friday["events"]] == ["实验", "班会"]


def test_week_excludes_other_weeks():
    """不在这一周的日程不显示。"""
    events = [
        make_event("本周", "2026-12-18", "09:00"),
        make_event("下周", "2026-12-25", "09:00"),
    ]
    days = week_view(events, "2026-12-20")
    all_shown = [e["title"] for d in days for e in d["events"]]
    assert "本周" in all_shown
    assert "下周" not in all_shown


def test_week_marks_today():
    """参照日那天要标记 is_today，且只有一天被标记。"""
    days = week_view([], "2026-12-20")
    marked = [d for d in days if d["is_today"]]
    assert len(marked) == 1
    assert marked[0]["date"] == "2026-12-20"


def test_week_crosses_month():
    """跨月的一周要正确处理（12-29 到 01-04）。"""
    days = week_view([], "2026-01-01")
    assert days[0]["date"] == "2025-12-29"
    assert days[-1]["date"] == "2026-01-04"


def test_week_bad_today():
    """today 格式错误要拒绝。"""
    with pytest.raises(ScheduleError):
        week_view([], "2026/12/20")
