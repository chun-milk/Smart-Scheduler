"""
同学试用反馈引发的改进 -> 测试：
1. 日程加错能单独删掉（纯函数 remove_event）
2. 添加失败时表单值回填（app 层）
运行：pytest -q
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from schedule import ScheduleError, make_event, remove_event, tag_source


# ---------- 纯函数：删除单条日程 ----------

def test_remove_existing_event():
    """删掉存在的一条，返回新列表且标记成功。"""
    events = [
        tag_source(make_event("高数作业", "2026-12-25", "23:59"), "高数群"),
        tag_source(make_event("英语演讲", "2026-12-28", "08:00"), "英语群"),
    ]
    new_events, removed = remove_event(events, ("高数作业", "2026-12-25", "23:59", ""))
    assert removed is True
    assert len(new_events) == 1
    assert new_events[0]["title"] == "英语演讲"


def test_remove_does_not_mutate_original():
    """删除不改原列表（项目一贯的'不就地修改'习惯）。"""
    events = [make_event("班会", "2026-12-21", "09:00")]
    new_events, removed = remove_event(events, ("班会", "2026-12-21", "09:00", ""))
    assert removed is True
    assert len(events) == 1          # 原列表还在
    assert len(new_events) == 0      # 新列表已删掉


def test_remove_missing_event_returns_false():
    """删不存在的日程，返回 False 且不误删。"""
    events = [make_event("班会", "2026-12-21", "09:00")]
    new_events, removed = remove_event(events, ("不存在", "2026-12-21", "09:00", ""))
    assert removed is False
    assert len(new_events) == 1


def test_remove_by_event_dict():
    """既能按四元组删，也能直接按一条日程字典删。"""
    target = tag_source(make_event("考试", "2026-12-30", "10:00", "教三"), "高数群")
    events = [target, make_event("班会", "2026-12-21", "09:00")]
    new_events, removed = remove_event(events, target)
    assert removed is True
    assert [e["title"] for e in new_events] == ["班会"]


def test_remove_keeps_source_info():
    """删一条不影响其他条目的来源标签。"""
    events = [
        tag_source(make_event("A", "2026-12-25", "09:00"), "群1"),
        tag_source(make_event("B", "2026-12-26", "09:00"), "群2"),
    ]
    new_events, _ = remove_event(events, ("A", "2026-12-25", "09:00", ""))
    assert new_events[0]["source"] == "群2"


# ---------- app 层：端到端（Flask test_client） ----------

def _fresh_client():
    """每个测试用干净的日程表，避免互相污染。"""
    import app as A
    A.EVENTS = []
    A.CANDIDATES = []
    return A, A.app.test_client()


def test_web_add_and_delete():
    """网页添加一条 -> 删除 -> 日程表里不再出现。"""
    A, c = _fresh_client()
    c.post("/add", data={"title": "填错的日程", "date": "2026-12-25",
                         "time": "09:00", "location": "", "source": "高数群"})
    assert "填错的日程" in c.get("/").get_data(as_text=True)
    delete_resp = c.post("/delete", data={"title": "填错的日程", "date": "2026-12-25",
                                          "time": "09:00", "location": ""})
    assert "已删除" in delete_resp.get_data(as_text=True)   # 提示在删除响应里
    body = c.get("/").get_data(as_text=True)
    assert "填错的日程" not in body                          # 日程表里确实没了


def test_web_add_error_keeps_form_values():
    """日期填错 -> 提示友好，且已填的标题回填到输入框。"""
    A, c = _fresh_client()
    body = c.post("/add", data={"title": "我的考试", "date": "2026-2-5",
                                "time": "09:00", "location": "教三", "source": "群"}).get_data(as_text=True)
    assert "添加失败" in body
    assert 'value="我的考试"' in body          # 标题还在，不用重填
    assert 'value="2026-2-5"' in body          # 填错的日期也在，只改这一格即可
    assert "已保留你填的内容" in body
