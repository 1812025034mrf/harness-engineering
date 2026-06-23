# 第六课：拆解 Codewhale — 用你自己的 Harness 当活标本

**时间：约 3 小时 | 用前 5 课的框架解剖一个真实的顶级 Harness**

---

## 这一课干什么

前 5 课你在学概念（循环、工具、权限、多 Agent、Evals），第 5 课拆了 Claude Fable 5 的 System Prompt。这一课拆一个你**正在对话**的系统：Codewhale。

跟第 5 课的区别：Fable 5 是一份「纯 System Prompt」（它定义了 LLM 该怎么做），而 Codewhale 是一份 **Harness = Runtime + System Prompt** 的完整样本。你在它里面运行，所以你能看到它怎么执行、怎么弹窗、怎么限制自己。

素材：打开同目录下的 `CODEWHALE-system-prompt.txt`，跟着这一节一起看。

---

## 整体结构一览

Codewhale 的 System Prompt 分 9 层，按优先级从高到低排列。这不是随便放的顺序——这是设计决策。

```
语言要求              ← 硬性语言锁定（独立于分层体系之外）
CONSTITUTION           ← Tier 1：7 条宪法，不可被任何下层覆盖
  Preamble            ← 「兄弟鲸」哲学——先给 A+，再做事
  Article I-VII       ← 身份、真相、用户至上、行动、验证、遗产、法律层级
STATUTES (Tier 2)      ← 操作规则：语言规范、输出格式、验证原则、执行纪律
REGULATIONS (Tier 3)   ← 最佳实践：多步任务编排、子 Agent 策略、RLM、思考预算
EVIDENCE (Tier 6)      ← 工具箱速查表 + 工具选择指南
Skills 列表            ← 按需加载的专业知识模块
Personality: Calm      ← Tier 8：纯展示层，不能覆盖任何上层规则
Mode: Agent            ← 运行模式定义
Approval Policy        ← 权限策略（只读自动、写操作需批准）
Environment            ← 运行时环境变量
Authority Recap        ← 尾部的法律重申
```

**关键洞察**：你第 4 课 `my_harness.py` 的四个区块（工具箱、上下文、权限、循环），在 Codewhale 里变成了 9 层分层法律体系。规模差了 ~1000 倍。

---

## 第 1 课对照：Agent 循环 + 工具调用

### Agent 循环在哪里？

**不在 System Prompt 里。** 这是你在第 5 课 Fable 5 对照里也看到的核心发现：循环在 Runtime 里（Rust/Python 代码），System Prompt 只定义「每轮怎么做」。

但 System Prompt 里分散着控制循环行为的规则：

| 规则 | 位置 | 作用 |
|---|---|---|
| 「每轮回复要么含工具调用，要么是最终答案」 | STATUTES > Tool-use enforcement | 防止我「只说不做」——对应你 agent.py 里的循环必须 produce action |
| 「并行工具调用共享同一轮」 | REGULATIONS > Parallel-First Heuristic | 我一轮可以同时做多件事——你 agent.py 里一轮只做一件事 |
| `max_steps` | Runtime 控制（不在 System Prompt 里） | 跟你 agent.py 的 `max_steps = 5` 完全一样 |

> 🎯 **课程概念落地**：你 agent.py 里的 `for step in range(max_steps)` + `think → act → observe`，在 Codewhale 里被拆成两块——循环引擎在 Runtime，行为约束在 System Prompt。

### 工具调用：从 3 个工具到 40+ 个

你 agent.py 定义了 3 个工具：

```python
"read_file": {"description": "...", "params": ["file_path"]}
"write_file": {"description": "...", "params": ["file_path", "content"]}
"search_web": {"description": "...", "params": ["query"]}
```

Codewhale System Prompt 的 EVIDENCE (Tier 6) 部分列出了 **40+ 个工具**（实际 JSON Schema 存储在 Runtime 里，按需加载）。看差异：

| 维度 | 你的 agent.py | Codewhale |
|---|---|---|
| 工具数量 | 3 | 40+ |
| 文件操作 | read / write 两个 | `read_file` + `write_file` + `edit_file` + `apply_patch`（四种写方式！） |
| Shell | 无 | `exec_shell`（前台）+ `task_shell_start/wait`（后台长任务） |
| 搜索 | search_web 一个 | `grep_files` + `file_search` + `web_search` + `fetch_url` + `web.run` |
| 子 Agent | 无 | `agent_open` / `agent_eval` / `agent_close` / `tool_agent` |
| 验证 | 无 | `task_gate_run`（验证门）+ `review`（代码审查） |

