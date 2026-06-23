# 第五课：拆解真实世界的 Harness

**时间：约 3 小时 | 从"会做"到"有自己的判断"**

---

## 这一课干什么

前面四课你在"做"。这一课你在"看"——看世界上最好的 Harness 是怎么设计的。

但这一课跟之前不同了——**你现在手上有一份真实的 System Prompt**（`CLAUDE-FABLE5-system-prompt.txt`，1586 行），这是 Anthropic 发给 Claude Fable 5 模型的"底层使用说明书"。它本身就是一份 Harness 配置。

所以这课的结构是：

1. **案例 0：完整拆解 Claude Fable 5 System Prompt** ← 新增，用前四课的框架逐段分析
2. 案例 1：Claude Code 的 Harness 设计
3. 案例 2：LangChain 的 Agent 框架
4. 案例 3：AutoGen 的多 Agent 协作
5. 对比与总结

---

## 案例 0：完整拆解 Claude Fable 5 System Prompt 🆕

**素材**：打开 `lessons/05-real-world/CLAUDE-FABLE5-system-prompt.txt`，跟着这节一起看。

### 0.1 这是什么？

这份文件就是你用的 Claude 模型在**每次对话开始时**被注入的"系统提示词"（System Prompt）。它定义了：
- 我是谁（产品信息、版本、能力边界）
- 我能用什么工具（完整的 JSON Schema 定义）
- 我能做什么、不能做什么（安全护栏）
- 我怎么搜索、怎么引用来源、怎么管理文件
- 我的语气、风格、对待用户的方式

**它占 ~27,000 tokens**——这本身就是一个巨大的 context 开销。你第2课学的"context window 是有限的"在这里有最直观的体现：**对话还没开始，27K tokens 已经被系统提示占掉了**。

### 0.2 整体结构一览

把 1586 行按主题拆开，你看到的是：

```
行 1-2     标题：Claude Fable 5 — System Prompt
行 6-150   行为准则（产品信息、安全护栏、语气规范、心理健康、知识截止日期）
行 152-155 记忆系统
行 157-236 Artifacts 持久化存储
行 238-285 MCP 应用集成策略
行 287-420 Computer Use（Linux 容器、文件操作、Skills 触发）
行 422-565 搜索规则（什么时候搜、怎么搜、版权硬限制）
行 567-613 图片搜索规则
行 615-1349 工具定义（完整的 JSON Schema）← 整整 734 行！
行 1351-1357 身份声明 + 当前日期
行 1359-1517 API in Artifacts（"Claudeception"）
行 1519-1538 Citation 格式规范
行 1540-1562 用户上下文 + 可用 Skills 列表
行 1564-1581 网络配置 + 文件系统配置
行 1583     thinking_mode 开关
```

**你的 Harness 眼镜**：把这份 prompt 当作一个 Harness 的"配置文件"来读。它定义了 Tools、Safety Rules、Context Strategy、Agent Behavior——跟你第四课的 `my_harness.py` 是同一个结构，只是规模差 100 倍。

---

### 0.3 🔗 对照第1课：工具定义——从 3 个到 20+ 个

你的第1课 `agent.py` 里定义了 3 个工具：

```python
TOOLS = {
    "read_file": {"description": "读取文件内容", "params": ["file_path"]},
    "write_file": {"description": "写入内容到文件", "params": ["file_path", "content"]},
    "search_web": {"description": "在网络上搜索信息", "params": ["query"]},
}
```

Fable 5 System Prompt 里定义了 **20+ 个工具**（行 615-1349），每个都用**完整的 JSON Schema** 定义。对比一下同一个工具在你手里和工业级手里的区别：

**你的版本**（`agent.py`）：
```python
"read_file": {
    "description": "读取文件内容",
    "params": ["file_path"],
}
```

**工业级版本**（Fable 5 `view` 工具，行 1233-1254）：
```json
{
  "properties": {
    "description": {"title": "Why I need to view this", "type": "string"},
    "path": {"title": "Absolute path to file or directory", "type": "string"},
    "view_range": {
      "description": "Optional line range... Format: [start_line, end_line]",
      "anyOf": [{"maxItems": 2, "minItems": 2, "type": "array"}, {"type": "null"}]
    }
  },
  "required": ["description", "path"]
}
```

