"""
环境自检 + 假模型测试。
不需要真 API 密钥也能跑，用来确认：库装好了、校验逻辑挡得住坏数据。
运行：pytest -q
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest

from llm import FakeModel, LLMError, parse_json_output


def test_environment_ready():
    """确认依赖库都装好了。"""
    import flask
    import requests
    import dotenv
    assert flask and requests and dotenv


def test_fake_model_returns_fixed_content():
    """假模型不联网，永远返回指定内容。"""
    model = FakeModel('{"answer": 42}')
    assert model.call("随便问什么") == '{"answer": 42}'


def test_valid_json_passes():
    """正常 JSON 能通过校验。"""
    result = parse_json_output('{"question": "1+1?", "answer": 2}', required_keys=("question", "answer"))
    assert result["answer"] == 2


def test_bad_json_is_rejected():
    """模型胡言乱语时，必须拦下来（边界用例 1）。"""
    with pytest.raises(LLMError):
        parse_json_output("我不是 JSON，我是一句话。")


def test_missing_key_is_rejected():
    """缺字段时拦下来（边界用例 2）。"""
    with pytest.raises(LLMError):
        parse_json_output('{"question": "1+1?"}', required_keys=("question", "answer"))


def test_too_many_items_is_rejected():
    """返回超量时拦下来（边界用例 3）。"""
    items = '[%s]' % ",".join('{"answer": %d}' % i for i in range(25))
    with pytest.raises(LLMError):
        parse_json_output(items, max_items=20)


def test_fake_model_feeds_validation():
    """假模型返回坏数据 -> 校验必须挡住，测试稳定可复现。"""
    bad_model = FakeModel("[1,2,3,4,5]")  # 数组元素不是对象
    raw = bad_model.call("出题")
    with pytest.raises(LLMError):
        parse_json_output(raw, required_keys=("answer",))