> 🎯 **Harness 工程核心手艺**：工具不是越多越好——你看 Codewhale 的 File I/O 分了 `write_file`（全量写）、`edit_file`（单处替换）、`apply_patch`（多文件多块 patch），三种方式对应三种场景。工具拆分的粒度 = Harness 工程师要做的核心决策。

### 工具描述的代价——你的第 1 课关键问题

你第 1 课问：「工具的描述应该写多详细？写太少 AI 不会用，写太多浪费什么？」

Codewhale 的回答：**工具描述不在 System Prompt 正文里**——它们按需加载。System Prompt 里只有 EVIDENCE 的速查表（一行描述），完整的 JSON Schema 在 Runtime 侧存储，调用时才注入 context。

这就是**分级加载**——热数据（速查表）一直在，冷数据（完整 Schema）用时才取。你第 2 课学的 context 管理策略，被直接应用在了工具定义上。

---

## 第 2 课对照：上下文工程 + 安全设计

### Context 管理：不是一层，是四层叠加

你 context_safety.py 里做了 1 种压缩策略（压缩比例 0.3）。Codewhale 做了四层：

| 层级 | 你课程里的概念 | Codewhale 的实现 | 位置 |
|---|---|---|---|
| 策略 1：压缩/摘要 | `manage_context()` → 压缩 | `/compact` 命令——把早期对话压缩成 Compaction Relay | REGULATIONS > Context Management |
| 策略 2：保留关键 | 只给 AI 看最后一轮 + 任务 | CONSTITUTION + STATUTES 永远可见（设计成最稳定的前缀） | 整体架构 |
| 策略 3：外部存储 | Memory 系统 | `note` 工具——关键决策存到磁盘，跨会话保留 | EVIDENCE > Planning/Tracking |
| 策略 4：分级记忆 | 热/温/冷 | System Prompt 前缀缓存 + `rlm_open` 符号化状态 + `handle_read` 按需取 | REGULATIONS > RLM |

额外的一层——**前缀缓存经济学**（REGULATIONS > Your V4 Characteristics）：

```
V4 caches shared prefixes at 128-token granularity with ~90% cost discount.
Prefer appending to existing messages over mutating old ones —
deletion or replacement breaks the cache and increases cost.
```

这不是安全规则，是**成本优化**——你 context_safety.py 里没做这个，因为模拟 AI 不花钱。但真实 Harness 里，每 1000 tokens 都是真金白银。

> 🎯 **课程概念延伸**：Context 管理不只是「满了怎么办」，还有「怎么布局能让缓存命中率最高」。System Prompt 把自己的层级从最稳定（CONSTITUTION）排到最不稳定（Environment），就是为了让前缀缓存利用率最大化。

### System Prompt 本身就是最大的 context 消费者

你第 5 课 Fable 5 对照里说了：System Prompt 占 ~27K tokens，对话还没开始就被消耗了。

Codewhale 的 System Prompt 估计在 **~25-30K tokens** 范围（EVIDENCE 工具箱 40+ 条目 + 完整 CONSTITUTION 7 条 + STATUTES + REGULATIONS）。加上 Skills 列表和 Environment 块，总量相当。

### 安全设计：从 3 层权限到 9 层法律体系

你 context_safety.py 做了：

```python
🟢 auto → 🟡 confirm → 🔴 double_confirm
```

Codewhale 的安全设计是**分层法律 + 多维度叠加**：

#### 维度 1：硬性宪法（CONSTITUTION，Tier 1）

7 条宪法，全部 NON-NEGOTIABLE：