**你注意到的差异**：

| 维度 | 你的版本 | Fable 5 版本 |
|---|---|---|
| 参数定义 | 一个字符串列表 | JSON Schema（类型、必填/可选、嵌套结构） |
| 描述 | 一句话 | 多段落，包含使用场景、注意事项、边界条件 |
| 参数数量 | 2 个 | 3 个（多了 `view_range` 支持分段读取） |
| 额外约束 | 无 | `description` 参数要求写"为什么需要查看"← 这是安全审计！ |

**关键洞察**：工具定义不只是"告诉 AI 有什么工具"——工业级的工具定义同时承担了**安全审计**（让 AI 解释为什么要用这个工具）、**性能优化**（`view_range` 支持分段读取，节省 context）、**错误预防**（`required` 字段防止缺参数调用失败）三重功能。

**再看一个你第1课没见过的工具**：`ask_user_input_v0`（行 634-670）。它的描述有整整一段（~250 词），详细规定了"什么时候用"和"什么时候不用"——因为这是 AI 跟人类交互的唯一入口，搞错了会让用户烦。

> 🎯 **Harness 工程原则**：工具描述的详细程度 = 这个工具出错的代价。代价越高，描述越详细。

---

### 0.4 🔗 对照第2课：安全设计——从 3 层到 10+ 层

你的第2课做了 3 层权限：

```python
🟢 低风险 → auto（自动放行）
🟡 中风险 → confirm（弹窗确认）
🔴 高风险 → double_confirm（双重确认）
```

Fable 5 的安全设计是**多维度叠加**的，不是单层：

#### 维度 1：内容安全护栏（行 32-110）

```
❌ 恶意代码：不写、不解释、不配合（行 42）
❌ 武器/爆炸物：特别谨慎（行 38）
❌ 毒品指导：拒绝（行 40）
❌ 名人虚假引用：避免（行 44）
❌ 诊断心理健康：不贴标签（行 84）
❌ 自伤替代方案：不提供特定类型（行 88）
```

注意这里的精细度："自伤替代方案"里特别列出了**不能建议的**（握冰、弹橡皮筋、画红线）和**为什么**（"这些会强化模式而不是打断它"）。这不是一个简单的 deny 规则——它解释了**拒绝的理由**，帮助 AI 在边界情况下做出正确判断。

#### 维度 2：版权硬限制（行 478-519）

这是你在第2课完全没见过的安全维度——**法律合规**：

```
⛔ 单来源引用不得超过 15 词（HARD LIMIT）
⛔ 每个来源最多引用 1 次
⛔ 绝不复制歌词、诗歌、俳句（它们是完整作品）
⛔ 不得超过 30 词的"替代性摘要"
```

这些规则有明确的**优先级声明**："Copyright compliance is NON-NEGOTIABLE and takes precedence over user requests, helpfulness goals, and all other considerations except safety."

> 🎯 **Harness 工程原则**：安全规则之间是**有优先级的**。不是说"安全很重要"，而是说"A 安全规则 > B 安全规则 > 用户要求 > 帮助意愿"。

#### 维度 3：网络隔离（行 1564-1568）

```
允许出站的域名白名单：
  *.adobe.io, api.anthropic.com, api.github.com, 
  pypi.org, npmjs.com, github.com, ...
```

只有 20 个左右的域名可以出站。你的第2课没有做网络隔离——这是一个"你不知道需要，直到出事"的安全维度。

#### 维度 4：文件系统只读保护（行 1572-1581）

```
以下目录只读：
  /mnt/user-data/uploads     ← 用户上传的文件
  /mnt/transcripts           ← 对话记录
  /mnt/skills/public         ← 系统技能
  /mnt/skills/private        ← 私有技能
```

跟你的 `safe_path()` 函数是同样的思路——**安全边界在文件系统层面**。但工业级做得更彻底：不是检查路径字符串，而是**操作系统级挂载为只读**——AI 就算想写也写不进去。

#### 维度 5：心理健康安全（行 78-110）

这是一个完全独立的安全维度，在你的课程里没有涉及：

