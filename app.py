"""
Flask 网页界面：把 F1~F5 五个功能装成一个能用的小工具。

分层规则（见 AGENTS.md）：
- 本文件只做"收参数 -> 调 src -> 返回页面"，不写业务规则。
- 校验、排序、提示词、提取编排都在 src/schedule.py；模型调用在 src/llm.py。
- 数据存内存，进程结束即清空（规格写明，不算缺陷）。
- F3 未配密钥时给友好提示，F1/F2 照常用。
"""

import os
import sys
from datetime import datetime, timezone

from flask import Flask, Response, render_template_string, request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from llm import LLMError, LiveModel, check_config  # noqa: E402
from schedule import (  # noqa: E402
    ScheduleError,
    dedupe_events,
    extract_candidates,
    extract_from_sources,
    filter_by_source,
    list_sources,
    make_event,
    remove_event,
    sort_events,
    tag_source,
    to_ics,
    week_view,
)

app = Flask(__name__)

# 内存里的日程表（进程结束就清空，这是本次范围）
EVENTS = []
# 最近一次提取的候选，供"确认加入"时取用（同样是内存存储）
CANDIDATES = []

PAGE = """
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>课程群通知 → 日程表</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 760px; margin: 32px auto; padding: 0 16px; color: #222; }
  h1 { font-size: 22px; }
  h2 { font-size: 17px; margin-top: 28px; }
  label { display: block; margin: 10px 0 4px; font-size: 14px; }
  input, textarea { width: 100%; box-sizing: border-box; padding: 8px; font-size: 14px; border: 1px solid #ccc; border-radius: 6px; }
  textarea { min-height: 96px; }
  button { margin-top: 12px; padding: 8px 18px; font-size: 14px; border: 0; border-radius: 6px; background: #2a6fdb; color: #fff; cursor: pointer; }
  .msg { padding: 10px 12px; border-radius: 6px; margin: 12px 0; font-size: 14px; }
  .ok { background: #e6f4ea; color: #1b5e20; }
  .warn { background: #fff4e5; color: #8a4b00; }
  table { border-collapse: collapse; width: 100%; margin-top: 8px; font-size: 14px; }
  th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
  th { background: #f6f6f6; }
  .empty { color: #888; font-size: 14px; }
  code { background: #f4f4f4; padding: 1px 5px; border-radius: 4px; }
</style>
</head>
<body>
<h1>课程群通知 → 日程表</h1>
<p class="empty">把群里刷屏的通知，整理成一张按时间排好的日程表。</p>

{% if msg %}<div class="msg {{ msg_type }}">{{ msg }}</div>{% endif %}

<h2>F1 · 手动添加一条日程</h2>
<form method="post" action="/add">
  <label>事项标题</label>
  <input name="title" placeholder="例如：高数作业截止" value="{{ form.title|default('') }}" required>
  <label>日期（YYYY-MM-DD）</label>
  <input name="date" placeholder="例如：2026-12-25" value="{{ form.date|default('') }}" required>
  <label>时间（HH:MM）</label>
  <input name="time" placeholder="例如：23:59" value="{{ form.time|default('') }}" required>
  <label>地点（可留空）</label>
  <input name="location" placeholder="例如：学习通" value="{{ form.location|default('') }}">
  <label>来源（哪个群/渠道，可留空）</label>
  <input name="source" placeholder="例如：高数群" value="{{ form.source|default('') }}">
  <button type="submit">添加</button>
</form>

<h2>F3 · 从通知文字智能提取</h2>
<form method="post" action="/extract">
  <label>今天的日期（用于补全"明天""12月25号"这类说法）</label>
  <input name="today" placeholder="2026-12-20">
  <label>来源（哪个群/渠道，可留空）</label>
  <input name="source" placeholder="例如：高数群">
  <label>把群里的通知整段粘进来</label>
  <textarea name="notice" placeholder="例如：数据结构实验 12 月 25 号 23:59 前交到学习通，周一 3-4 节在教三 301 调课">{{ notice or '' }}</textarea>
  <button type="submit">提取候选日程</button>
</form>

<h2>F6 · 多来源批量导入</h2>
<p class="empty">一次粘多段通知，每行写成 <code>来源|通知内容</code>。同一件事出现在多个群会自动合并并记下所有来源。</p>
<form method="post" action="/extract_multi">
  <label>今天的日期（可留空）</label>
  <input name="today" placeholder="2026-12-20">
  <label>多行通知（每行：来源|通知内容）</label>
  <textarea name="notices" style="min-height:150px" placeholder="高数群|高数作业12月25号23:59前交到学习通&#10;英语群|英语演讲12月28号08:00在教三301">{{ notices or '' }}</textarea>
  <button type="submit">批量提取候选</button>
</form>

{% if candidates %}
<h2>候选日程（核对后点"确认加入"）</h2>
<form method="post" action="/confirm">
  {% for c in candidates %}
  <label><input type="checkbox" name="pick" value="{{ loop.index0 }}" checked style="width:auto"> {{ c.date }} {{ c.time }} · {{ c.title }} · {{ c.location }} {% if c.source %}[{{ c.source }}]{% endif %}</label>
  {% endfor %}
  <button type="submit">确认加入日程表</button>
</form>
{% endif %}

<h2>F2 · 日程表（共 {{ events|length }} 条）</h2>
{% if all_sources_list %}
<p class="empty">
  按来源筛选：
  <a href="/">全部</a>
  {% for s in all_sources_list %}
  | <a href="/filter?source={{ s }}">{{ s }}</a>
  {% endfor %}
</p>
{% endif %}
{% if events %}
<table>
  <tr><th>日期</th><th>时间</th><th>事项</th><th>地点</th><th>来源</th><th>操作</th></tr>
  {% for e in events %}
  <tr>
    <td>{{ e.date }}</td><td>{{ e.time }}</td><td>{{ e.title }}</td><td>{{ e.location }}</td>
    <td>{{ e.sources|join(' / ') if e.sources else e.source|default('', true) }}</td>
    <td>
      <form method="post" action="/delete" style="margin:0">
        <input type="hidden" name="title" value="{{ e.title }}">
        <input type="hidden" name="date" value="{{ e.date }}">
        <input type="hidden" name="time" value="{{ e.time }}">
        <input type="hidden" name="location" value="{{ e.location }}">
        <button type="submit" style="background:#c62828;padding:4px 10px">删除</button>
      </form>
    </td>
  </tr>
  {% endfor %}
</table>
<form method="post" action="/dedupe" style="display:inline"><button type="submit">合并重复日程</button></form>
<p><a href="/export.ics"><button type="button">导出 .ics 日历文件</button></a>
<span class="empty">导出的文件可直接导入手机日历 / Outlook / Google 日历</span></p>
{% else %}
<p class="empty">暂无日程</p>
{% endif %}

<h2>F5 · 周视图</h2>
<form method="get" action="/week">
  <label>选一天，看它所在的那一周（YYYY-MM-DD）</label>
  <input name="today" placeholder="例如：2026-12-20" value="{{ week_today or '' }}">
  <button type="submit">查看这一周</button>
</form>
{% if week_days %}
<table>
  <tr><th>日期</th><th>星期</th><th>日程</th></tr>
  {% for d in week_days %}
  <tr{% if d.is_today %} style="background:#fff8e1"{% endif %}>
    <td>{{ d.date }}</td>
    <td>{{ d.label }}{% if d.is_today %}（今天）{% endif %}</td>
    <td>
      {% if d.events %}
        {% for e in d.events %}
        {{ e.time }} {{ e.title }}{% if e.location %} @{{ e.location }}{% endif %}<br>
        {% endfor %}
      {% else %}<span class="empty">—</span>{% endif %}
    </td>
  </tr>
  {% endfor %}
</table>
{% endif %}
</body>
</html>
"""


