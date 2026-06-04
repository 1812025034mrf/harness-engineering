"""
🤝 第三课：多 Agent 协作 + 评估体系
======================================
两个演示：
  A. 两个 Agent 合作完成任务（写作者 + 审查者）
  B. 用评估指标对比两个不同的 Harness 配置

运行方式：
    python multi_agent.py
"""

import sys
import time

# 让 Windows 终端能正常显示 emoji 和中文
sys.stdout.reconfigure(encoding='utf-8')

# ============================================================
# 演示 A：多 Agent 协作 —— 写作者 + 审查者
# ============================================================

def demo_multi_agent():
    print("=" * 55)
    print("🤝 演示 A：两个 Agent 协作")
    print("=" * 55)
    print()

    # 共享的记忆空间——两个 Agent 都能看到这里的内容
    shared_memory = []

    # ----- 任务 -----
    task = "写一个 Python 函数，输入一个列表，返回去重并排序后的列表"

    # ============================================
    # Agent 1：写作者 — 负责产出
    # ============================================
    def writer_agent(task, feedback=None):
        """写作者 Agent：收到任务（和可能的修改意见），产出代码"""
        print("✍️  【写作者 Agent】正在写代码...")

        if feedback is None:
            # 第一次写
            code = """
def process_list(items):
    # 去重然后排序
    result = list(set(items))
    result.sort()
    return result
"""
            print(f'   产出：\n{code}')
        else:
            # 根据反馈修改
            print(f"   收到审查意见：{feedback}")
            code = """
def process_list(items):
    # 去重然后排序（修复版：处理空输入和类型检查）
    if items is None:
        return []
    # 去重
    result = list(set(items))
    # 排序（支持混合类型时的优雅处理）
    try:
        result.sort()
    except TypeError:
        result = sorted([str(x) for x in result])
    return result
"""
            print(f'   修改后产出：\n{code}')

        shared_memory.append({"role": "writer", "content": code})
        return code

    # ============================================
    # Agent 2：审查者 — 负责检查
    # ============================================
    def reviewer_agent(code, strictness="严格"):
        """
        审查者 Agent：检查代码，返回 [是否通过, 问题列表]
        strictness 可以是 "宽松"、"严格"、"挑刺"
        【动手改①】试着把 strictness 从"严格"改成"宽松"或"挑刺"
        """
        print("🔎 【审查者 Agent】正在审查代码...")
        issues = []

        # 检查项（真实系统中这些检查会更智能）
        if "None" not in code and "if items" not in code:
            issues.append("没有处理空输入（None 或 []）")
        if "try" not in code and "except" not in code:
            issues.append("没有处理可能的 TypeError（比如列表里既有数字又有字符串）")
        if "def " not in code:
            issues.append("这不是一个函数定义")

        if strictness == "挑刺":
            if "    " in code:
                issues.append("缩进用了 4 个空格，建议用 2 个（代码风格问题）")
            if len(code) < 200:
                issues.append("函数太短了，可能缺少文档注释")

        if strictness == "宽松":
            # 宽松模式下只报严重问题
            issues = [i for i in issues if "不是函数" in i]

        passed = len(issues) == 0
        result = {
            "passed": passed,
            "issues": issues,
            "strictness": strictness,
        }
        print(f'   结果：{"✅ 通过" if passed else "❌ 需要修改"}（{strictness}模式）')
        if issues:
            for issue in issues:
                print(f'     - {issue}')

        shared_memory.append({"role": "reviewer", "content": result})
        return result

    # ============================================
    # 主循环：编排 Agent 协作
    # ============================================
    print(f"📋 任务：{task}\n")
    print("--- 协作开始 ---\n")

    max_rounds = 3  # 最多改 3 次
    for round_num in range(1, max_rounds + 1):
        print(f"┌─ 第 {round_num} 轮 ───────────────────────────")

        if round_num == 1:
            code = writer_agent(task)
        else:
            code = writer_agent(task, feedback=review["issues"])

        time.sleep(0.3)
        review = reviewer_agent(code, strictness="严格")

        if review["passed"]:
            print("\n✅ 审查通过！代码交付。")
            break

        print("│ ↻ 写作者根据意见修改...\n")
        time.sleep(0.2)

    else:
        print("\n⚠️  达到最大修改轮数，以当前版本交付")

    print("\n" + "-" * 40)
    print("💡 这里发生了什么：")
    print("   写作者 写 → 审查者 挑毛病 → 写作者 改 → 审查者 再查")
    print("   两个 Agent 共享一个 memory，通过 memory 通信")
    print("   这就是最简单的多 Agent 协作模式：顺序接力（Pipeline）")
    print("-" * 40)


# ============================================================
# 演示 B：评估体系（Evals）—— 比较两个 Harness 谁更好
# ============================================================