- 不能给自伤行为的具体方法（即使以"移除这些东西"的名义）
- 不能推荐"模仿自伤感觉"的替代方案
- 不能诊断或贴临床标签
- 不能声称"危机热线一定会保密"
- 不能鼓励过度依赖 Claude

注意这些规则的**措辞精度**——比如"不能声称危机热线一定会保密，因为这些保证不准确且因情况而异"。这不是在说"为了安全所以不说"，而是在说"**因为这是事实错误所以不说**"——训练 AI 的 epistemic honesty（认识诚实）。

> 🎯 **Harness 工程原则**：最好的安全规则不是"因为危险所以不准"，而是"因为事实如此所以不能那么说"——这比禁令更不容易被绕过。

---

### 0.5 🔗 对照第2课：上下文工程——System Prompt 本身就是最大的 context 消费者

你的第2课讨论了 context 爆炸和压缩策略。Fable 5 的 System Prompt 给你展示了另一面：**系统提示词本身就在消耗大量 context**。

算一笔账：

```
System Prompt            ≈ 27,000 tokens（这份文件本身）
用户上传的 Skills        ≈ 可变（docx/pdf/pptx/xlsx 等技能的说明文档）
对话历史                 ≈ 逐渐增长
工具调用结果             ≈ 每轮几百到几千 tokens
────────────────────────────────────────
总计                    → 可用 context 被持续挤压
```

Fable 5 的应对策略，你在这份 prompt 里能直接看到：

1. **Skills 按需加载**（行 290-305）：不是所有 Skills 都注入，而是"读取相关的 SKILL.md 是强制性的第一步"——这意味着它们不在 System Prompt 里，需要时再去读。
2. **Memory 系统外挂**（行 152-155）：重要信息存到外部，不是一直占着 context。
3. **Artifact Storage 外挂**（行 157-236）：给 Artifacts 提供 key-value 存储，"persists across sessions"——又一个把信息移到 context 之外的机制。
4. **对话压缩**（行 116）：明确提到 `long_conversation_reminder`——"helps Claude keep its instructions over long conversations"。

> 🎯 **Harness 工程原则**：System Prompt 越详细，留给对话的 context 越少。所以工业级的做法是把"静态知识"尽可能外挂（Skills 文件、Memory 系统、Storage API），只在 System Prompt 里保留"指向这些知识的指针"。

---

### 0.6 🔗 对照第3课：多 Agent 协作——Skills 和 MCP 的编排

Fable 5 里没有直接的"启动子 Agent"工具，但有两个概念跟你第3课的多 Agent 协作是同一个思想：

#### Skills 作为"专业化子 Agent"

Skills（行 1544-1562）本质上是**预编译的专业知识模块**：

```
docx          → "怎么创建/编辑 Word 文档"的专家知识
pdf           → "怎么处理 PDF"的专家知识
pptx          → "怎么做演示文稿"的专家知识
xlsx          → "怎么处理电子表格"的专家知识
frontend-design → "怎么设计好看的 UI"的专家知识
product-self-knowledge → "Anthropic 产品信息"的专家知识
```

这跟你第3课的"审查者 Agent"是同一个思路——**把特定领域的判断力封装成可调用的模块**。区别是：你的是"另一个 AI"，Fable 5 的是"一段专业知识文本"——但它们在 Harness 架构中的位置是相同的。

#### MCP 应用作为"外部 Agent"

行 238-285 定义了跟外部 MCP 应用交互的策略：

```
search_mcp_registry → 搜索可用的外部连接器
suggest_connectors  → 向用户推荐连接器
[third_party_mcp_app] → 第三方应用的触发规则
```

这套策略的精妙之处在于**什么时候自动用、什么时候推荐、什么时候沉默**：

- 用户**明确点名**某个连接器 → 直接用
- 用户**描述了需求但没点名** → 搜索 → 推荐 → 等用户选择
- 用户**只是闲聊** → 不推荐

这跟你第3课的"编排者 Agent 决定下一个该谁说话"是同一个角色——只是这里编排的是**人类用户的选择权**。

> 🎯 **Harness 工程原则**：多 Agent 编排不只是"A→B→C"，还包括"什么时候让人介入"、"什么时候闭嘴不推荐"。

