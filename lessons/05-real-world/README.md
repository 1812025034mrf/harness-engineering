# 第五课：拆解真实世界的 Harness

**时间：约 2 小时 | 从"会做"到"有自己的判断"**

---

## 这一课干什么

前面四课你在"做"。这一课你在"看"——看世界上最好的 Harness 是怎么设计的。

三个案例：
1. **Claude Code**（你正在用的）—— Harness 的巅峰之作
2. **LangChain** —— 开源 Agent 框架的标杆
3. **AutoGen**（微软）—— 多 Agent 协作的标杆

每个案例，我们问同样的问题：
- Agent 循环怎么转？
- 工具怎么定义？
- 上下文怎么管？
- 安全边界在哪？
- 多 Agent 怎么协作？

---

## 案例 1：Claude Code

你现在就在里面。回顾我们这段对话，你能看到 Harness 在运转的所有痕迹：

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

### 工具体系

回顾这段对话中我用过的工具——翻上去看看。Claude Code 给我装了：

| 工具 | 做什么 |
|---|---|
| Read / Write / Edit | 文件操作 |
| Bash | 执行命令 |
| Glob / Grep | 搜索文件/内容 |
| TaskCreate / TaskUpdate | 管理任务 |
| AskUserQuestion | 向你提问 |
| WebSearch / WebFetch | 上网查资料 |

**值得注意的设计决策：**
- `Read` 和 `Write` 是分开的工具（不是"读写一体"），因为安全等级不同
- `Edit` 存在（不仅仅是 `Write`），因为它用精确替换而不是全量覆盖——更安全
- `AskUserQuestion` 是一个工具——这意味着"向用户提问"是 Agent 循环的一部分，不是循环之外的什么东西

### 上下文管理

Claude Code 的 context 管理非常复杂——但你能从外面观察到：

1. **系统提示（System Prompt）**：每次对话开头固定注入的规则——定义了我是谁、能做什么、怎么做。这本身就是 context 的一部分。
2. **Memory 系统**：重要信息存到外部文件（`MEMORY.md`），需要时再读取——不是一直占着 context。
3. **对话压缩**：长对话会被"总结"——你会在某条消息看到 `<system-reminder>` 标记说之前的对话被压缩了。
4. **cache 优化**：Claude Code 利用 prompt caching 让重复发送的内容（比如系统提示）不消耗 token。

### 安全设计

- **分层权限**：读文件自动放行（你在 settings 里可以改），写文件默认要确认，删文件需要更高权限
- **沙箱**：Bash 命令的 sandbox 模式
- **审批记忆**：你可以让 Claude Code "记住"你对某个工具的审批决定——下次不再问

### 多 Agent

Claude Code 有 `Agent` 工具和 `Workflow` 工具——能启动子 Agent 去并行处理任务。你在这段对话里可能已经看到了。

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

### 值得注意的设计

- **Tool 定义用了 Pydantic 验证**：工具的输入参数有严格的类型检查。比你的 dict 更安全，但也更复杂。
- **Callbacks 系统**：每一步都有钩子（hooks）——在"开始思考"、"工具执行前"、"工具执行后"这些时间点，你可以插入自己的逻辑。Claude Code 的 hooks 系统也是同样的思想。
- **Memory 类型很丰富**：ConversationBufferMemory（全量保存）、ConversationSummaryMemory（自动摘要）、VectorStoreRetrievalMemory（用向量搜索相关记忆）——跟你第二课学的四种策略对应。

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

### 值得注意的设计

- **人类也是群聊的一个参与者**：你不是"在旁边看着"，你是群聊中的一个 Agent。这个设计非常巧妙——"向用户提问"和"调用另一个 Agent"在代码层面是一样的操作。
- **可插拔的 LLM**：Agent 不绑定到特定模型。工程师 Agent 可以用 Claude，设计师 Agent 可以用 GPT——各自用最合适的模型。
- **代码执行沙箱**：AutoGen 内置了 Docker 沙箱，Agent 写的代码在隔离环境里跑——这是你第二课"安全设计"的生产级别实现。

---

## 三个案例的对比

|  | Claude Code | LangChain | AutoGen |
|---|---|---|---|
| 定位 | 产品（给最终用户用） | 库（给开发者用） | 库（给开发者用） |
| 核心能力 | 软件开发全流程 | 通用 Agent/Chain 搭建 | 多 Agent 对话协作 |
| Agent 循环 | 内部实现，用户不可见 | AgentExecutor 类 | GroupChat 管理器 |
| 多 Agent | Sub-agent + Workflow | RunnableParallel | GroupChat |
| 安全 | 分层权限 + 沙箱 | 开发者自己控制 | Docker 沙箱 |
| 学习难度 | 低（直接用） | 中 | 中 |

---

## 动手：在对话中拆解 Claude Code

现在就可以做，不需要写代码：

### 练习 1（10 分钟）：统计工具使用
翻回我们这段对话的开头，统计我（Claude Code）在这一轮对话中用了几种工具、每种用了几次。这个数字告诉你 Claude Code 的 Harness 在解决这个任务时的"行为模式"。

### 练习 2（10 分钟）：观察权限弹窗
回顾对话中你看到的每一次权限弹窗（"Approve?"、"Allow?"）。哪些操作被弹窗了？哪些没有？这个规律跟你第二课学的分层权限模型一致吗？

### 练习 3（15 分钟）：设计你的理想 Harness
如果让你设计一个"帮程序员写代码的 AI 助手"的 Harness：
- 你需要哪些工具？（列出 5-8 个）
- 每个工具的风险等级是什么？
- Agent 循环的最大步数设多少？
- 你会用几个 Agent？各自什么角色？

---

## 你刚学会的

- ✅ Claude Code、LangChain、AutoGen 的架构差异
- ✅ 三个系统的 Agent Loop 分别怎么实现
- ✅ 工具定义、上下文管理、安全设计在三个系统中的不同选择
- ✅ 怎么带着"Harness 工程"的眼镜去看任何一个 AI 产品

---

## 🎓 你完成了所有五课

回头看看：
- 第一课：Agent 怎么转、工具怎么用
- 第二课：记忆满了怎么办、手怎么管
- 第三课：多个 Agent 怎么配合、怎么评估好坏
- 第四课：把所有东西拼起来做了一个真的 Harness
- 第五课：拆了三个世界顶级的 Harness，形成了自己的判断框架

**你不再是从零开始的初学者。你有了一个框架，可以拆解任何 AI Agent 系统。**

---

## 往哪走

- **想深入代码**：拿你第四课的 `my_harness.py`，把 `ai_decide()` 函数替换成真实的 Claude API 调用。只需要改一个函数。
- **想深入设计**：读 Anthropic 的 [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) 博客文章（如果需要我可以帮你获取内容）。
- **想动手做产品**：找一个你自己的痛点，用你第四课的模板搭一个专用 Agent。
- **想追踪前沿**：关注 Anthropic、OpenAI、LangChain、AutoGen 的工程博客。

---

**最后一句话：Harness 工程的核心不是技术，是判断力。你什么时候该给 AI 更多自由，什么时候该收紧缰绳——这个判断力只能在实践中长出来。去搭东西吧。**