def render(msg=None, msg_type="ok", candidates=None, notice="", notices="",
           week_days=None, week_today=None, events=None, form=None):
    """统一的页面渲染入口，路由只传数据，不拼业务规则。"""
    shown = sort_events(EVENTS) if events is None else events
    # 首页默认展示本周（today 在这里取，纯函数 week_view 仍由参数驱动）
    if week_days is None:
        week_today = datetime.now().strftime("%Y-%m-%d")
        week_days = week_view(shown, week_today)
    return render_template_string(
        PAGE,
        events=shown,
        msg=msg,
        msg_type=msg_type,
        candidates=candidates,
        notice=notice,
        notices=notices,
        all_sources_list=list_sources(EVENTS),
        week_days=week_days,
        week_today=week_today,
        form=form or {},
    )


@app.route("/", methods=["GET"])
def index():
    return render()


@app.route("/add", methods=["POST"])
def add():
    """F1：收表单参数 -> 调 schedule.make_event 校验 -> 加入内存列表。"""
    try:
        event = make_event(
            request.form.get("title", ""),
            request.form.get("date", ""),
            request.form.get("time", ""),
            request.form.get("location", ""),
        )
        event = tag_source(event, request.form.get("source", ""))
    except ScheduleError as exc:
        # 同学反馈"填错就要重新填"：失败时把已填的值回填，只需改错的那格
        return render(msg="添加失败：" + str(exc) + "（已保留你填的内容，改好后直接重添）",
                      msg_type="warn", form=request.form)
    EVENTS.append(event)
    return render(msg="已添加：" + event["title"] + "（来源：" + event["source"] + "）")


@app.route("/delete", methods=["POST"])
def delete():
    """F1 补充：删掉填错的一条日程，不用清空全部重来（同学反馈）。"""
    global EVENTS
    target = (
        request.form.get("title", ""),
        request.form.get("date", ""),
        request.form.get("time", ""),
        request.form.get("location", ""),
    )
    EVENTS, removed = remove_event(EVENTS, target)
    if removed:
        return render(msg="已删除：" + target[0])
    return render(msg="没找到要删除的日程，可能已被删掉。", msg_type="warn")