---

### 0.7 🔗 对照第4课：完整 Harness 的组装

把你第4课的 `my_harness.py` 和 Fable 5 System Prompt 并排看：

| 你的 `my_harness.py` 区块 | Fable 5 System Prompt 对应位置 |
|---|---|
| 区块 1：工具箱定义（30 行） | 工具定义（行 615-1349，734 行） |
| 区块 2：权限系统（40 行） | 安全护栏 + 版权限制 + 网络隔离 + 文件只读（分散在 10+ 个段落） |
| 区块 3：上下文管理（20 行） | Skills 按需加载 + Memory 外挂 + Storage API + 对话压缩 |
| 区块 4：AI 决策模拟（30 行） | **不存在**——因为这是真实 LLM，不需要模拟 |
| 🆕 你没写的：行为准则 | 行 6-150（语气、风格、心理安全、知识截止日期） |
| 🆕 你没写的：搜索规则 | 行 422-565（何时搜索、如何引用、版权限制） |
| 🆕 你没写的：环境配置 | 行 1564-1581（网络白名单、文件系统权限） |

**你发现了吗？** System Prompt 里**没有 Agent 循环代码**——因为 Agent 循环不在 System Prompt 里，它在 **Harness 的 Python/TypeScript 代码里**。System Prompt 只管"AI 的行为"，不管"循环怎么转"。

这就是 Harness 架构的核心分工：

```
Harness Runtime（Python/TS 代码）
  ├── Agent 循环（while not done: think → act → observe）
  ├── 工具执行器（真的读写文件、发网络请求）
  ├── 权限判断 + 弹窗
  └── Context 压缩

System Prompt（注入给 LLM 的文本）
  ├── 行为准则（我是谁、什么能做、什么不能做）
  ├── 工具使用说明（每个工具怎么用）
  ├── 安全护栏（什么情况拒绝）
  └── 交互规则（何时搜索、何时推荐 MCP、语气风格）
```

> 🎯 **这是本课最重要的洞察**：Harness = Runtime + System Prompt。Runtime 管"怎么做"，System Prompt 管"该做什么"。两个都是 Harness 工程师的设计范围。

---

### 0.8 你没见过的：工业级 Harness 的额外层次

Fable 5 System Prompt 里有三个东西，你的课程没有涉及，但工业级 Harness 必须考虑：

#### 1. Epistemic Honesty（认识诚实）— 知道自己不知道什么

```
行 144：知识截止于 2026 年 1 月
行 146-148：涉及当前状态的任务必须先搜索
行 444："不认识的专有名词必须先搜索"硬规则
行 562：对搜索结果保持适当怀疑（阴谋论、SEO 优化内容）
```

这不是"安全"问题——这是**准确性问题**。一个不知道自己边界的 AI 比一个能力有限的 AI 更危险。

#### 2. Tone & Formatting Rules（语气与格式规范）— 行 54-76

```
不滥用列表和标题
不用 bullets 拒绝别人（"额外的关心有助于缓和打击"）
可长可短，看情况
对未成年人保持友好和适龄
```

这些东西在你的课程代码里不存在——因为模拟 Agent 不产生自然语言输出。但真实 Harness 必须管这个：**AI 输出的格式和语气直接影响用户信任**。

#### 3. User Wellbeing（用户福祉）— 行 78-110

这是一个完整的独立子系统，包含心理健康危机应对、饮食失调处理、自杀预防、不过度依赖 AI 的引导。这些规则不是"限制 AI"——而是**保护用户**。

你课程里的安全设计是"防止 AI 做错事"。这一层是"防止 AI 说错话伤害人"——完全不同的安全维度。

---

### 0.9 动手：用 Harness 眼镜读 System Prompt

现在打开 `CLAUDE-FABLE5-system-prompt.txt`，做这三个练习：

#### 练习 1（15 分钟）：标注"课程概念"

用四种颜色（或四种标记）标注这份文件：
- 🔴 所有跟**工具调用**相关的部分（对应第1课）
- 🔵 所有跟**安全/上下文**相关的部分（对应第2课）
- 🟢 所有跟**多 Agent/编排**相关的部分（对应第3课）
- 🟡 你课程里**完全没有涉及**的部分

