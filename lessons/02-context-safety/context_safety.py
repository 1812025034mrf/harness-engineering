"""
🛡️ 第二课：上下文工程 + 安全设计
====================================
两个演示教你 Harness 的两大支柱：
  A. 上下文工程 — AI 的"记忆"是有限的，满了怎么办？
  B. 安全设计   — AI 有了手之后，怎么防止它乱碰？

运行方式：
    python context_safety.py
"""

import sys
import time

# 让 Windows 终端能正常显示 emoji 和中文
sys.stdout.reconfigure(encoding='utf-8')

# ============================================================
# 演示 A：上下文工程 —— Context Window 有限，记忆怎么管？
# ============================================================

def demo_context():
    print("=" * 55)
    print("📦 演示 A：上下文爆炸 + 压缩")
    print("=" * 55)
    print()
    print("想象 AI 在做一个需要很多轮循环的任务：")
    print("它每轮都把结果存进 memory，memory 越来越长...\n")

    # 模拟 15 轮 Agent 循环
    memory = []  # AI 的"记忆堆"
    context_limit = 3000  # 假设 context window 只有 3000 字（真实的是 200K tokens，但原理一样）

    for step in range(1, 16):
        # AI 这一轮做的事情
        result = f"第{step}轮：读取了文件 file_{step}.py，内容：[import os, import sys, def main(): return {step*100}]"
        memory.append(result)

        # 计算当前 memory 总共多长了
        full_context = "\n".join(memory)
        context_size = len(full_context)

        # 显示状态
        status = "✅ 正常" if context_size < context_limit else "🔥 爆了！"
        bar = "█" * min(50, context_size // 60)  # 可视化条

        print(f"  第 {step:2d} 轮 | 记忆长度：{context_size:4d} 字 {bar} {status}")

        if context_size >= context_limit:
            print(f"\n  ⚠️  Context Window 满了！AI 已经看不到最早的信息了。")
            print(f"  如果继续，AI 会'忘记'任务是什么...\n")
            break

    # ---- 解决：压缩策略 ----
    print("\n" + "-" * 40)
    print("💡 Harness 的解决方案：压缩")
    print("-" * 40)
    print("不是存储每一轮的完整文本，而是只保留'做了什么'的摘要。\n")

    # 模拟压缩：把详细结果压缩成一句话摘要
    compressed_memory = []
    for item in memory:
        # 压缩：从约 80 字 → 约 20 字
        summary = f"读了 {item.split('：')[1].split('，')[0]}" if "读取了" in item else item[:20]
        compressed_memory.append(summary)

    full_context_before = len("\n".join(memory))
    full_context_after = len("\n".join(compressed_memory))

    print(f"  压缩前：{full_context_before} 字")
    print(f"  压缩后：{full_context_after} 字")
    print(f"  节省了：{full_context_before - full_context_after} 字（{(1 - full_context_after/full_context_before)*100:.0f}%）")

    # 【动手改①】这个压缩比例是硬编码的。如果改成更激进的压缩（比如压缩到 10 字/条），
    # 信息丢失会更多——AI 可能忘掉关键细节。试试改成不同的压缩粒度。

    print("\n  ⚡ 代价：AI 失去了一些细节（比如 file_5.py 的具体内容是什么）")
    print("  ✅ 好处：AI 还能看到 15 轮前的信息，不会'忘记'任务本身")
    print("  🎯 这就是 Harness 工程师每天都在做的权衡。\n")


# ============================================================
# 演示 B：安全设计 —— AI 的手需要边界
# ============================================================

# 权限配置表：每个工具的风险等级和对应的处理方式
PERMISSIONS = {
    "read_file": {
        "risk": "🟢 低",
        "policy": "auto",       # 自动放行
        "reason": "读文件不会改变任何东西，安全",
    },
    "write_file": {
        "risk": "🟡 中",
        "policy": "confirm",    # 需要用户确认
        "reason": "修改文件内容，可能是你想要的也可能不是",
    },
    "delete_file": {
        "risk": "🔴 高",
        "policy": "double_confirm",  # 双重确认
        "reason": "删除不可逆！必须非常确定用户想要",
    },
    "run_command": {
        "risk": "🔴 高",
        "policy": "deny",       # 【动手改②】改成 "confirm" 看看
        "reason": "执行任意命令非常危险（rm -rf / 之类的）",
    },
}

def check_permission(tool_name):
    """
    检查一个工具调用是否被允许。
    这是 Harness 安全系统的核心函数。
    返回：(是否允许, 说明)
    """
    if tool_name not in PERMISSIONS:
        return (False, "未知工具，拒绝执行")

    config = PERMISSIONS[tool_name]

    if config["policy"] == "auto":
        return (True, f"自动放行（{config['reason']}）")

    elif config["policy"] == "confirm":
        print(f"\n  ⚠️  风险等级 {config['risk']}：{config['reason']}")
        print(f"  AI 想执行 [{tool_name}]")
        answer = input("  允许吗？(y/n): ")
        return (answer.lower() == 'y', "用户批准" if answer.lower() == 'y' else "用户拒绝")

    elif config["policy"] == "double_confirm":
        print(f"\n  🚨 风险等级 {config['risk']}：{config['reason']}")
        print(f"  AI 想执行 [{tool_name}] — 这个操作不可逆！")
        answer1 = input("  确认第一次：你确定要执行吗？(y/n): ")
        if answer1.lower() != 'y':
            return (False, "用户第一次确认就拒绝了")
        answer2 = input("  确认第二次：真的确定？这个操作无法撤销 (y/n): ")
        return (answer2.lower() == 'y', "双重确认通过" if answer2.lower() == 'y' else "用户第二次确认时拒绝")

    elif config["policy"] == "deny":
        return (False, f"自动拒绝（{config['reason']}）")

    return (False, "未知策略")


def demo_safety():
    print("\n" + "=" * 55)
    print("🔐 演示 B：权限系统")
    print("=" * 55)
    print()

    # 模拟 AI 想做的一系列操作
    ai_actions = [
        {"tool": "read_file", "params": {"file_path": "config.py"}, "reason": "看看配置"},
        {"tool": "write_file", "params": {"file_path": "config.py", "content": "debug=False"}, "reason": "关闭调试模式"},
        {"tool": "delete_file", "params": {"file_path": "old_backup.zip"}, "reason": "清理旧备份"},
        {"tool": "run_command", "params": {"cmd": "pip install requests"}, "reason": "装一个库"},
    ]

    for action in ai_actions:
        tool = action["tool"]
        print(f"\n🤖 AI 说：我想用 [{tool}]，因为：{action['reason']}")

        allowed, message = check_permission(tool)

        if allowed:
            print(f"  ✅ 执行了：{message}")
        else:
            print(f"  ❌ 被拦截：{message}")

        time.sleep(0.3)

    print("\n" + "-" * 40)
    print("💡 Human-in-the-loop（人机协同）：")
    print("   AI 负责思考和决定，人负责在关键节点把关。")
    print("   这不是不信任 AI——而是承认 AI 会犯错、会误解、")
    print("   会给'清理项目'和'删光代码'画等号。")
    print("-" * 40)


# ============================================================
# 运行
# ============================================================
if __name__ == "__main__":
    demo_context()
    demo_safety()

    print("\n" + "=" * 55)
    print("💡 你刚看到的：")
    print("   Context 从 0 涨到爆炸               ← 没有管理的话")
    print("   压缩把 6000 字变成 1500 字           ← Harness 的应对")
    print("   读取自动放行、写入要确认、删除要双确认 ← 分层权限")
    print("=" * 55)
    print("\n✏️  打开这个文件，找 【动手改①】 和 【动手改②】，修改参数重新跑。")
