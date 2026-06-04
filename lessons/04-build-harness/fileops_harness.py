"""
🏗️ 文件系统自动化 Harness — 真实 LLM 驱动版
================================================
一个能用自然语言操作文件系统的 AI Agent。
用 Claude API 驱动，约 200 行，每一块都有解释。

跟 my_harness.py 的区别：
  模拟版：ai_decide() 是硬编码的 if/else（没有真的 AI）
  真实版：ai_decide() → 替换成 Claude API 调用（AI 真的在思考）

运行方式：
  1. 复制 .env.example 为 .env，填入你的 API key
  2. python fileops_harness.py
  3. 输入一个文件操作任务，看 AI 怎么一步步完成

安全设计：
  - 所有文件操作限制在工作目录内（防止 ../ 逃逸）
  - 三级权限系统：读→自动放行，写→确认，删→双重确认
  - 删除的文件记录到回收日志，可以手动恢复
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime

# 让 Windows 终端正常显示 emoji 和中文
sys.stdout.reconfigure(encoding="utf-8")

# ---------- 加载 API key ----------
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv 没装也不影响，用环境变量即可

API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
if not API_KEY:
    API_KEY = input("🔑 请输入你的 Anthropic API key (sk-ant-...): ").strip()

from anthropic import Anthropic
client = Anthropic(api_key=API_KEY)

# ============================================================
# 配置
# ============================================================
# 工作目录：AI 的所有文件操作都限制在这个目录内
WORKSPACE = Path(os.getenv("WORKSPACE_DIR", os.getcwd())).resolve()
# 操作日志：记录所有修改操作，特别是删除操作（方便恢复）
OP_LOG = WORKSPACE / ".fileops_log.txt"
# 最大步数：防止 AI 无限循环
MAX_STEPS = int(os.getenv("MAX_STEPS", "15"))

# ============================================================
# 区块 1：系统提示词（System Prompt）
# ============================================================
# 这就是"AI 的行为指南"。它告诉 Claude：
#   - 你是谁（文件系统助手）
#   - 你能做什么（读、写、搜、删）
#   - 你应该怎么做事（先探索再操作、一次一步）
#   - 什么不能做（不要猜测、不要跳步）
SYSTEM_PROMPT = f"""你是一个文件系统自动化助手。你的工作目录是：{WORKSPACE}

## 你的能力
你可以使用以下工具来操作文件系统：
- read_file: 读取文件内容
- write_file: 创建或覆盖文件
- list_directory: 列出目录内容
- search_files: 按名称或内容搜索文件
- delete_file: 删除文件（需要用户额外确认）
- get_file_info: 获取文件的大小、修改时间等详细信息

## 行为准则
1. **先看再动**：操作前先用 list_directory 或 search_files 了解当前状态
2. **一次一步**：每次只调一个工具，观察结果后再决定下一步
3. **验证结果**：修改后读一下文件确认内容正确
4. **诚实报告**：操作成功就说成功，失败就说失败，不要编造
5. **路径规范**：所有路径都基于工作目录 {WORKSPACE}

