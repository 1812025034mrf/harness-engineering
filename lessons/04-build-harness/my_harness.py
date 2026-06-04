"""
🏗️ 第四课：你的第一个完整 Harness
======================================
把前三课全拼在一起：Agent 循环、工具调用、上下文管理、权限系统。
~80 行。每一个 # 都是解释。先跑起来，再打开读。

运行方式：
    python my_harness.py

你会看到一个交互式的 Mini AI Agent。
输入任务 → 它思考 → 行动 → 观察 → 再思考 → 直到完成。
"""

import sys
import time
import os

# 让 Windows 终端能正常显示 emoji 和中文
sys.stdout.reconfigure(encoding='utf-8')

# ============================================================
# 区块 1：工具箱
# ============================================================
# 每个工具都有：名字、描述（AI 读这个决定用不用）、参数、风险等级、真正的执行函数
TOOLS = {
    "read_file": {
        "description": "读取文件内容",
        "params": ["file_path"],
        "risk": "low",
        # ↓ 真正的实现：用 Python 内置的 open() 读硬盘上的真文件
        "run": lambda p: open(p["file_path"], "r", encoding="utf-8").read()[:500],
    },
    "write_file": {
        "description": "把内容写入文件（会覆盖原内容）",
        "params": ["file_path", "content"],
        "risk": "medium",
        "run": lambda p: (
            open(p["file_path"], "w", encoding="utf-8").write(p["content"]),
            f"✅ 已写入 {p['file_path']}（{len(p['content'])} 字）"
        )[1],  # 返回后面的状态消息
    },
    "list_dir": {
        "description": "列出目录里的所有文件",
        "params": ["dir_path"],
        "risk": "low",
        "run": lambda p: "\n".join(os.listdir(p["dir_path"])) if os.path.exists(p["dir_path"]) else "目录不存在",
    },
    "search_memory": {
        "description": "在 Agent 的记忆里搜索关键词",
        "params": ["keyword"],
        "risk": "low",
        # 这个工具能搜 memory——注意它需要访问外部的 memory 变量
        # 后面函数里会通过闭包来处理
        "run": None,  # 运行时动态设置
    },
}

# ============================================================
# 区块 2：权限系统
# ============================================================
def check_permission(tool_name, params):
    """
    检查这个操作能不能执行。
    返回 (是否允许, 消息)
    """
    tool = TOOLS[tool_name]
    risk = tool["risk"]

    if risk == "low":
        # 低风险：自动放行
        return (True, "🟢 自动放行")

    elif risk == "medium":
        # 中风险：需要用户确认
        print(f"\n  ⚠️  AI 想执行 [{tool_name}]: {params}")
        answer = input("  允许吗？(y/n，直接回车=y): ")
        if answer.lower() in ("", "y"):
            return (True, "🟡 用户批准")
        else:
            return (False, "🟡 用户拒绝")

    elif risk == "high":
        # 高风险：双重确认
        print(f"\n  🚨 【高风险操作】AI 想执行 [{tool_name}]: {params}")
        a1 = input("  你确定要执行吗？这个操作不可逆 (yes/n): ")
        if a1.lower() != "yes":
            return (False, "🔴 用户拒绝")
        a2 = input("  第二次确认：真的确定吗？(yes/n): ")
        if a2.lower() == "yes":
            return (True, "🔴 双重确认通过")
        else:
            return (False, "🔴 第二次确认时拒绝")

    return (False, "未知风险等级")

# ============================================================
# 区块 3：上下文管理器
# ============================================================
def manage_context(memory, max_size=20):
    """
    如果 memory 太大，压缩最早的内容。
    这就是 Context Engineering 的核心——不是说存越多越好。
    """
    if len(memory) <= max_size:
        return memory  # 还没到上限，不管

    # 策略：保留最近 70% 的完整内容，压缩最早的 30%
    keep_recent = int(max_size * 0.7)
    recent = memory[-keep_recent:]   # 最近的保留完整
    old = memory[:-keep_recent]      # 早的要压缩

    # 压缩：把多条合并成一条摘要
    if old:
        summary = f"[...省略了 {len(old)} 条早期记录，内容包括：{'; '.join(m[:30] for m in old[:3])}...]"
        memory = [summary] + recent

    return memory

# ============================================================
# 区块 4：AI 决策模拟
# ============================================================
# 真实系统中，这里是一次 LLM API 调用（发给 Claude/GPT）。
# 这里我们用简单的规则来模拟，让你看这个"接口"长什么样。
# 如果你有 API key，只需要改这一个函数——其他地方完全不用动。
def ai_decide(task, memory, step):
    """
    AI 看到任务和当前记忆，决定下一步做什么。
    返回：(工具名, 参数字典) 或 ("__done__", {})
    """
    # 简化版的"AI 推理"：根据任务里的关键词决定做什么
    task_lower = task.lower()

    # 第一步：通常先看看环境（读文件或列目录）
    if step == 1:
        if ".txt" in task or "文件" in task:
            # 提到文件 → 先读
            # 从任务里提取文件名（简化版）
            for word in task.split():
                if "." in word and any(word.endswith(ext) for ext in [".txt", ".py", ".md"]):
                    return ("read_file", {"file_path": word})
            return ("list_dir", {"dir_path": "."})
        return ("list_dir", {"dir_path": "."})

    # 第二步：执行主要操作
    if step == 2:
        if "写" in task or "创建" in task or "改" in task:
            return ("write_file", {"file_path": "output.txt", "content": "这是 AI 创建的文件。任务：" + task})
        if "搜" in task:
            return ("search_memory", {"keyword": task})
        if "删" in task:
            return ("delete_file", {"file_path": "output.txt", "risk": "high"})  # 这里会触发权限
        return ("read_file", {"file_path": "output.txt"})

    # 第三步：验证
    if step == 3:
        # 读一下自己刚写的东西，确认无误
        return ("read_file", {"file_path": "output.txt"})

    # 超过三步：默认完成了
    return ("__done__", {})

