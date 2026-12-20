"""
F6 多来源 -> 测试。
覆盖：打标签、跨来源去重、按来源筛选、列出来源、批量提取、边界用例。
全程用 FakeModel，不联网、不需要密钥。
运行：pytest -q
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from llm import FakeModel
from schedule import (
    DEFAULT_SOURCE,
    ScheduleError,
    dedupe_events,
    extract_from_sources,
    filter_by_source,
    list_sources,
    make_event,
    normalize_source,
    tag_source,
)


def ev(title, date="2026-12-25", time="23:59", location="学习通"):
    return make_event(title, date, time, location)


# ---------- F6 验收标准 ----------

def test_tag_source_adds_field_without_mutating():
    """打来源标签：返回新字典，原字典不变。"""
    original = ev("高数作业")
    tagged = tag_source(original, "高数群")
    assert tagged["source"] == "高数群"
    assert "source" not in original  # 原字典没被改


def test_dedupe_merges_sources_across_groups():
    """同一件事出现在两个群 -> 合并成一条，sources 含两个来源。"""
    a = tag_source(ev("高数作业"), "高数群")
    b = tag_source(ev("高数作业"), "学习委员")
    other = tag_source(ev("班会", "2026-12-21", "09:00", ""), "班委群")
    merged = dedupe_events([a, b, other])
    assert len(merged) == 2
    same = [e for e in merged if e["title"] == "高数作业"][0]
    assert same["sources"] == ["学习委员", "高数群"]


def test_dedupe_does_not_merge_different_events():
    """标题/日期不同 -> 不算重复，各自保留。"""
    a = tag_source(ev("高数作业", "2026-12-25", "23:59"), "群A")
    b = tag_source(ev("班会", "2026-12-21", "09:00", ""), "群B")
    assert len(dedupe_events([a, b])) == 2


def test_filter_by_source():
    """按来源筛选：只返回该来源的日程。"""
    a = tag_source(ev("高数作业"), "高数群")
    b = tag_source(ev("班会", "2026-12-21", "09:00", ""), "班委群")
    merged = dedupe_events([a, b])
    assert [e["title"] for e in filter_by_source(merged, "高数群")] == ["高数作业"]
    assert filter_by_source(merged, "不存在的群") == []


def test_filter_by_source_after_merge():
    """去重合并后，用任一来源都能筛到那条日程。"""
    a = tag_source(ev("高数作业"), "高数群")
    b = tag_source(ev("高数作业"), "学习委员")
    merged = dedupe_events([a, b])
    assert len(filter_by_source(merged, "高数群")) == 1
    assert len(filter_by_source(merged, "学习委员")) == 1


def test_list_sources():
    """列出所有来源，去重、排序。"""
    a = tag_source(ev("高数作业"), "高数群")
    b = tag_source(ev("班会", "2026-12-21", "09:00", ""), "班委群")
    assert list_sources(dedupe_events([a, b])) == ["班委群", "高数群"]


def test_extract_from_sources_batches_and_tags():
    """多段通知批量提取：每段带自己的来源，相同的自动合并。"""
    model = FakeModel('[{"title":"实验截止","date":"2026-12-25","time":"23:59"}]')
    notices = [("群A", "通知一"), ("群B", "通知二")]
    result = extract_from_sources(notices, model, today="2026-12-20")
    assert len(result) == 1
    assert result[0]["title"] == "实验截止"
    assert result[0]["sources"] == ["群A", "群B"]


def test_extract_from_sources_keeps_different_events():
    """不同来源抽出不同的事 -> 各自保留，来源独立。"""
    model = FakeModel('[{"title":"实验","date":"2026-12-25","time":"23:59"}]')
    # 用一个会随提示词返回不同结果的小模型
    class SeqModel:
        def __init__(self):
            self.n = 0

        def call(self, prompt):
            self.n += 1
            if self.n == 1:
                return '[{"title":"高数","date":"2026-12-25","time":"23:59"}]'
            return '[{"title":"英语","date":"2026-12-28","time":"08:00"}]'

    result = extract_from_sources([("高数群", "通知一"), ("英语群", "通知二")], SeqModel())
    assert [e["title"] for e in result] == ["高数", "英语"]
    assert result[0]["source"] == "高数群"
    assert result[1]["source"] == "英语群"


# ---------- 边界用例 ----------

def test_boundary_empty_source_defaults():
    """空来源 -> 默认"手动添加"。"""
    assert normalize_source("   ") == DEFAULT_SOURCE
    assert normalize_source(None) == DEFAULT_SOURCE
    assert tag_source(ev("班会", "2026-12-21", "09:00", ""), "")["source"] == DEFAULT_SOURCE


def test_boundary_source_too_long():
    """来源超过 30 字 -> 拒绝。"""
    with pytest.raises(ScheduleError):
        normalize_source("群" * 31)


def test_boundary_source_wrong_type():
    """来源不是文字 -> 拒绝。"""
    with pytest.raises(ScheduleError):
        normalize_source(123)


def test_boundary_empty_notices():
    """空通知列表 -> 返回空列表，不报错。"""
    model = FakeModel('[{"title":"实验","date":"2026-12-25","time":"23:59"}]')
    assert extract_from_sources([], model) == []


def test_boundary_bad_notices_type():
    """通知列表传错类型 -> 拒绝。"""
    with pytest.raises(ScheduleError):
        extract_from_sources("一段文字", FakeModel("[]"))
