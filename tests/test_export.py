"""
F4 导出 .ics 日历文件 -> 测试。
纯函数测试，不联网、不需要密钥。
运行：pytest -q
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from schedule import _ics_escape, make_event, to_ics

STAMP = "20261220T034000Z"


def test_ics_structure():
    """导出内容要有标准的日历头、版本、事件、结尾。"""
    events = [make_event("高数作业", "2026-12-25", "23:59", "学习通")]
    text = to_ics(events, STAMP)
    for line in [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "BEGIN:VEVENT",
        "SUMMARY:高数作业",
        "DTSTART:20261225T235900",
        "LOCATION:学习通",
        "END:VEVENT",
        "END:VCALENDAR",
    ]:
        assert line in text


def test_ics_uses_crlf():
    """.ics 规定每行以 CRLF 结尾，不能是普通 LF。"""
    text = to_ics([make_event("班会", "2026-12-24", "09:00")], STAMP)
    assert "\r\n" in text
    assert text.endswith("\r\n")
    # 除 CRLF 外不应有单独的裸 LF
    assert text.replace("\r\n", "").find("\n") == -1


def test_ics_escape_special_chars():
    """标题/地点里的逗号、分号、反斜杠、换行必须转义，否则日历解析错。"""
    assert _ics_escape("作业,截止") == "作业\\,截止"
    assert _ics_escape("教三;301") == "教三\\;301"
    assert _ics_escape("a\\b") == "a\\\\b"
    assert _ics_escape("第一行\n第二行") == "第一行\\n第二行"
    assert _ics_escape(None) == ""


def test_ics_multiple_events_unique_uid():
    """多条日程：每条一个 VEVENT，UID 各不相同。"""
    events = [
        make_event("A", "2026-12-24", "09:00"),
        make_event("B", "2026-12-25", "10:00"),
    ]
    text = to_ics(events, STAMP)
    assert text.count("BEGIN:VEVENT") == 2
    uids = [line for line in text.split("\r\n") if line.startswith("UID:")]
    assert len(uids) == 2
    assert uids[0] != uids[1]


def test_ics_empty_events():
    """空日程表也能导出：只有日历头尾，没有事件。"""
    text = to_ics([], STAMP)
    assert "BEGIN:VCALENDAR" in text
    assert "END:VCALENDAR" in text
    assert "BEGIN:VEVENT" not in text


def test_ics_time_format_padded():
    """时间必须补零成 HHMMSS，例如 09:00 -> 090000。"""
    text = to_ics([make_event("早会", "2026-12-24", "09:00")], STAMP)
    assert "DTSTART:20261224T090000" in text
