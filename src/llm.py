"""
DeepSeek 调用封装（OpenAI 兼容格式）。
零基础也能读懂：核心就是「发一次 HTTP 请求 + 解析返回」。

安全规则（务必遵守）：
1. 密钥只从环境变量 / .env 读取，绝不写死在代码里。
2. 模型返回的东西一律当「不可信数据」，先校验再用。
"""

import json
import os

import requests
from dotenv import load_dotenv

# 从项目根目录的 .env 读取配置（.env 不会进 git）
load_dotenv()

BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
API_KEY = os.getenv("LLM_API_KEY", "")
MODEL = os.getenv("LLM_MODEL", "deepseek-flash")


class LLMError(Exception):
    """模型调用或校验失败时抛出，交给上层处理。"""


def check_config():
    """开始前检查密钥是否配置。给真模型用；假模型测试不需要。"""
    if not API_KEY or API_KEY == "your_api_key_here":
        raise LLMError(
            "没有检测到 API 密钥。请复制 .env.example 为 .env，"
            "并把申请到的 DeepSeek 密钥填进 LLM_API_KEY。"
        )


def call_model(prompt, system="你是一个严谨的助手，只输出 JSON。", timeout=30):
    """
    调一次大模型，返回它输出的纯文本。
    这就是全部「智能化」的技术门槛：一次 POST 请求。
    """
    check_config()
    resp = requests.post(
        f"{BASE_URL}/chat/completions",
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0,
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"返回格式异常，取不到内容：{data}") from exc


def parse_json_output(text, required_keys=(), max_items=20):
    """
    校验模型输出：必须是合法 JSON，可选地检查必备字段和数量上限。
    这就是「模型输出必须校验」的落地——挡住乱答、超量、注入。
    """
    if not isinstance(text, str) or len(text) > 20000:
        raise LLMError("输出为空或过长，拒绝使用。")
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()
    try:
        result = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMError(f"输出不是合法 JSON：{text[:200]}") from exc
    if isinstance(result, list):
        if len(result) > max_items:
            raise LLMError(f"返回 {len(result)} 条，超过上限 {max_items}。")
        for item in result:
            if not isinstance(item, dict):
                raise LLMError(f"数组元素必须是对象，实际是 {type(item).__name__}：{item}")
            for key in required_keys:
                if key not in item:
                    raise LLMError(f"条目缺少必需字段 {key}：{item}")
    elif isinstance(result, dict):
        for key in required_keys:
            if key not in result:
                raise LLMError(f"缺少必需字段 {key}：{result}")
    else:
        raise LLMError("输出必须是对象或数组。")
    return result


class LiveModel:
    """真模型适配器：把 call_model 包装成 .call(prompt) 接口，供 F3 注入。"""

    def call(self, prompt, **kwargs):
        return call_model(prompt, **kwargs)


class FakeModel:
    """
    假模型：不联网、不要密钥，永远返回你指定的固定内容。
    专门用来测试「校验逻辑」是否挡得住坏数据——测试要稳定、免费、秒出。
    """

    def __init__(self, response):
        self.response = response

    def call(self, prompt, **kwargs):
        return self.response


if __name__ == "__main__":
    # 手动自测：填好 .env 后，运行 `python src/llm.py` 看能否连通。
    check_config()
    print("配置正常，正在请求 DeepSeek ...")
    raw = call_model("用 JSON 回答：{'ok': true}")
    print("原始返回：", raw)
    print("校验后：", parse_json_output(raw, required_keys=("ok",)))