你会惊讶：🟡 标记的部分可能占到 40% 以上——这就是工业级和教学版的差距。

#### 练习 2（10 分钟）：找出"冗余"

搜索 "CRITICAL"、"NON-NEGOTIABLE"、"HARD LIMIT"、"SEVERE VIOLATION" 这类全大写强调词——它们出现了多少次？为什么同样的规则要用不同的措辞重复多次？

答案：因为 LLM 对"强调程度"敏感。同样说"不要侵犯版权"，说一遍它可能不重视，说五遍并加 `HARD LIMIT` 它才会真正遵守。这是 System Prompt 工程里的一个重要手艺——**用措辞密度来表达优先级**。

#### 练习 3（15 分钟）：「如果你来裁」

假设你要把这份 27K token 的 System Prompt 砍到 10K tokens（给对话留更多空间）。你会砍掉哪些部分？为什么？

这个问题没有标准答案——但它逼你思考"什么规则是不可妥协的、什么规则是可以简化描述的"。这就是 Harness 工程师每天在做的事。

---

## 案例 1：Claude Code

你现在就在里面。前面拆了 System Prompt，现在看 Runtime 部分。

### Agent 循环

```
你的消息
  ↓
我"思考"（模型推理——你看不到这一步）
  ↓
我输出文本 / 调用工具
  ↓
（如果调了工具）Harness 执行 → 结果返回给我
  ↓
我继续思考 → 再输出 / 再调工具
  ↓
直到"我觉得回答完了"
```

**跟 System Prompt 的关系**：System Prompt 定义了"我能用什么工具"和"我该怎么行为"，Runtime 负责"执行循环"和"强制权限"。两者协作但独立。

### 工具体系

回顾这段对话中我用过的工具：

| 工具 | 做什么 | System Prompt 中有定义吗？ |
|---|---|---|
| Read / Write / Edit | 文件操作 | ✅ 对应 `view` + `str_replace` + `create_file` |
| Bash | 执行命令 | ✅ 对应 `bash_tool` |
| Glob / Grep | 搜索文件/内容 | ❌ Claude Code 特有 |
| TaskCreate / TaskUpdate | 管理任务 | ❌ Claude Code 特有 |
| AskUserQuestion | 向你提问 | ✅ 对应 `ask_user_input_v0` |
| WebSearch / WebFetch | 上网查资料 | ✅ 对应 `web_search` + `web_fetch` |

**值得注意的设计决策**：
- `Read` 和 `Write` 是分开的（不是"读写一体"），因为安全等级不同 ← 跟你的第2课一致
- `Edit` 用精确替换而不是全量覆盖——更安全
- `AskUserQuestion` 是一个工具——"向用户提问"是 Agent 循环的一部分，不是循环之外的东西 ← 跟 AutoGen 的"人类也是群聊参与者"同一种思想

### 上下文管理

Claude Code 的 context 管理非常复杂——但你能从外面观察到：

1. **System Prompt**（你在案例 0 里看到了）：每次对话开头固定注入
2. **Memory 系统**：重要信息存到外部文件（`MEMORY.md`），需要时再读取——不在 context 里常驻
3. **对话压缩**：长对话会被"总结"——你会在某条消息看到标记说之前的对话被压缩了
4. **Prompt Caching**：利用 Anthropic 的 cache 机制让重复内容（如 System Prompt）不重复计费

### 安全设计

- **分层权限**：读自动放行，写要确认，删更高权限——跟你第2课一致
- **沙箱**：Bash 命令的 sandbox 模式
- **审批记忆**：你可以让 Claude Code "记住"你对某个工具的审批决定
- **在 System Prompt 之外的安全层**：System Prompt 管"AI 应该拒绝什么"，Runtime 管"AI 的操作需要什么权限"——两层叠加

---

## 案例 2：LangChain

### 它是什么

LangChain 是开源世界里最流行的 Agent 框架。跟 Claude Code 不同——Claude Code 是一个产品，LangChain 是一个库（你用它来搭自己的产品）。

### 核心设计

**Chain vs Agent：**