## 当你完成任务后
直接说"任务完成"，并简要总结你做了什么。不要继续调用工具。
我收到你的最终回复后，会结束循环。"""

# ============================================================
# 区块 2：工具箱 — 6 个文件操作工具
# ============================================================
# 每个工具有两部分：
#   1. Claude 格式的定义（告诉 AI 这个工具叫什么、参数是什么）
#   2. Python 实现函数（真正执行操作）
#
# 这两部分是独立的——改实现不影响 AI 的理解，反过来也一样。

# --- 2a. Claude 工具定义（发给 API 的 JSON Schema） ---
TOOL_DEFINITIONS = [
    {
        "name": "read_file",
        "description": "读取指定文件的内容。返回文件的全部文本内容（最多 2000 字符）。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "文件路径。可以是相对于工作目录的路径，也可以是绝对路径。",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "将内容写入文件。如果文件不存在则创建，如果已存在则覆盖。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "要写入的文件路径。",
                },
                "content": {
                    "type": "string",
                    "description": "要写入文件的内容。",
                },
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "list_directory",
        "description": "列出指定目录下的所有文件和子目录。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "目录路径。默认为工作目录根路径。",
                    "default": ".",
                }
            },
            "required": [],
        },
    },
    {
        "name": "search_files",
        "description": "在工作目录中搜索文件。可以按文件名模式匹配，也可以按文件内容搜索。",
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "文件名匹配模式，支持通配符。例如：'*.py' 搜索所有 Python 文件，'test*' 搜索以 test 开头的文件。",
                },
                "content_pattern": {
                    "type": "string",
                    "description": "在文件内容中搜索的文本。留空则只按文件名搜索。",
                },
                "directory": {
                    "type": "string",
                    "description": "搜索的起始目录。默认为工作目录根。",
                    "default": ".",
                },
            },
            "required": [],
        },
    },
    {
        "name": "delete_file",
        "description": "删除指定的文件。⚠️ 此操作不可逆——文件内容会先记录到回收日志。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "要删除的文件路径。",
                }
            },
            "required": ["path"],
        },
    },
    {
        "name": "get_file_info",
        "description": "获取文件的详细信息：大小、修改时间、类型等。",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "文件路径。",
                }
            },
            "required": ["path"],
        },
    },
]

# --- 2b. 风险等级映射 ---
# 每个工具对应一个风险等级，权限系统会根据风险等级决定要不要用户确认
TOOL_RISK = {
    "read_file":      "low",
    "list_directory": "low",
    "search_files":   "low",
    "get_file_info":  "low",
    "write_file":     "medium",
    "delete_file":    "high",
}

# --- 2c. 安全：路径校验 ---
def safe_path(user_path: str) -> Path:
    """
    将用户给的路径解析为安全的工作目录内路径。
    这是整个 Harness 的安全基石——防止 AI 读到工作目录外的文件。

    策略：
    1. 如果路径是绝对路径，先 resolve（解析符号链接和 ..）
    2. 检查解析后的路径是否在工作目录内
    3. 不在 → 拒绝访问
    4. 在 → 返回安全的 Path 对象
    """
    p = Path(user_path)
    if not p.is_absolute():
        p = WORKSPACE / p

    resolved = p.resolve()

    # 检查是否在 WORKSPACE 内
    try:
        resolved.relative_to(WORKSPACE)
    except ValueError:
        raise PermissionError(
            f"🚫 路径越界！AI 试图访问工作目录外的文件：{user_path}\n"
            f"   解析后路径：{resolved}\n"
            f"   工作目录：{WORKSPACE}\n"
            f"   此操作已被自动拦截。"
        )

    return resolved


# --- 2d. 工具实现函数 ---
def tool_read_file(path: str) -> str:
    """读取文件内容"""
    target = safe_path(path)
    if not target.exists():
        return f"❌ 文件不存在：{path}"
    if not target.is_file():
        return f"❌ 路径不是文件：{path}"
    content = target.read_text(encoding="utf-8")
    if len(content) > 2000:
        content = content[:2000] + f"\n\n[... 文件共 {len(content)} 字符，此处仅显示前 2000 字符]"
    return content

def tool_write_file(path: str, content: str) -> str:
    """写入文件"""
    target = safe_path(path)
    is_new = not target.exists()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    # 记录操作日志
    log_operation("WRITE", target, f"新建={is_new}, 大小={len(content)}字符")
    action = "✅ 已创建" if is_new else "✅ 已覆盖"
    return f"{action} {target.name}（{len(content)} 字符）\n完整路径：{target}"

def tool_list_directory(path: str = ".") -> str:
    """列出目录内容"""
    target = safe_path(path) if path and path != "." else WORKSPACE
    if not target.exists():
        return f"❌ 目录不存在：{path}"
    if not target.is_dir():
        return f"❌ 路径不是目录：{path}"

    items = []
    try:
        for item in sorted(target.iterdir()):
            prefix = "📁" if item.is_dir() else "📄"
            try:
                size = item.stat().st_size
                mtime = datetime.fromtimestamp(item.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            except OSError:
                size, mtime = 0, "???"
            items.append(f"  {prefix} {item.name}  ({size:,} bytes, {mtime})")
    except PermissionError:
        return f"❌ 没有权限读取目录：{path}"

    if not items:
        return f"📂 {path} 是空目录"

    rel = target.relative_to(WORKSPACE) if target != WORKSPACE else Path(".")
    return f"📂 {rel} 包含 {len(items)} 个项目：\n" + "\n".join(items)

def tool_search_files(pattern: str = None, content_pattern: str = None, directory: str = ".") -> str:
    """搜索文件"""
    base = safe_path(directory) if directory and directory != "." else WORKSPACE
    if not base.exists():
        return f"❌ 目录不存在：{directory}"

    results = []
    # 如果没给 pattern，默认搜索所有文件
    glob_pattern = pattern if pattern else "**/*"

    for item in base.rglob(glob_pattern):
        if item.is_file():
            # 跳过隐藏文件和操作日志
            if item.name.startswith(".") or item.name == ".fileops_log.txt":
                continue
            try:
                item.relative_to(WORKSPACE)
            except ValueError:
                continue

            # 如果指定了内容搜索
            if content_pattern:
                try:
                    content = item.read_text(encoding="utf-8")
                    if content_pattern.lower() in content.lower():
                        # 找到匹配行
                        lines = content.split("\n")
                        matches = [f"    L{i+1}: {line.strip()[:100]}" for i, line in enumerate(lines)
                                   if content_pattern.lower() in line.lower()]
                        results.append(f"  📄 {item.relative_to(WORKSPACE)} — 匹配 {len(matches)} 行：")
                        results.extend(matches[:5])  # 最多显示 5 行
                        if len(matches) > 5:
                            results.append(f"    ... 还有 {len(matches) - 5} 行匹配")
                except (UnicodeDecodeError, PermissionError):
                    pass  # 跳过无法读取的文件
            else:
                results.append(f"  📄 {item.relative_to(WORKSPACE)}")

    if not results:
        desc = f'文件名匹配 "{pattern}"' if pattern else "所有文件"
        if content_pattern:
            desc += f' 且内容包含 "{content_pattern}"'
        return f"🔍 没有找到 {desc}"

    return f"🔍 找到 {len(results)} 个结果：\n" + "\n".join(results[:50])

def tool_delete_file(path: str) -> str:
    """删除文件（记录到回收日志以便恢复）"""
    target = safe_path(path)
    if not target.exists():
        return f"❌ 文件不存在：{path}"
    if not target.is_file():
        return f"❌ 路径不是文件：{path}"

    # 记录到回收日志
    try:
        content = target.read_text(encoding="utf-8")
        log_operation("DELETE", target, f"内容长度={len(content)}字符\n内容：\n{content}\n--- 回收记录结束 ---")
    except UnicodeDecodeError:
        log_operation("DELETE", target, "二进制文件，内容未记录")

    target.unlink()
    return f"🗑️  已删除 {target.name}（回收记录已保存到 {OP_LOG.name}，可以从那里恢复内容）"

def tool_get_file_info(path: str) -> str:
    """获取文件信息"""
    target = safe_path(path)
    if not target.exists():
        return f"❌ 文件不存在：{path}"

    stat = target.stat()
    info = {
        "路径": str(target.relative_to(WORKSPACE)),
        "类型": "目录" if target.is_dir() else "文件",
        "大小": f"{stat.st_size:,} bytes",
        "修改时间": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        "创建时间": datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M:%S"),
    }
    return "\n".join(f"  {k}: {v}" for k, v in info.items())


# 工具执行函数映射表
TOOL_RUNNERS = {
    "read_file":      lambda args: tool_read_file(**args),
    "write_file":     lambda args: tool_write_file(**args),
    "list_directory": lambda args: tool_list_directory(**args),
    "search_files":   lambda args: tool_search_files(**args),
    "delete_file":    lambda args: tool_delete_file(**args),
    "get_file_info":  lambda args: tool_get_file_info(**args),
}


def log_operation(op_type: str, path: Path, detail: str = ""):
    """记录操作到日志文件"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entry = f"[{timestamp}] {op_type} | {path} | {detail}\n"
    with open(OP_LOG, "a", encoding="utf-8") as f:
        f.write(entry)


