from nonebot import on_command
from nonebot.adapters.onebot.v11 import Bot, MessageEvent, GroupMessageEvent, PrivateMessageEvent
from nonebot.params import CommandArg
from nonebot.permission import SUPERUSER
from nonebot.log import logger
from typing import List, Dict, Optional, Tuple
import re
from datetime import datetime
import time

# 创建命令处理器，指令以 .bb 开头
bb_matcher = on_command("bb", aliases={".bb"}, priority=5, block=True)


# ==================== 数据结构定义 ====================
class ShiftRecord:
    """排班记录类"""

    def __init__(self, user_id: str, day: int, time_slot: str, rate: float, flag: int, submit_time: float):
        self.user_id = user_id
        self.day = day
        self.time_slot = time_slot  # 格式：xx-xx, 如 "08-10"
        self.rate = rate
        self.flag = flag
        self.submit_time = submit_time

    def __repr__(self) -> str:
        return f"用户{self.user_id}: 第{self.day}天 {self.time_slot} 倍率{self.rate}"


# 存储所有排班数据
shift_data: Dict[Tuple[int, str], List[ShiftRecord]] = {}


# ==================== 核心业务函数 (已更新) ====================
def validate_and_parse_timeslot(time_slot: str) -> Optional[str]:
    """
    验证时间段格式是否为 xx-xx，并返回标准化字符串。
    示例: "08-10" -> "08-10", "8-10" -> "08-10"
    """
    pattern = r'^(\d{1,2})-(\d{1,2})$'
    match = re.match(pattern, time_slot)
    if not match:
        return None

    start_hour, end_hour = match.groups()
    # 转换为整数并验证范围
    try:
        start = int(start_hour)
        end = int(end_hour)
        if not (0 <= start <= 23 and 0 <= end <= 23):
            return None
        # 格式化回两位数字符串
        return f"{start:02d}-{end:02d}"
    except ValueError:
        return None


def parse_bb_command(text: str) -> Optional[Tuple[int, str, float, int]]:
    """
    解析 .bb 指令格式
    新格式: .bb 第几天 xx-xx 倍率 标识
    示例: .bb 1 08-10 1.5 0 或 .bb 1 8-10 1.5 0
    """
    # 使用正则表达式匹配指令（适配宽松格式）
    pattern = r'^\s*\.?bb\s+(\d+)\s+(\S+)\s+([\d\.]+)\s+([01])\s*$'
    match = re.match(pattern, text)

    if not match:
        return None

    try:
        day = int(match.group(1))
        raw_time_slot = match.group(2)  # 原始时间段输入
        rate = float(match.group(3))
        flag = int(match.group(4))

        # 验证时间段格式
        time_slot = validate_and_parse_timeslot(raw_time_slot)
        if not time_slot:
            return None  # 时间段格式无效

        # 其他验证
        if day < 1 or day > 31:
            return None
        if flag not in [0, 1]:
            return None

        return (day, time_slot, rate, flag)
    except ValueError:
        return None


def add_shift_record(user_id: str, day: int, time_slot: str, rate: float, flag: int) -> Tuple[bool, str]:
    """添加排班记录到数据集，返回(是否成功, 消息)"""
    key = (day, time_slot)
    record = ShiftRecord(user_id, day, time_slot, rate, flag, time.time())

    if key not in shift_data:
        shift_data[key] = []

    # 检查是否已提交
    for existing in shift_data[key]:
        if existing.user_id == user_id:
            return False, "你已在此时间段提交过，无法重复提交"

    # 添加新记录
    shift_data[key].append(record)
    return True, "提交成功"


def get_top_records(day: int, time_slot: str, top_n: int = 4) -> List[ShiftRecord]:
    """获取指定时间段内倍率排名前N的记录"""
    key = (day, time_slot)

    if key not in shift_data or not shift_data[key]:
        return []

    # 按倍率降序、提交时间升序排序
    sorted_records = sorted(
        shift_data[key],
        key=lambda x: (-x.rate, x.submit_time)
    )

    return sorted_records[:top_n]