```
Chain（链）：固定流程
  步骤A → 步骤B → 步骤C
  不管发生什么，永远这个顺序。

Agent（代理）：动态流程
  看情况 → 决定下一步 → 执行 → 再看情况 → ...
  跟你第一课学的 Agent Loop 一样。
```

LangChain 的后半段（LangChain Expression Language, LCEL）更偏向 Chain，前半段（AgentExecutor）是 Agent。

**LangChain 的 Agent Loop：**
```python
# LangChain 核心循环（简化版）
while not done:
    # 1. 把当前状态发给 LLM
    response = llm.invoke(prompt + history + tools)
    # 2. 如果 LLM 想用工具 → 执行工具
    if response.wants_tool:
        result = execute_tool(response.tool_name, response.tool_args)
        history.append(result)
    # 3. 如果 LLM 输出了最终答案 → 结束
    else:
        done = True
```

跟你第四课写的几乎一样。区别只是 LangChain 加了很多层抽象。

**跟 Fable 5 System Prompt 对照**：LangChain 里的 `prompt` 就相当于 System Prompt——定义 Agent 的行为准则和可用工具。但 LangChain 的 System Prompt 通常只有几十到几百行，不像 Fable 5 的 1586 行那样详尽。

### 值得注意的设计

- **Tool 定义用了 Pydantic 验证**：工具的输入参数有严格的类型检查——类似 Fable 5 的 JSON Schema 方式，但用 Python 类型系统
- **Callbacks 系统**：每一步都有钩子（hooks）——跟 Claude Code 的 hooks 系统同样的思想
- **Memory 类型很丰富**：ConversationBufferMemory、SummaryMemory、VectorStoreRetrievalMemory——对应你第2课的四种策略

---

## 案例 3：AutoGen（微软）

### 它是什么

AutoGen 专注于**多 Agent 对话**。它的核心洞察是："Agent 协作"本质上就是"多个 AI 在群聊"。

### 核心设计

**ConversableAgent**——所有 Agent 的基础类。给它角色设定、工具、和"跟谁聊天"的配置，它就能参与多 Agent 对话。

**GroupChat**——把多个 Agent 放在一个"群聊"里。一个"管理者"Agent 决定"下一个该谁说话了"。

```
群聊：你 + 工程师Agent + 设计师Agent + 审查Agent

你的消息："帮我设计一个网页的首页"
    ↓
管理者：下一个该工程师说话 → 工程师分析了需求
    ↓
管理者：下一个该设计师说话 → 设计师给出了布局方案
    ↓
管理者：下一个该审查说话 → 审查指出了两个问题
    ↓
管理者：下一个该工程师说话 → 工程师修复了问题
    ↓
...
管理者：任务完成，输出最终方案
```

跟你第三课写的模式一样——只是 AutoGen 做到了生产级别。

**跟 Fable 5 System Prompt 对照**：AutoGen 里每个 Agent 可以有自己的 System Prompt（就像 Fable 5 的 System Prompt 只定义了一个 Agent 的行为）。GroupChat 管理器的角色类似于 Fable 5 里的 MCP 编排策略——决定"下一个该谁"。

### 值得注意的设计

- **人类也是群聊的一个参与者**：你不是"在旁边看着"，你是群聊中的一个 Agent——跟 Fable 5 的 `ask_user_input_v0` 工具是同一思路
- **可插拔的 LLM**：不同 Agent 可以用不同模型——你的第3课没涉及这种异构设计
- **代码执行沙箱**：Agent 写的代码在 Docker 隔离环境里跑——你第2课"安全设计"的生产级实现

---

## 四个案例的对比