# ============================================================
# 区块 3：权限系统
# ============================================================
def check_permission(tool_name: str, tool_args: dict) -> bool:
    """
    根据工具的风险等级，决定是否需要用户确认。
    返回 True = 允许执行，False = 拒绝。

    三级模型：
      🟢 low    → 自动放行（读操作）
      🟡 medium → 单次确认（写操作）
      🔴 high   → 双重确认（删除操作）
    """
    risk = TOOL_RISK.get(tool_name, "low")

    if risk == "low":
        return True

    elif risk == "medium":
        print(f"\n  ⚠️  AI 想执行 [{tool_name}]")
        for k, v in tool_args.items():
            val = str(v)[:80]
            print(f"      {k}: {val}")
        answer = input("  → 允许吗？(y/n，直接回车=y): ").strip().lower()
        return answer in ("", "y", "yes")

    elif risk == "high":
        print(f"\n  🚨 【高风险】AI 想执行 [{tool_name}]")
        for k, v in tool_args.items():
            print(f"      {k}: {v}")
        a1 = input("  → 你确定要执行吗？这个操作不可逆 (yes/n): ").strip().lower()
        if a1 != "yes":
            return False
        a2 = input("  → 第二次确认：真的确定？(yes/n): ").strip().lower()
        return a2 == "yes"

    return False