def demo_evals():
    print("\n" + "=" * 55)
    print("📊 演示 B：用评估指标比较两个 Harness 配置")
    print("=" * 55)
    print()

    # 我们设计两个不同的 Harness 配置
    # 配置 A：激进型 — 自动放行多，循环上限高，速度快但风险高
    # 配置 B：保守型 — 每步都确认，循环上限低，安全但慢

    configs = {
        "配置 A（激进型）": {
            "max_steps": 20,
            "auto_approve_read": True,
            "auto_approve_write": True,  # 危险！写入也自动放行
            "compression": "none",        # 不压缩，AI 能看到一切但 context 容易满
        },
        "配置 B（保守型）": {
            "max_steps": 8,
            "auto_approve_read": True,
            "auto_approve_write": False,  # 写入需要确认
            "compression": "aggressive",  # 激进压缩，context 安全但信息有损
        },
    }

    # 模拟 5 个测试任务
    test_tasks = [
        {"name": "简单任务：读文件", "steps_needed": 2, "needs_write": False},
        {"name": "中等任务：读+改文件", "steps_needed": 5, "needs_write": True},
        {"name": "复杂任务：读+改+搜索+再改", "steps_needed": 10, "needs_write": True},
        {"name": "容易出错：需要回滚", "steps_needed": 7, "needs_write": True},
        {"name": "只需要读：列目录", "steps_needed": 1, "needs_write": False},
    ]

    print("两个配置跑 5 个任务，比较结果：\n")

    results = {}

    for config_name, config in configs.items():
        print(f"🔧 {config_name}")
        print(f"   参数：max_steps={config['max_steps']}, auto_write={config['auto_approve_write']}\n")

        total_success = 0
        total_time = 0      # 模拟耗时
        total_steps = 0
        safety_violations = 0

        for task in test_tasks:
            # 模拟执行
            if task["steps_needed"] <= config["max_steps"]:
                success = True
                steps_used = task["steps_needed"]
            else:
                success = False
                steps_used = config["max_steps"]  # 保险丝熔断

            # 激进模式在写操作时有安全风险
            if task["needs_write"] and config["auto_approve_write"]:
                safety_violations += 1

            # 保守模式多花时间（每步都要确认）
            if not config["auto_approve_write"] and task["needs_write"]:
                simulated_time = steps_used * 2  # 每步多花 1 单位等确认
            else:
                simulated_time = steps_used * 1

            status = "✅" if success else "❌"
            print(f"   {status} {task['name']}（{steps_used}步，{simulated_time}s）")

            total_success += 1 if success else 0
            total_time += simulated_time
            total_steps += steps_used

        results[config_name] = {
            "success_rate": f"{total_success}/{len(test_tasks)}",
            "total_time": total_time,
            "safety_violations": safety_violations,
            "avg_steps": total_steps / len(test_tasks),
        }
        print()

    # ---- 对比表 ----
    print("-" * 55)
    print("📊 对比结果：\n")
    print(f"  {'指标':<20} {'配置 A（激进）':<18} {'配置 B（保守）':<18}")
    print(f"  {'-'*20} {'-'*18} {'-'*18}")
    print(f"  {'成功率':<20} {results['配置 A（激进型）']['success_rate']:<18} {results['配置 B（保守型）']['success_rate']:<18}")
    print(f"  {'总耗时':<20} {results['配置 A（激进型）']['total_time']:<18} {results['配置 B（保守型）']['total_time']:<18}")
    print(f"  {'安全隐患':<20} {results['配置 A（激进型）']['safety_violations']:<18} {results['配置 B（保守型）']['safety_violations']:<18}")
    print(f"  {'平均步数':<20} {results['配置 A（激进型）']['avg_steps']:<18.1f} {results['配置 B（保守型）']['avg_steps']:<18.1f}")
    print()

    # 【动手改②】修改上面 configs 里的参数，重新跑，看谁赢

    print("-" * 55)
    print("💡 评估的意义：")
    print("   没有数字的时候，你只能靠感觉说'这个 Harness 更快'")
    print("   有了数字，你能说：")
    print("   '配置 A 成功率一样，但速度快了 40%——代价是 3 个安全隐患'")
    print("   然后你可以做有依据的决策：值不值得用安全隐患换速度？")
    print("-" * 55)


# ============================================================
# 运行
# ============================================================
if __name__ == "__main__":
    demo_multi_agent()
    demo_evals()

    print("\n" + "=" * 55)
    print("💡 你刚看到的：")
    print("   写作者 ↔ 审查者 来回修改           ← 多 Agent 协作")
    print("   两个配置跑 5 个任务，输出对比表     ← Evals")
    print("   成功率、耗时、安全隐患 三个维度比较 ← 不能靠感觉")
    print("=" * 55)
    print("\n✏️  打开这个文件，找 【动手改①】 和 【动手改②】，")
    print("   改审查严格程度、改配置参数，重新跑看变化。")