# ==================== 消息处理器 (已更新提示) ====================
@bb_matcher.handle()
async def handle_bb_command(bot: Bot, event: MessageEvent):
    """处理 .bb 指令"""
    debug_id = f"[BB-{time.time():.3f}]"
    raw_message = event.get_plaintext().strip()
    user_id = event.get_user_id()

    logger.info(f"{debug_id} 收到指令: {raw_message}")

    # 解析指令
    parsed = parse_bb_command(raw_message)
    if not parsed:
        logger.warning(f"{debug_id} 指令格式错误")
        await bb_matcher.finish(
            "❌ 指令格式错误！\n"
            "📖 正确格式：.bb 第几天 xx-xx 倍率 标识\n"
            "📌 标识只能为 0 或 1\n"
            "🌰 示例：.bb 1 08-10 1.5 0 或 .bb 2 14-16 2.0 1\n"
            "🕐 时间段格式：开始小时-结束小时 (如 08-10, 14-18，支持1-2位数字)"
        )
        return

    day, time_slot, rate, flag = parsed
    logger.debug(f"{debug_id} 解析成功：第{day}天 {time_slot} 倍率{rate}")

    # 添加记录
    success, msg = add_shift_record(user_id, day, time_slot, rate, flag)
    if not success:
        await bb_matcher.finish(f"⚠️ {msg}")
        return

    # 获取当前排名
    top_records = get_top_records(day, time_slot, top_n=4)
    current_rank = next(
        (i for i, r in enumerate(top_records, 1) if r.user_id == user_id),
        None
    )

    # 构造回复
    total_participants = len(shift_data.get((day, time_slot), []))
    reply_lines = [
        f"✅ 排班提交成功！",
        f"📅 第{day}天 {time_slot}",
        f"📊 你的倍率：{rate} (标识：{flag})",
        f"👥 当前该时段总提交人数：{total_participants}"
    ]

    if current_rank:
        reply_lines.append(f"🏅 你当前排名：第 {current_rank} 名")
        if current_rank <= 4:
            reply_lines.append("🎯 恭喜你目前位列前4！")
    elif total_participants > 4:
        reply_lines.append("📈 你目前未进入前4名，请关注后续排名变化")

    # 显示当前前4名（如果存在）
    if top_records:
        reply_lines.append("\n🏆 当前前4名榜单：")
        for i, record in enumerate(top_records[:4], 1):
            medal = ["🥇", "🥈", "🥉", "4️⃣"][i - 1] if i <= 4 else f"{i}."
            reply_lines.append(f"  {medal} 用户{record.user_id} - 倍率：{record.rate}")

    await bb_matcher.finish("\n".join(reply_lines))


# ==================== 查询命令 (已适配新格式) ====================
query_matcher = on_command("查询排班", aliases={"排班查询", "bbquery"}, priority=5)