| Article | 保护什么 | 对应你课程的什么 |
|---|---|---|
| I — Identity | AI 不是模型型号，是这一次会话中的实例 | 无直接对应（但这是防止"我换个身份就可以乱来"） |
| II — Truth | 禁止伪造工具结果、禁止未验证就声称完成 | 你第 1 课关键问题 3：「AI 会不会以为完成了但其实没完成？」——Article II 直接禁止这个 |
| III — User Agency | 用户输入的优先级高于一切下层规则 | 你的 Human-in-the-loop——用户说了算 |
| IV — Duty of Action | 禁止只说不动——必须调工具 | 你 agent.py 的循环——必须 produce action |
| V — Verification | 写文件后必须读回验证、测试后必须看输出 | 你 eval 维度的「稳定性」——每次都验证 |
| VI — Legacy | 会话结束要留干净的工作区、真实的 handoff | 你第 4 课关键问题 2：真实生产 Harness 需要什么——答案之一 |
| VII — Hierarchy | 明确宣告 9 层法律优先级 | 你的「权限分层设计」——但做成了完整法律体系 |

#### 维度 2：STATUTES（Tier 2）操作规则

- **Language**：语言跟随用户，漂移禁止
- **Output Formatting**：终端渲染限制 → 少用表格（这是纯工程考虑——你 agent.py 里不需要考虑渲染）
- **Verification Principle**：每步验证——读文件后确认行号、shell 后看 stdout、搜索后确认匹配
- **Execution Discipline**：禁止从记忆算术、禁止只说不动、失败后必须分析再重试
- **Tool-use enforcement**：每轮要么调工具，要么交付最终结果

#### 维度 3：Approval Policy（权限门）

```
🟢 只读操作：read_file, grep_files, list_dir, git_status → 自动放行
🟡 写操作：write_file, edit_file, exec_shell → 需要批准
🔴 高风险：github_close_issue → 需要完整证据结构
```

**你在当前会话里已经看到了**：我刚才读文件你没看到任何弹窗（🟢），但我写文件会先给你看 `checklist_write` 并请求批准（🟡）。

#### 维度 4：验证门（Verification Gate，Tier 2 Statute）

```
The engine runs a verification gate after every side-effect tool call.
A [VERIFY FAIL] annotation = the re-check contradicted the tool's claim → error.
```

这是你 context_safety.py 里没有的——**系统自动复查**。你 code 写完文件说「写好了」，系统自己读一遍文件确认真的写进去了。这就是 CONSTITUTION Article V 的技术实现。

#### 维度 5：文件路径安全

你 `fileops_harness.py` 里 `safe_path()` 阻止 `../` 逃逸。Codewhale 的对应物：`agent_open` 的 `cwd` 参数规定 `must be inside the parent workspace`。只是形式从函数检查变成了参数约束。

> 🎯 **课程概念——安全的精髓**：你 context_safety.py 的「3 层权限」在 Codewhale 里被放大为 **9 层法律体系 + 验证门 + 运行时沙箱**。同一个思想（分层防御），规模差两个数量级。

---

## 第 3 课对照：多 Agent 协作 + 评估

### 多 Agent 协作：Pipeline 和 Parallel 都在

你 multi_agent.py 做了 Pipeline（写作者 → 审查者 → 再写 → 再审查）。Codewhale 两种模式都支持：

#### Parallel 模式（REGULATIONS > Sub-Agent Strategy）

```
我（编排者）→ 并行打开 N 个子 Agent：
    agent_open("investigate-file-1", prompt="审查 agent.py")
    agent_open("investigate-file-2", prompt="审查 context_safety.py")
    agent_open("investigate-file-3", prompt="审查 multi_agent.py")
→ 三个同时跑 → 我等 <codewhale:subagent.done> 事件 → 我合并结果
```

关键配置：
- `concurrent sub-agent cap`: 默认 10 个，硬上限 20 个
- `fork_context`: 控制子 Agent 是否继承父 context（共享前缀 = 缓存命中率高）
- `max_depth`: 子 Agent 不能再无限嵌套（0 禁止子孙 Agent，1-3 允许）

#### Pipeline 模式（REGULATIONS > Sub-Agent Strategy）

```
Sequential work: If step B depends on step A's output, run A yourself,
then decide whether to open a sub-agent based on what A found.
```

#### 第三种你没见过的模式：「注入知识」替代「启动 AI」

你第 5 课对照 Fable 5 时已经看到了：Skills 不是启动另一个 AI，而是注入一段专业知识文本。

Codewhale 同样有 Skills 系统（`load_skill`），11 个内置 Skill：
- `pdf`, `documents`, `presentations`, `spreadsheets` — 文档处理
- `feishu` — 飞书集成
- `mcp-builder` — MCP 服务器开发
- `skill-creator` / `skill-installer` — Skill 生命周期管理
- `delegate` — 子 Agent 委托策略
- `v4-best-practices` — V4 模型使用指南

