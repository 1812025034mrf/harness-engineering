"""
🤖 第一课：Agent 循环 + 工具调用
==================================
你不需要懂编程。这一课你只需要：看代码 → 跑起来 → 改数字 → 看变化。

每一个 # 后面都是解释——读它们，别怕代码本身。

运行方式：
    python agent.py
"""

import sys
import time  # 只是用来制造"思考中..."的停顿效果

# 让 Windows 终端能正常显示 emoji 和中文
sys.stdout.reconfigure(encoding='utf-8')

# ============================================================
# 首先，理解什么是 Harness
# ============================================================
# AI 模型本身只是一个"大脑"——它能思考，但没办法做任何事。
# Harness 是给大脑装上的"身体"：
#   - 给它手（工具调用）
#   - 给它眼睛（观察执行结果）
#   - 给它边界（安全规则、最大步数）
#   - 给它记忆管理（上下文、压缩、遗忘）
#
# 你现在用的 Claude Code 就在一个 Harness 里运行。
# 你看到的每一次"读文件"、"执行命令"——
# 都是 Harness 在替我做这些事。
# 我只负责决定"做什么"，Harness 决定"怎么做"和"能不能做"。
# ============================================================

# ============================================================
# 第一部分：定义"工具箱"
# ============================================================
# 这是 AI 能用的所有工具。每个工具有名字、描述、和需要的参数。
# 想一想：为什么"描述"这么重要？
# 答：因为 AI 是读这些描述来决定"我该用哪个工具"的。
# 描述写得太简略 → AI 不知道该用
# 描述写得太详细 → 浪费 AI 的"记忆空间"（context window，后面会讲）
TOOLS = {
    "read_file": {
        "description": "读取文件内容",
        # ↓ 这个参数定义告诉 AI："用我的时候，必须提供 file_path"
        "params": ["file_path"],
    },
    "write_file": {
        "description": "写入内容到文件",
        "params": ["file_path", "content"],
    },
    "search_web": {
        "description": "在网络上搜索信息",
        "params": ["query"],
    },
}

# ============================================================
# 第二部分：模拟执行工具
# ============================================================
# 在真实系统中，这段代码会真的读硬盘、真的发网络请求。
# 这里我们模拟一下，让你看到流程。
def execute(tool_name, params):
    """
    Harness 帮 AI 执行一个工具。
    参数：
        tool_name: 工具名（比如 "read_file"）
        params: 参数字典（比如 {"file_path": "report.txt"}）
    返回：
        执行结果字符串（会展示给 AI 看）
    """
    if tool_name == "read_file":
        # 模拟读取：返回假文件内容
        return f"📄 {params.get('file_path', '未知文件')} 的内容：[今天天气很好，错字，阳光明媚。]"

    elif tool_name == "write_file":
        # 模拟写入：假装保存成功
        return f"✅ 已写入 {params.get('file_path', '未知文件')}，内容：{params.get('content', '')[:30]}..."

    elif tool_name == "search_web":
        # 模拟搜索
        return f"🔍 关于 '{params.get('query', '')}' 的搜索结果：...（3 条相关结果）"

    else:
        return f"❌ 未知工具：{tool_name}"

# ============================================================
# 第三部分：Agent 循环 —— 整个 Harness 的心脏
# ============================================================
# 下面这个循环就是 AI Agent 的"心跳"。
# 它不停地：思考 → 行动 → 观察 → 思考 → ...
# 直到任务完成，或者达到最大步数（保险丝烧断）。
# ============================================================

# 这是给 AI 的任务
TASK = "在 report.txt 中，把所有的 '错字' 改成 '正确'，然后保存"

# 安全设置：最多循环几轮
# 【动手改①】把 5 改成 2，重新跑，看看会发生什么？
MAX_STEPS = 5

# ============================================================
# 模拟 AI 的"记忆"——在真实系统中，这叫 messages 或 history
# ============================================================
# AI 把它看到的所有东西存在这里。
# 每一轮循环，这里都会变长。
# （第二课会讲，这里变太长会出问题——context window 是有上限的）
memory = []

def ai_think(memory, current_step):
    """
    模拟 AI 的"思考"过程。
    在真实系统中，这里会调用 Claude/GPT，把 memory 发过去，得到下一步行动。
    这里我们用手写的逻辑来模拟，让你看清楚决策是怎么做出的。
    返回：
        (tool_name, params, reason) — 选什么工具、什么参数、为什么
    """
    # 第一步：先看看文件里有什么（必须先读才知道要不要改）
    if current_step == 1:
        return ("read_file", {"file_path": "report.txt"}, "先看看文件里有什么")

    # 第二步：文件里有错字，改掉它
    elif current_step == 2:
        return ("write_file", {
            "file_path": "report.txt",
            "content": "今天天气很好，正确，阳光明媚。"
        }, "发现了'错字'，把它改成'正确'")

    # 第三步：改完了，再读一遍确认
    elif current_step == 3:
        return ("read_file", {"file_path": "report.txt"}, "改完了，确认一下修改成功")

    # 第四步：确认完毕，任务完成
    # 【动手改②】试试把一个 action 改成重复前一步的，看 Agent 会不会卡住？
    else:
        return ("read_file", {"file_path": "report.txt"}, "任务终止，运行完毕")

# ============================================================
# 主循环
# ============================================================
print("=" * 55)
print("🤖 Mini Agent 启动")
print("=" * 55)
print(f"\n📋 任务：{TASK}")
print(f"🛡️  保险丝：最多 {MAX_STEPS} 轮\n")
print("--- Agent 循环开始 ---\n")

completed = False

for step in range(1, MAX_STEPS + 1):
    print(f"┌─ 第 {step} 轮 ───────────────────────────────────")

    # ----- 阶段 1 & 2：思考 + 决定（在真实系统里，这是一次 LLM 调用）-----
    print("│ 🧠 AI 在思考...")
    time.sleep(0.3)  # 模拟 AI 思考的时间
    tool_name, params, reason = ai_think(memory, step)
    print(f"│ 💡 决定：{reason}")

    # ----- 阶段 3：行动 -----
    print(f"│ 🔧 调用工具：{tool_name}({params})")

    if tool_name == "__done__":
        result = "✅ 任务完成"
        completed = True
    else:
        result = execute(tool_name, params)

    # ----- 阶段 4：观察 -----
    print(f"│ 👁️  结果：{result}")

    # 把这一轮的经历写进记忆（下一轮 AI 会"看到"这些记忆）
    memory.append({
        "step": step,
        "action": tool_name,
        "observation": result,
    })

    print("└──────────────────────────────────────────")

    if completed:
        break

# ============================================================
# 循环结束
# ============================================================
print(f"\n--- Agent 循环结束（共 {step} 轮）---")

if completed:
    print("✅ 任务完成！")
else:
    print(f"⚠️  达到最大步数 {MAX_STEPS}，保险丝熔断，Agent 强制停止。")
    print("   这是 Harness 的保护机制——防止 AI 无限循环烧钱。")

print("\n" + "=" * 55)
print("💡 你刚看到的：")
print("   for step in range(1, MAX_STEPS+1)   ← Agent 的心跳")
print("   ai_think()                          ← AI 做决策的地方")
print("   execute()                           ← Harness 执行工具")
print("   memory.append()                     ← 把结果写进记忆")
print("   MAX_STEPS                           ← 保险丝")
print("=" * 55)
print("\n✏️  现在打开这个文件，找到标记 【动手改①】 和 【动手改②】 的地方，")
print("   改数字、改 action、加步骤，重新跑，看变化。")
print("   改代码 > 读代码。动手才是学会。")