# ============================================================
# 主函数：把一切串起来
# ============================================================
def run_harness():
    print("=" * 55)
    print("🏗️  你的 Mini Harness 启动了")
    print("=" * 55)
    print()
    print("我能用的工具：")
    for name, info in TOOLS.items():
        print(f"  🔧 {name}: {info['description']}")
    print()

    # 从用户那里获取任务
    task = input("📋 给我一个任务（或直接回车用默认任务）：").strip()
    if not task:
        task = "读一下当前目录，然后创建一个 output.txt 文件，里面写上一句话"
        print(f"  （使用默认任务：{task}）")

    print(f"\n📋 任务：{task}")
    print(f"🛡️  最大步数：10\n")
    print("--- Agent 循环开始 ---\n")

    # 初始化
    memory = []     # AI 的记忆
    max_steps = 10  # 保险丝

    # 把 search_memory 工具的执行函数设置好（需要访问 memory）
    TOOLS["search_memory"]["run"] = lambda p: (
        f"搜索 '{p['keyword']}' 的结果：\n" +
        "\n".join(f"  [{m[:80]}...]" for m in memory if p['keyword'].lower() in m.lower())
        if any(p['keyword'].lower() in m.lower() for m in memory)
        else f"没有找到关于 '{p['keyword']}' 的记忆"
    )

    # ==========================================
    # 主循环：Agent 的心跳
    # ==========================================
    for step in range(1, max_steps + 1):
        print(f"┌─ 第 {step} 轮 ───────────────────────────")

        # ----- 1. 管理上下文 -----
        memory = manage_context(memory)

        # ----- 2. AI 思考 + 决策 -----
        print("│ 🧠 思考中...")
        tool_name, params = ai_decide(task, memory, step)
        print(f"│ 💡 决定：用 [{tool_name}] {params if params else ''}")

        # ----- 3. 检查是否完成 -----
        if tool_name == "__done__":
            print("│ 🎯 AI 判断：任务完成！")
            break

        # ----- 4. 权限检查 -----
        allowed, perm_msg = check_permission(tool_name, params)
        if not allowed:
            observation = f"❌ 被拦截：{perm_msg}"
            print(f"│ {observation}")
            memory.append(f"[第{step}轮] 尝试用 {tool_name}，但 {observation}")

            # 问用户：要不要换个方式继续？
            cont = input("  ↻ 继续执行吗？(y/n，直接回车=y): ")
            if cont.lower() not in ("", "y"):
                print("│ ⏹️  用户终止")
                break
            continue

        # ----- 5. 执行工具 -----
        print(f"│ 🔧 执行 [{tool_name}]...")
        try:
            result = TOOLS[tool_name]["run"](params)
            print(f"│ 👁️  结果：{str(result)[:200]}")
            observation = str(result)[:300]  # 限制长度，模拟真实 context 约束
        except Exception as e:
            observation = f"❌ 执行失败：{e}"
            print(f"│ {observation}")

        # ----- 6. 写入记忆 -----
        memory.append(f"[第{step}轮] 用 {tool_name} 执行，结果：{observation[:100]}")

        # ----- 7. 简单检查：是否该停止了 -----
        # 如果连续两轮做了同样的事，可能卡住了
        if len(memory) >= 2 and memory[-1][:30] == memory[-2][:30]:
            print("│ ⚠️  检测到重复操作，可能卡住了")

        print("└──────────────────────────────────")
        time.sleep(0.2)

    # ==========================================
    # 循环结束
    # ==========================================
    print(f"\n--- Agent 循环结束（共 {step} 轮）---")
    print(f"📝 最终 memory 长度：{len(memory)} 条")
    print(f"📝 最后 3 条记忆：")
    for m in memory[-3:]:
        print(f"   {m[:120]}")

    print("\n" + "=" * 55)
    print("🏁 Harness 运行完毕")
    print("=" * 55)

# ============================================================
# 启动
# ============================================================
if __name__ == "__main__":
    run_harness()
    print("\n💡 这就是你的第一个完整 Harness。")
    print("   打开 my_harness.py，找到 ai_decide() 函数——")
    print("   那是唯一需要改的地方。把它替换成真实的 LLM API 调用，")
    print("   这个 Mini Harness 就能驱动真正的 AI 了。")
    print("   其他的（循环、工具、权限、上下文）都已经是'真的'了。")