@app.route("/extract", methods=["POST"])
def extract():
    """F3：未配密钥时给友好提示；正常时调 schedule 的提取编排，只返回候选。"""
    notice = request.form.get("notice", "")
    source = request.form.get("source", "")
    today = request.form.get("today", "").strip() or None
    try:
        check_config()
    except LLMError:
        return render(
            msg="智能提取未配置模型密钥，暂不可用；手动添加和查看照常用。",
            msg_type="warn",
            notice=notice,
        )
    try:
        candidates = extract_candidates(notice, LiveModel(), today=today)
        candidates = [tag_source(c, source) for c in candidates]
    except (LLMError, ScheduleError) as exc:
        return render(msg="提取失败：" + str(exc), msg_type="warn", notice=notice)
    if not candidates:
        return render(msg="这段通知里没有识别到日程。", msg_type="warn", notice=notice)
    global CANDIDATES
    CANDIDATES = candidates
    return render(msg="识别到 %d 条候选（来源：%s），请核对后确认。" % (len(candidates), candidates[0]["source"]),
                  candidates=candidates, notice=notice)


@app.route("/confirm", methods=["POST"])
def confirm():
    """把用户勾选的候选加入日程表；重新走 make_event 闸门，不信任页面数据。"""
    global CANDIDATES
    picked = request.form.getlist("pick")
    added = 0
    for value in picked:
        try:
            index = int(value)
            event = CANDIDATES[index]
        except (ValueError, IndexError):
            continue
        try:
            confirmed = make_event(
                event["title"], event["date"], event["time"], event.get("location", "")
            )
            if event.get("source"):
                confirmed["source"] = event["source"]
            if event.get("sources"):
                confirmed["sources"] = event["sources"]
            EVENTS.append(confirmed)
            added += 1
        except ScheduleError:
            continue
    CANDIDATES = []
    if added == 0:
        return render(msg="没有勾选任何候选。", msg_type="warn")
    return render(msg="已确认加入 %d 条日程。" % added)


@app.route("/extract_multi", methods=["POST"])
def extract_multi():
    """F6：多行"来源|通知"-> 批量提取（复用 F3 闸门）-> 跨来源去重 -> 候选。"""
    raw = request.form.get("notices", "")
    today = request.form.get("today", "").strip() or None
    notices = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if "|" not in line:
            return render(msg="格式错误：每行要写成 来源|通知内容（用竖线分隔）。",
                          msg_type="warn", notices=raw)
        source, text = line.split("|", 1)
        if not text.strip():
            return render(msg="格式错误：有一行通知内容是空的。", msg_type="warn", notices=raw)
        notices.append((source.strip(), text.strip()))
    if not notices:
        return render(msg="请先粘贴至少一行通知。", msg_type="warn", notices=raw)
    try:
        check_config()
    except LLMError:
        return render(msg="智能提取未配置模型密钥，暂不可用；手动添加和查看照常用。",
                      msg_type="warn", notices=raw)
    try:
        candidates = extract_from_sources(notices, LiveModel(), today=today)
    except (LLMError, ScheduleError) as exc:
        return render(msg="批量提取失败：" + str(exc), msg_type="warn", notices=raw)
    if not candidates:
        return render(msg="这些通知里没有识别到日程。", msg_type="warn", notices=raw)
    global CANDIDATES
    CANDIDATES = candidates
    return render(msg="批量识别到 %d 条候选（已合并重复），请核对后确认。" % len(candidates),
                  candidates=candidates, notices=raw)


@app.route("/filter")
def filter_source():
    """F6：按来源筛选日程表；来源非法时给友好提示。"""
    source = request.args.get("source", "").strip()
    try:
        shown = filter_by_source(EVENTS, source)
    except ScheduleError as exc:
        return render(msg="筛选来源错误：" + str(exc), msg_type="warn")
    return render(msg="来源「%s」共 %d 条日程。" % (source, len(shown)), events=shown)


@app.route("/dedupe", methods=["POST"])
def dedupe():
    """F6：把当前日程表按'同一件事'合并，保留所有来源。"""
    global EVENTS
    before = len(EVENTS)
    EVENTS = dedupe_events(EVENTS)
    return render(msg="合并重复完成：%d 条 -> %d 条。" % (before, len(EVENTS)))


@app.route("/week")
def week():
    """F5：按选定日期展示那一周的日程；日期非法时给友好提示。"""
    today = request.args.get("today", "").strip() or datetime.now().strftime("%Y-%m-%d")
    try:
        days = week_view(EVENTS, today)
    except ScheduleError as exc:
        return render(msg="周视图日期错误：" + str(exc), msg_type="warn")
    return render(week_days=days, week_today=today)


@app.route("/export.ics")
def export_ics():
    """F4：把当前日程表导出成 .ics 文件下载。dtstamp 在路由层取当前时间，传给纯函数。"""
    dtstamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    content = to_ics(sort_events(EVENTS), dtstamp)
    return Response(
        content,
        mimetype="text/calendar; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="schedule.ics"'},
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