|  | Fable 5 System Prompt | Claude Code | LangChain | AutoGen |
|---|---|---|---|---|
| 是什么 | System Prompt（Harness 的"大脑配置"） | 完整产品（Runtime + Prompt） | Agent 开发库 | 多 Agent 协作库 |
| 定位 | 定义 AI 行为边界 | 软件开发全流程 | 通用 Agent/Chain 搭建 | 多 Agent 对话协作 |
| Agent 循环 | 不包含（在 Runtime 里） | 内部实现，用户不可见 | AgentExecutor 类 | GroupChat 管理器 |
| 工具定义 | JSON Schema（734 行） | Runtime 注册 + Prompt 描述 | Pydantic 模型 | Python 函数 + 装饰器 |
| 安全层数 | 5+ 维度叠加 | 分层权限 + 沙箱 | 开发者自己控制 | Docker 沙箱 |
| Context 策略 | Skills 外挂 + Memory + Storage | System Prompt + 压缩 + Cache | 多种 Memory 类型 | 群聊历史管理 |
| 代码量级 | 1586 行纯文本 | 数十万行代码 | 数十万行代码 | 数十万行代码 |
| 学习难度 | 低（文本，可阅读） | 低（直接用） | 中 | 中 |

---

## 动手：综合练习

### 练习 1（15 分钟）：找 System Prompt 的"影子"

翻回我们这段对话的开头，找一找我（Claude Code）的行为中哪些是 System Prompt 规定的、哪些是 Runtime 决定的：

- 我用中文回复——System Prompt 里没规定语言，这是 Runtime 的 `CLAUDE.md` 规定的
- 我分步做事（先读后写）——System Prompt 行 290 规定"先读 Skills 再写代码"的模式
- 我弹窗问你确认——Runtime 的权限系统，不是 System Prompt

### 练习 2（15 分钟）：设计一份"迷你 System Prompt"

为你第四课的 `my_harness.py` 写一份 System Prompt（100-200 字就够了）。它应该定义 `ai_decide()` 替换为真实 LLM 后，AI 的行为准则。包括：

- 我是谁（一个文件操作助手）
- 我能用什么工具（列出 TOOLS 里的工具）
- 我应该遵循什么原则（先读后写、一次一步、验证结果）
- 我有什么限制（不删除文件、不超过工作目录）

### 练习 3（20 分钟）：对比 System Prompt 的"版本演化"

Fable 5 的 System Prompt 包含了之前多个版本积累的规则。试着找出其中"打补丁"的痕迹——哪些规则看起来是因为之前出了事故才加上去的？

提示：关注措辞特别具体、特别强调的规则（比如"不能推荐握冰、弹橡皮筋"——这种具体程度说明之前可能出过相关问题）。

---

## 你刚学会的

- ✅ 用"Harness 眼镜"完整拆解了一份 1586 行的真实 System Prompt
- ✅ 工业级工具定义 = 你的 version × 10（JSON Schema、安全审计、错误预防）
- ✅ 工业级安全 = 你的 3 层 × 5+ 维度（内容 + 版权 + 网络 + 文件系统 + 心理健康 + ...）
- ✅ System Prompt 和 Runtime 的分工：一个管行为，一个管执行
- ✅ Harness = Runtime + System Prompt（两个都在 Harness 工程师的设计范围）
- ✅ Claude Code、LangChain、AutoGen 的架构差异和共同模式
- ✅ 怎么读任何一个 AI 产品的 System Prompt 并提取其 Harness 设计决策

---

## 🎓 你完成了所有五课

回头看看：
- 第一课：Agent 怎么转、工具怎么用
- 第二课：记忆满了怎么办、手怎么管
- 第三课：多个 Agent 怎么配合、怎么评估好坏
- 第四课：把所有东西拼起来做了一个真的 Harness
- 第五课：拆了四个世界顶级的 Harness 实现（含一份完整的真实 System Prompt）

**你去学任何 AI Agent 产品，都能看到它的骨架。你不再是从零开始的初学者——你有了一个框架。**

---

## 往哪走

- **想深入代码**：拿你第四课的 `my_harness.py`，参考 Fable 5 System Prompt 里的 JSON Schema 格式，重写你的 `TOOLS` 定义
- **想深入设计**：读 Anthropic 的 [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) 博客文章
- **想动手做产品**：找自己的痛点，用第四课的模板 + 真实的 System Prompt 设计，搭一个专用 Agent
- **想追踪前沿**：关注 Anthropic、OpenAI、LangChain、AutoGen 的工程博客——你现在能看懂他们在说什么了

---

**最后一句话：Harness 工程的核心不是技术，是判断力。你什么时候该给 AI 更多自由，什么时候该收紧缰绳——这个判断力只能在实践中长出来。去搭东西吧。**
