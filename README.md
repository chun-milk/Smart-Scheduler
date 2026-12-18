# 我的智能小助手

> 一句话说明：这个工具解决什么问题、给谁用。
>
> 例：把课程群里的通知粘贴进来，自动整理成一张本周日程表，给同班同学用。

## 环境（已配置好）

- 虚拟环境 `.venv`：Python 3.10.11，已装 flask / requests / pytest / python-dotenv
- 装库走清华镜像（配置在 `.venv/pip.conf`），不会超时
- 已配好 DeepSeek 调用（OpenAI 兼容接口），模型 `deepseek-chat`

**最简单启动方式**：双击桌面上的「③ 软工作业2-启动开发环境」，它会自动激活环境。
或者双击「② 软工作业2-VSCode打开项目」用 VS Code 打开。

手动方式（在项目目录下）：
```bash
.venv\Scripts\activate        # 激活环境（之后 python / pytest 都用它）
```

## 怎么跑起来

1. 拿到 DeepSeek 密钥后，用记事本打开 `.env`，把 `LLM_API_KEY=` 右边换成 `sk-` 开头的真密钥
   （密钥去 platform.deepseek.com 注册申请；`.env` 已建好且被 git 忽略，不会上传）
2. 测试连通：`python src/llm.py`（看到"校验后"输出即成功）

> 注意：`.env` 里放的是密钥，**绝对不要提交到 git**（已在 `.gitignore` 里排除）。

## 怎么跑测试

```bash
pytest -q
```

无需真密钥，7 个测试应全部通过（含假模型测试）。

## 没有配置大模型时

核心功能仍然可用，只有"智能"那一个功能会提示未配置。这一条是硬性要求，答辩会看。

## 项目结构

```
my-assistant/
├── README.md        ← 你正在看的这份：5 分钟跑起来
├── AGENTS.md        ← 给 AI 编程助手的项目规则
├── docs/
│   ├── spec.md      ← 一页纸规格（要做什么）
│   └── ai-log.md    ← AI 协作日志（怎么和 AI 配合的）
├── .env.example     ← 环境变量模板（密钥只放这里）
├── requirements.txt ← 依赖清单
├── src/             ← 你的代码
├── tests/           ← 自动化测试
└── .gitignore       ← 哪些文件不提交（密钥、缓存等）
```