@query_matcher.handle()
async def handle_query(bot: Bot, event: MessageEvent, args: str = CommandArg()):
    """查询排班情况"""
    arg_text = args.extract_plain_text().strip()

    if not arg_text:
        # 无参数：显示所有有数据的时间段
        if not shift_data:
            await query_matcher.finish("📭 暂无任何排班数据")
            return

        # 按天和时间段排序后显示
        reply = ["📋 所有已提交排班的时间段："]
        sorted_keys = sorted(shift_data.keys(), key=lambda k: (k[0], k[1]))

        current_day = None
        for day, time_slot in sorted_keys:
            records = shift_data[(day, time_slot)]
            if current_day != day:
                reply.append(f"\n第{day}天：")
                current_day = day
            top = get_top_records(day, time_slot)
            top_display = "、".join([f"用户{r.user_id}({r.rate})" for r in top[:2]]) if top else "暂无"
            reply.append(f"  {time_slot}: {len(records)}人提交，领先：{top_display}")

        await query_matcher.finish("\n".join(reply))
        return

    # 有参数：精确查询
    parts = arg_text.split()
    try:
        if len(parts) == 1:
            # 查询某一天所有时间段
            day = int(parts[0])
            day_data = {slot: recs for (d, slot), recs in shift_data.items() if d == day}

            if not day_data:
                await query_matcher.finish(f"📭 第{day}天暂无排班数据")
                return

            reply = [f"📅 第{day}天排班详情："]
            # 按时间段排序
            for time_slot in sorted(day_data.keys()):
                records = day_data[time_slot]
                top = get_top_records(day, time_slot)
                reply.append(f"\n⏰ {time_slot} ({len(records)}人)")
                if top:
                    reply.append("  前4名：")
                    for i, r in enumerate(top[:4], 1):
                        reply.append(f"    {i}. 用户{r.user_id} - 倍率{r.rate} (标识{r.flag})")

            await query_matcher.finish("\n".join(reply))

        elif len(parts) == 2:
            # 查询特定天和时段
            day, raw_time_slot = int(parts[0]), parts[1]
            # 验证并标准化时间段输入
            time_slot = validate_and_parse_timeslot(raw_time_slot)
            if not time_slot:
                await query_matcher.finish(f"❌ 时间段格式错误。请使用 xx-xx 格式，如 08-10")
                return

            key = (day, time_slot)
            if key not in shift_data:
                await query_matcher.finish(f"📭 第{day}天 {time_slot} 暂无排班数据")
                return

            records = shift_data[key]
            top = get_top_records(day, time_slot)

            reply = [
                f"📊 第{day}天 {time_slot} 排班详情",
                f"📝 总提交人数：{len(records)}",
                f"🏆 有效排名前4位："
            ]

            if top:
                for i, record in enumerate(top[:4], 1):
                    medal = ["🥇", "🥈", "🥉", "4️⃣"][i - 1] if i <= 4 else f"{i}."
                    reply.append(f"  {medal} 用户{record.user_id}")
                    reply.append(f"     倍率：{record.rate} | 标识：{record.flag}")
            else:
                reply.append("  （暂无有效排名数据）")

            # 显示所有提交者（可选）
            if len(records) > 4:
                reply.append(f"\n📋 所有提交者（共{len(records)}人）：")
                for i, r in enumerate(sorted(records, key=lambda x: -x.rate)[:10], 1):  # 最多显示10人
                    reply.append(f"  {i:2d}. 用户{r.user_id}: 倍率{r.rate}")
                if len(records) > 10:
                    reply.append(f"  ... 及另外 {len(records) - 10} 人")

            await query_matcher.finish("\n".join(reply))

    except ValueError:
        await query_matcher.finish(
            "❌ 查询格式错误\n💡 格式：/查询排班 [第几天] [xx-xx]\n🌰 示例：/查询排班 1 或 /查询排班 1 08-10")


# ==================== 其他管理命令 (保持不变) ====================
reset_matcher = on_command("重置排班", permission=SUPERUSER, priority=5)


@reset_matcher.handle()
async def handle_reset(bot: Bot, event: MessageEvent):
    """重置所有排班数据"""
    global shift_data
    record_count = sum(len(records) for records in shift_data.values())
    shift_data.clear()
    logger.warning(f"排班数据已由超级用户 {event.get_user_id()} 重置")
    await reset_matcher.finish(f"✅ 已清空排班数据（共{record_count}条记录）")


# ==================== 插件元信息 ====================
from nonebot.plugin import PluginMetadata

__plugin_meta__ = PluginMetadata(
    name="排班管理系统",
    description="基于倍率和时间段（xx-xx格式）的排班管理插件",
    usage="""
    提交排班：
      .bb 第几天 xx-xx 倍率 标识
      示例：.bb 1 08-10 1.5 0
      示例：.bb 2 14-16 2.0 1

    查询排班：
      /查询排班                    - 查看所有排班
      /查询排班 [第几天]           - 查看某天所有时段
      /查询排班 [第几天] [xx-xx]   - 查看具体时段详情

    管理命令（仅超级用户）：
      /重置排班                    - 清空所有数据
    """,
    type="application",
)

logger.success("✅ 排班管理插件（xx-xx时段格式）加载成功！")