"""
F1/F2 验收标准 -> 测试，外加边界用例与"假模型"测试。
运行：pytest -q
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from llm import FakeModel, LLMError, parse_json_output
from schedule import ScheduleError, make_event, sort_events, validate_event_dict


# ---------- F1：手动添加日程的验收标准 ----------

def test_f1_valid_event():
    """标题、日期、时间、地点齐全 -> 造出规范化的日程。"""
    ev = make_event("高数作业截止", "2026-12-25", "23:59", "学习通")
    assert ev == {
        "title": "高数作业截止",
        "date": "2026-12-25",
        "time": "23:59",
        "location": "学习通",
    }


def test_f1_location_optional_and_trimmed():
    """地点可空；首尾空格要去掉。"""
    ev = make_event("  班会  ", "2026-12-21", "09:00")
    assert ev["title"] == "班会"
    assert ev["location"] == ""


# ---------- F2：查看日程表的验收标准 ----------

def test_f2_sorted_by_date_then_time():
    """按日期+时间升序，且不改原列表。"""
    events = [
        make_event("C", "2026-12-25", "10:00"),
        make_event("A", "2026-12-24", "09:00"),
        make_event("B", "2026-12-25", "08:30"),
    ]
    ordered = sort_events(events)
    assert [e["title"] for e in ordered] == ["A", "B", "C"]
    assert events[0]["title"] == "C"  # 原列表没被改动


# ---------- 3 个边界用例 ----------

def test_boundary_empty_title():
    """边界 1：空标题必须拒绝。"""
    with pytest.raises(ScheduleError):
        make_event("   ", "2026-12-25", "09:00")


def test_boundary_impossible_date():
    """边界 2：不存在的日期（2 月 30 日）必须拒绝。"""
    with pytest.raises(ScheduleError):
        make_event("考试", "2026-02-30", "09:00")


def test_boundary_bad_time():
    """边界 3：时间越界（25:61）必须拒绝。"""
    with pytest.raises(ScheduleError):
        make_event("考试", "2026-12-25", "25:61")


# ---------- 假模型测试：F3 的安全闸门 ----------

def test_fake_model_good_output_becomes_event():
    """假模型返回合法 JSON -> 校验后变成一条日程。"""
    model = FakeModel('[{"title":"实验截止","date":"2026-12-25","time":"23:59","location":"学习通"}]')
    raw = model.call("从通知里提取日程")
    items = parse_json_output(raw, required_keys=("title", "date", "time"), max_items=20)
    assert validate_event_dict(items[0])["title"] == "实验截止"


def test_fake_model_missing_field_is_rejected():
    """第一道闸门：假模型返回缺字段 -> parse_json_output 挡住。"""
    model = FakeModel('[{"title":"缺时间","date":"2026-12-25"}]')
    raw = model.call("从通知里提取日程")
    with pytest.raises(LLMError):
        parse_json_output(raw, required_keys=("title", "date", "time"), max_items=20)


def test_fake_model_bad_content_is_rejected():
    """第二道闸门：字段齐全但日期非法 -> validate_event_dict 挡住。"""
    model = FakeModel('[{"title":"实验","date":"2026-02-30","time":"09:00"}]')
    raw = model.call("从通知里提取日程")
    items = parse_json_output(raw, required_keys=("title", "date", "time"), max_items=20)
    with pytest.raises(ScheduleError):
        validate_event_dict(items[0])