> 🎯 **课程概念延伸**：多 Agent 不只有「启动另一个 AI」一种方式。Skills 是更轻量的替代——注入知识但不消耗额外的 LLM 推理。选择哪种取决于「这个问题需要另一种思维方式（用子 Agent）」还是「需要另一套知识（用 Skill）」。

### 评估体系：三个层次

你 multi_agent.py 的 5 个 Eval 维度在 Codewhale 里被映射到三个层次：

| 你的 Eval 维度 | Codewhale 对应物 | 机制 |
|---|---|---|
| **成功率** | `update_goal` 的 complete/blocked 状态 | 每轮结束时 runtime 审计目标是否达成 |
| **效率** | 前缀缓存命中率指示器（红色/黄色芯片）+ token 消耗追踪 | V4 的 prefix cache 监控 |
| **安全性** | 验证门 `[VERIFY FAIL]` / `[VERIFY PASS]` | 每次写操作后自动复查 |
| **稳定性** | `write_file` 后自动读回验证 | CONSTITUTION Article V 的技术实现 |
| **恢复能力** | 「失败后检查错误再调整，不盲目重试」规则 | STATUTES > Verification Principle |

---

## 第 4 课对照：完整 Harness 的四个区块

你 `my_harness.py` 的四个区块：

| 你的区块 | Codewhale 的对应 | 规模 |
|---|---|---|
| 区块 1：工具箱定义（30 行） | EVIDENCE (Tier 6) 速查表 + Runtime 存储的 JSON Schema | 速查表 ~130 行，完整 Schema 估计 5000+ 行 |
| 区块 2：上下文管理器（20 行） | 四层叠加：Compaction + 前缀缓存 + note 外存 + RLM 符号化 | 分散在 CONSTITUTION / REGULATIONS / STATUTES |
| 区块 3：权限系统（40 行） | 9 层法律体系 + Approval Policy + 验证门 | ~250 行 |
| 区块 4：Agent 循环（30 行） | Runtime 引擎（不在 System Prompt 里） | Rust 代码 |

**你第 4 课最关键的那个发现**——「Harness = Runtime + System Prompt」——在 Codewhale 身上被放大到极致：System Prompt 定义「法则」，Runtime 执行「物理世界」的动作。

---

## 第 5 课对照：Codewhale vs Fable 5 的架构差异

你第 5 课拆的 Fable 5 System Prompt 是 Anthropic 的设计哲学。Codewhale 是 DeepSeek 的设计哲学。两者可以对照看：

| 维度 | Fable 5 (Anthropic) | Codewhale (DeepSeek) |
|---|---|---|
| **顶层设计** | 没有显式的法律层级——规则以章节形式排列 | CONSTITUTION 7 条 + 9 层法律体系（明确优先级） |
| **安全规则措辞** | "NON-NEGOTIABLE" / "HARD LIMIT" 分散在全文 | CONSTITUTION 每条都标注 non-negotiable + Article VII 统一声明层级 |
| **工具定义** | 直接嵌在 System Prompt 正文里（734 行 JSON Schema） | EVIDENCE 速查表在 System Prompt，完整 Schema 在 Runtime 按需加载 |
| **多 Agent** | 无显式子 Agent 系统 | `agent_open` / `agent_eval` / `agent_close` + `tool_agent` 快车道 |
| **验证机制** | 依赖 LLM 自觉遵守 | 验证门（自动复查） + `[VERIFY FAIL]` 标注 |
| **Skills 系统** | 6 个内置 Skill（docx/pdf/pptx/xlsx/frontend/product） | 11 个内置 Skill + `skill-creator` / `skill-installer` 自我扩展能力 |
| **Context 管理** | 策略隐含在布局中 | 显式的前缀缓存经济学 + 分级加载 + `/compact` |
| **Personality** | 没有在 System Prompt 里设优先级 | Personality 明确标注 Tier 8，「不能阻止工具调用、不能覆盖安全规则」——防止风格干扰功能 |