# ============================================================
# 区块 4：上下文管理
# ============================================================
def estimate_tokens(messages: list) -> int:
    """
    粗略估算消息的 token 数。
    中文约 1 字符 ≈ 1 token，英文约 4 字符 ≈ 1 token。
    这里用折中方案：字符数 / 3。
    """
    total_chars = sum(len(str(m)) for m in messages)
    return total_chars // 3


def compress_messages(messages: list, max_tokens: int = 80000) -> list:
    """
    当消息历史太长时，压缩早期内容。
    策略：保留 system prompt + 最近的消息，中间部分用摘要替代。

    不会修改原 messages，返回新的列表。
    """
    if estimate_tokens(messages) < max_tokens:
        return messages

    # 保留前 2 条（system + 第一条用户消息）和最近 15 条
    head = messages[:2]
    tail = messages[-15:]
    omitted = len(messages) - 17

    if omitted > 0:
        summary = {
            "role": "user",
            "content": f"[上下文压缩：中间 {omitted} 条消息已省略。"
                       f"之前 AI 正在进行文件操作任务，最近的对话历史保留在下方。"
                       f"请基于保留的信息继续。]"
        }
        return head + [summary] + tail

    return head + tail


# ============================================================
# 区块 5：Agent 循环（核心）
# ============================================================
def run_harness():
    """主函数：把一切串起来，启动 Agent 循环"""
    print("=" * 55)
    print("🏗️  文件系统自动化 Harness（真实 AI 驱动）")
    print("=" * 55)
    print(f"📂 工作目录：{WORKSPACE}")
    print(f"🔧 可用工具：{', '.join(TOOL_RUNNERS.keys())}")
    print(f"🛡️  安全边界：所有操作限制在工作目录内")
    print(f"📝 操作日志：{OP_LOG}")
    print()

    # --- 获取任务 ---
    task = input("📋 给我一个文件操作任务：\n   ").strip()
    if not task:
        task = "看一下当前目录的结构，然后创建一个 readme_test.txt 文件，写上'这是 AI 创建的测试文件'"
        print(f"   （使用默认任务）\n")
    print()

    # --- 初始化消息历史 ---
    # 消息历史是 Claude API 的"记忆"——每轮都把历史发过去
    messages = [
        {"role": "user", "content": task}
    ]

    # --- 主循环 ---
    print("--- Agent 循环开始 ---\n")

    for step in range(1, MAX_STEPS + 1):
        print(f"┌─ 第 {step} 轮 ───────────────────────────")

        # 0. 上下文管理：如果消息太多就压缩
        messages = compress_messages(messages)

        # 1. 调用 Claude API（"思考"阶段）
        print("│ 🧠 思考中...")
        try:
            response = client.messages.create(
                model="claude-sonnet-4-6",  # 速度快、成本低，适合文件操作
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=messages,
                tools=TOOL_DEFINITIONS,
            )
        except Exception as e:
            print(f"│ ❌ API 调用失败：{e}")
            print("│ 💡 请检查：1) API key 是否正确 2) 网络是否正常 3) 账户是否有余额")
            break

        # 2. 解析 Claude 的响应
        # Claude 的响应里有 content blocks（文本块 + 工具调用块）
        text_parts = []
        tool_calls = []

        for block in response.content:
            if block.type == "text":
                text_parts.append(block.text)
            elif block.type == "tool_use":
                tool_calls.append(block)

        # 显示 AI 的文字思考
        if text_parts:
            full_text = " ".join(text_parts)
            print(f"│ 💬 {full_text[:200]}")

        # 3. 检查 stop_reason
        #   "end_turn" → AI 说完话了，任务完成
        #   "tool_use" → AI 想用工具，需要执行后继续
        if response.stop_reason == "end_turn":
            print("│ 🎯 任务完成！")
            print("└──────────────────────────────────")
            # 把 AI 的最终回复加入历史
            messages.append({"role": "assistant", "content": response.content})
            break

        if not tool_calls:
            print("│ ⚠️  AI 没有调用工具，但也没有说完成。继续下一轮...")
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": "请继续。如果你完成了任务，直接告诉我。"})
            print("└──────────────────────────────────")
            continue

        # 4. 处理工具调用
        # Claude 可能一次返回多个 tool_use block
        tool_results = []

        for tool_call in tool_calls:
            tool_name = tool_call.name
            tool_args = tool_call.input
            tool_id = tool_call.id

            print(f"│ 🔧 AI 想调用 [{tool_name}]")
            for k, v in tool_args.items():
                print(f"│    {k}: {str(v)[:100]}")

            # 4a. 权限检查
            if not check_permission(tool_name, tool_args):
                result_text = f"❌ 用户拒绝了此操作"
                print(f"│ {result_text}")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_id,
                    "content": result_text,
                })
                continue

            # 4b. 执行工具
            try:
                runner = TOOL_RUNNERS[tool_name]
                result_text = runner(tool_args)
                print(f"│ 👁️  结果：{result_text[:200]}")
            except PermissionError as e:
                result_text = str(e)
                print(f"│ 🚫 {result_text}")
            except Exception as e:
                result_text = f"❌ 执行出错：{e}"
                print(f"│ ❌ {result_text}")

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_id,
                "content": result_text[:3000],  # 限制结果长度，避免撑爆 context
            })

        # 5. 把本轮对话加入消息历史
        #    格式：assistant 消息（包含 tool_use blocks）
        #         + user 消息（包含 tool_result blocks）
        #    这让 Claude 知道"你调了工具，这是结果"
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

        # 6. 死循环检测：如果连续 3 轮调同一个工具，可能是卡住了
        recent_tools = []
        for msg in messages[-6:]:
            if msg["role"] == "assistant" and isinstance(msg["content"], list):
                for block in msg["content"]:
                    if hasattr(block, "type") and block.type == "tool_use":
                        recent_tools.append(block.name)
        if len(recent_tools) >= 3 and len(set(recent_tools[-3:])) == 1:
            print("│ ⚠️  检测到连续调用同一工具，可能陷入循环。")
            print("│    下一轮 AI 会收到提醒。")
            messages.append({
                "role": "user",
                "content": '提醒：你已经连续多次调用同一个工具。请检查是否陷入了循环。如果任务已完成，请说「任务完成」。'
            })

        print("└──────────────────────────────────")
        time.sleep(0.3)  # 小延迟，让输出可读

    else:
        # for 循环正常结束（没被 break）→ 达到最大步数
        print(f"\n⚠️  达到最大步数限制（{MAX_STEPS}），Agent 循环终止。")

    # ==========================================
    # 循环结束，输出统计
    # ==========================================
    print(f"\n--- Agent 循环结束（共 {step} 轮）---")
    total_tokens = estimate_tokens(messages)
    print(f"📊 最终消息历史 token 估算：~{total_tokens:,}")
    print(f"📊 消息条数：{len(messages)}")

    if OP_LOG.exists():
        log_content = OP_LOG.read_text(encoding="utf-8")
        if log_content.strip():
            print(f"📝 本次操作日志（{OP_LOG}）：")
            for line in log_content.strip().split("\n"):
                print(f"   {line[:120]}")

    print("\n" + "=" * 55)
    print("🏁 Harness 运行完毕")
    print("=" * 55)
    print("\n💡 这就是你第一个真正 AI 驱动的 Harness。")
    print("   每一行代码都做了标注——它们不是魔法，是有明确职责的模块。")
    print("   试试这些修改来加深理解：")
    print("   1. 给 TOOL_DEFINITIONS 加一个新工具（比如 rename_file）")
    print("   2. 改 SYSTEM_PROMPT，看 AI 行为怎么变")
    print("   3. 把 check_permission 的 medium 改成自动放行，看会发生什么")
    print("   4. 替换成 Opus 模型（改 model 参数），看思考质量变化")


# ============================================================
# 启动
# ============================================================
if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("⚡ 提示：设置环境变量可以免去每次输入 API key")
    print("   Windows: set ANTHROPIC_API_KEY=sk-ant-xxx")
    print("   Mac/Linux: export ANTHROPIC_API_KEY=sk-ant-xxx")
    print("   或者复制 .env.example 为 .env 并填入 key")
    print("=" * 55 + "\n")
    run_harness()
