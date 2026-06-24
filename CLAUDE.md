# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

这是一个 **AI Agent Harness 工程自学课程**，面向零编程基础的人。6 课从 Agent 循环一直讲到拆解真实世界的 Harness（Claude Code、LangChain、AutoGen、Codewhale），外加一份费曼学习法导读。

目标：学完之后能看懂任何 AI Agent 产品的架构——循环怎么转、工具怎么设计、安全边界在哪。

## 核心参考资料

**`lessons/05-real-world/CLAUDE-FABLE5-system-prompt.txt`**（1586 行）
这是 Anthropic Claude Fable 5 模型的完整 System Prompt，是整个课程的"工业级对照标本"。每课的 README 末尾都有"🏭 工业级对照"小节，指向这份文件中的对应内容。第 5 课的 README 以这份文件为主线进行了完整拆解。

**`lessons/06-codewhale-anatomy/CODEWHALE-system-prompt.txt`**
另一个顶级 AI Harness 的完整 System Prompt，第 6 课以此为标本进行解剖。

**`lessons/self-harness-3rd-grade.md`**
费曼学习法版：用三年级小朋友能听懂的语言讲完全部 Harness 概念。零基础的最佳入口。

## 运行命令

```bash
# 第一课：Agent 循环 + 工具调用（模拟 AI，无需 API key）
python lessons/01-agent-loop-tools/agent.py

# 第二课：上下文工程 + 安全设计
python lessons/02-context-safety/context_safety.py

# 第三课：多 Agent 协作 + 评估体系
python lessons/03-multiagent-evals/multi_agent.py

# 第四课：完整 Mini Harness（模拟 AI 决策）
python lessons/04-build-harness/my_harness.py

# 第四课进阶：真实 Claude API 驱动的 Harness
# 需要先配置 API key：复制 .env.example 为 .env，填入 ANTHROPIC_API_KEY
python lessons/04-build-harness/fileops_harness.py

# Windows 下中文/emoji 显示有问题时加 -X utf8
python -X utf8 lessons/01-agent-loop-tools/agent.py
```

## 架构与设计

### 课程递进关系

课程按"零件 → 组装 → 拆解真货"的顺序递进：

```
第1课：Agent 循环 + 工具调用         ← Harness 的心脏（40行）
  │    AI 怎么"思考→行动→观察"循环
  │    工具定义的三要素：名字、描述、参数
  │
第2课：上下文工程 + 安全设计         ← Harness 的两大支柱（35行）
  │    Context window 满了怎么办（压缩策略）
  │    分层权限：🟢自动放行 / 🟡确认 / 🔴双重确认
  │
第3课：多 Agent + 评估               ← Harness 的进阶（40行）
  │    Pipeline vs Parallel 协作模式
  │    五个评估维度：成功率、效率、安全、稳定性、恢复
  │
第4课：完整 Harness 组装             ← 前三课拼在一起（80行/200行）
  │    my_harness.py：模拟 AI 决策（if/else 硬编码）
  │    fileops_harness.py：真实 Claude API 驱动
  │
第5课：拆解真实世界                  ← 纯分析，无代码
  │    Claude Code / LangChain / AutoGen
  │    含 Claude Fable 5 完整 System Prompt（1586行）拆解
  │
第6课：拆解 Codewhale                ← 纯分析，无代码
  │    解剖你正在用的 AI 系统——它既是 Harness 又是你对话的工具
  │    含 Codewhale 完整 System Prompt 逐层拆解
  │
📖 费曼导读：给三年级小朋友的说明书 ← 零代码，纯白话
       Prompt → Context → Harness 三种工程，15 分钟读完
       零基础的最佳入口——先看它，再看第 1 课代码
```

### 核心架构模式

所有 Python 文件共享相同的结构模式：

```
1. 工具箱定义    — TOOLS dict，每个工具有 description + params
2. 权限系统      — check_permission()，按 risk 等级分 auto/confirm/double_confirm
3. 上下文管理    — manage_context() / compress_messages()，处理 memory 溢出
4. Agent 循环    — for step in range(max_steps): think → act → observe
5. 记忆存储      — memory list / messages list，每轮 append
```

### 关键设计决策（贯穿全课程）

- **工具描述的粒度**：太简略 AI 不会用，太详细浪费 context window —— Harness 工程师的核心手艺
- **max_steps（保险丝）**：防止死循环和控制成本。模拟版设 5-10，真实版设 15
- **ai_decide() 是"唯一需要改的函数"**：想从模拟升级到真实 AI，只替换这一个函数——其他（循环、工具、权限）都不动
- **安全边界在工作目录**：`fileops_harness.py` 用 `safe_path()` 阻止 AI 通过 `../` 逃逸出工作目录

### fileops_harness.py 的特殊设计

这是唯一对接真实 API 的文件，有一些 `my_harness.py` 没有的东西：

- **System Prompt**：定义 AI 行为准则（"先看再动、一次一步、验证结果"）
- **Claude 工具定义格式**：JSON Schema（`input_schema`），不是简单的 params list
- **消息历史管理**：Claude API 要求严格的 `assistant → user(tool_result)` 交替格式
- **回收日志**：`delete_file` 操作会先把文件内容存到 `.fileops_log.txt`
- **死循环检测**：连续 3 轮调用同一工具时提醒 AI

## 权限配置

本地权限在 `.claude/settings.local.json`，已为课程脚本添加 allow 规则（不弹窗）。如需添加更多：

```json
{
  "permissions": {
    "allow": [
      "Bash(python lessons/**/*.py)",
      "Bash(python -X utf8 lessons/**/*.py)"
    ]
  }
}
```

`settings.local.json` 不提交 Git，项目级共享配置放 `settings.json`。