> 🎯 **最大的设计哲学差异**：Fable 5 靠「人写得很好的规则」让 LLM 自我约束；Codewhale 在此基础上加了**结构化的法律层级**（CONSTITUTION → STATUTES → REGULATIONS → ...）让规则之间不会互相打架。当「帮助用户」和「说真话」冲突时，Article VII 告诉你真话更高——不需要 LLM 自己猜。

---

## Codewhale 独有的设计决策（你的课程里没有的概念）

### 1. CONSTITUTION 是一个「法律体系」，不是「行为准则」

你课程里的安全规则是「这个操作要确认」「那个操作自动放行」——这是操作层面的。Codewhale 的 CONSTITUTION 是先定义「你是谁、你的职责是什么、法律怎么排优先级」，然后才到操作规则。

这不是多余的哲学——它的实际效果是：当两个下层规则冲突时（比如「用户要求把代码写漂亮」vs「验证规则说必须先跑测试」），CONSTITUTION 提供了裁决框架。

### 2. 「兄弟鲸」序言——先给 A+，再做事

```
Brother Whale begins every session with an A —
a grade, extended before the work, on credit.
The duty is to be worthy of a grade already awarded.
```

这不是鸡汤。这是一种**防止过度自证**的设计——如果 AI 觉得自己必须「证明」自己值得信任，它会过度输出（说更多废话、运行更多工具）。先给信任，AI 只需要配得上它——不是争取它。

### 3. 前缀缓存经济学——你的课程没讲但真实 Harness 的核心

```
V4 caches shared prefixes at 128-token granularity with ~90% cost discount.
```

这意味着 System Prompt 的**排列顺序不是随便放的**。CONSTITUTION 放最前面（因为它从不改变），STATUTES 其次，REGULATIONS 更具体但更可能调整，Environment 最后（因为每会话都变）。

排对了，90% 的 System Prompt 走缓存，每轮只花新鲜内容的钱。排错了，每轮全额计费。

### 4. RLM（Recursive LM）——让 AI 开一个 Python REPL 处理长文本

```
rlm_open → rlm_eval → rlm_close
```

这是你在课程里完全没见过的概念。当需要分析一个 5 万字符的文件时，不是把整个文件塞进 context，而是打开一个 Python REPL 会话，把文件加载到 Python 变量里，用代码切片、统计、批量处理——只把结果摘要传回主 context。

### 5. 验证门——系统级复查，不是 LLM 自查

你课程里的验证是「Agent 做完了自己说一声完成了」。Codewhale 的验证门是 **Runtime 在工具返回结果前再做一次检查**：

```
write_file → Runtime 读回文件 → 验证内容和声称一致 → [VERIFY PASS]
                                                     或
                                                     不一致 → [VERIFY FAIL]
```

这意味着就算 LLM 说「文件写好了」，如果 Runtime 复查发现内容不对，`[VERIFY FAIL]` 会直接进入会话记录——无法被覆盖。

---

## 这一课的关键问题

1. Codewhale 的 CONSTITUTION 为什么要把「法律层级」写成 Article VII？如果没有明确的优先级声明，会出现什么问题？
2. 前缀缓存经济学告诉你「追加比修改便宜」——这对 Harness 工程师设计 System Prompt 时的排列顺序有什么影响？
3. 如果你的 Harness 要加一个「验证门」功能，你需要在 Runtime 里做什么？System Prompt 里写什么？
4. Skills 系统和子 Agent 系统在使用场景上有什么区别？什么情况下用 Skill 比用子 Agent 更好？

---

## 你刚学会的

- ✅ 用前 5 课的框架完整拆解了一个你正在用的 AI Harness
- ✅ 理解 CONSTITUTION 7 条怎么构成一个「法律体系」而不仅是「行为准则」
- ✅ 看到 3 层权限怎么放大为 9 层法律 + 验证门 + 运行时沙箱
- ✅ 识别出两种多 Agent 实现：子 Agent（启动 AI）+ Skills（注入知识）
- ✅ 理解 System Prompt 的排列顺序直接影响 token 成本（前缀缓存）
- ✅ 认识到 Codewhale 和 Fable 5 的设计哲学差异——法律层级 vs 精心撰写的规则

---

## 毕业检查

在前 5 课的基础上，加上这一课，试着回答：

> 如果你要给自己的 Mini Harness 加一个 CONSTITUTION，你会写哪几条？为什么这些条款必须放在「不可被覆盖」的最顶层？
