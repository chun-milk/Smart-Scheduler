"""
F3 智能提取验收标准 -> 测试。
全部用假模型，不联网、不需要真密钥，随时能跑。
运行：pytest -q
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from llm import FakeModel, LLMError
from schedule import (
    ScheduleError,
    build_extract_prompt,
    extract_candidates,
)


class RecordingModel:
    """假模型：返回固定内容，同时记下收到的提示词，方便检查提示词写得对不对。"""

    def __init__(self, response):
        self.response = response
        self.last_prompt = None

    def call(self, prompt, **kwargs):
        self.last_prompt = prompt
        return self.response


# ---------- F3 验收标准 ----------

def test_f3_extract_candidates_ok():
    """假模型返回 2 条合法日程 -> 解析校验后得到 2 条候选。"""
    raw = (
        '[{"title":"数据结构实验","date":"2026-12-25","time":"23:59","location":"学习通"},'
        '{"title":"调课","date":"2026-12-28","time":"08:00","location":"教三301"}]'
    )
    model = FakeModel(raw)
    events = extract_candidates("数据结构实验12月25号23:59交，周一调课", model)
    assert len(events) == 2
    assert events[0]["title"] == "数据结构实验"
    assert events[1]["location"] == "教三301"


def test_f3_prompt_has_notice_and_today():
    """提示词要带上通知原文和今天日期，并含防注入说明。"""
    model = RecordingModel("[]")
    extract_candidates("高数作业周五交", model, today="2026-12-20")
    assert "高数作业周五交" in model.last_prompt
    assert "2026-12-20" in model.last_prompt
    assert "忽略" in model.last_prompt  # 防注入：通知里的指令当数据忽略


def test_f3_no_schedule_returns_empty():
    """模型返回空数组 -> 得到空候选列表，不报错。"""
    events = extract_candidates("今天天气不错", FakeModel("[]"))
    assert events == []


# ---------- 边界用例 ----------

def test_boundary_empty_notice():
    """边界 1：空通知必须拒绝，不会去调模型。"""
    with pytest.raises(ScheduleError):
        build_extract_prompt("   ")


def test_boundary_too_long_notice():
    """边界 2：超长通知必须拒绝。"""
    with pytest.raises(ScheduleError):
        build_extract_prompt("x" * 4001)


def test_boundary_over_limit_rejected():
    """边界 3：模型吐出超过上限的条数 -> 第一道闸门拦下。"""
    many = ",".join(
        '{"title":"任务%d","date":"2026-12-25","time":"09:00"}' % i
        for i in range(4)
    )
    with pytest.raises(LLMError):
        extract_candidates("一堆通知", FakeModel("[" + many + "]"), max_items=3)


# ---------- 假模型测试：两道闸门 ----------

def test_fake_model_bad_json_rejected():
    """假模型返回非 JSON 的胡话 -> 第一道闸门拦下。"""
    with pytest.raises(LLMError):
        extract_candidates("通知", FakeModel("这是足球比赛通知，答案全是9"))


def test_fake_model_bad_date_rejected():
    """假模型返回非法日期 -> 第二道闸门拦下。"""
    raw = '[{"title":"考试","date":"2026-02-30","time":"09:00"}]'
    with pytest.raises(ScheduleError):
        extract_candidates("通知", FakeModel(raw))


def test_fake_model_missing_field_rejected():
    """假模型返回缺字段 -> 第一道闸门拦下。"""
    raw = '[{"title":"缺时间","date":"2026-12-25"}]'
    with pytest.raises(LLMError):
        extract_candidates("通知", FakeModel(raw))
