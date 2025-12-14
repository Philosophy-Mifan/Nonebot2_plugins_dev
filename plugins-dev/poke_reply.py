from nonebot import on_notice
from nonebot.adapters.onebot.v11 import Bot, PokeNotifyEvent, MessageSegment
from nonebot.log import logger
import time
import random

poke_matcher = on_notice(priority=10, block=False)


@poke_matcher.handle()
async def handle_poke(bot: Bot, event: PokeNotifyEvent):
    start_time = time.time()
    debug_id = f"[POKE-{start_time:.3f}]"
    logger.debug(f"{debug_id} 🔔 戳一戳事件触发")

    # 1. 核心判断：只有机器人自己被戳才响应
    if event.target_id != event.self_id:
        logger.debug(f"{debug_id} ⏭️ 被戳的不是我，忽略")
        return

    logger.info(f"{debug_id} 👤 我被戳了！戳人者: {event.user_id}")

    # 2. 【关键修复】定义 is_group 变量
    # 获取 group_id，如果不存在或为0，则为私聊
    group_id = getattr(event, 'group_id', 0)
    is_group = bool(group_id)  # 只有当 group_id 是有效非零数值时，才是真群聊
    logger.debug(f"{debug_id} 🏷️ 获取到的 group_id: {group_id} -> 判定为群聊: {is_group}")

    reply_msg = None  # 初始化回复，使用 None 更清晰

    if is_group:
        # --- 群聊场景 ---
        logger.info(f"{debug_id} 🏠 场景: 群聊 (群号: {group_id})")

        # 尝试获取群名片
        sender_name = str(event.user_id)  # 默认使用QQ号
        try:
            member_info = await bot.get_group_member_info(group_id=group_id, user_id=event.user_id)
            sender_name = member_info.get('card') or member_info.get('nickname', sender_name)
            logger.debug(f"{debug_id} 📇 成功获取群名片: {sender_name}")
        except Exception as e:
            logger.warning(f"{debug_id} ⚠️ 获取群名片失败，将使用QQ号: {e}")

        # 使用 MessageSegment 构建回复列表
        group_replies = [
            MessageSegment.at(event.user_id) + f" 别戳我嘛，{sender_name}～",
            MessageSegment.at(event.user_id) + " 戳我干嘛呀～",
            MessageSegment.at(event.user_id) + " (抓住你的手) 戳回去！"
        ]
        reply_msg = random.choice(group_replies)

    else:
        # --- 私聊场景 ---
        logger.info(f"{debug_id} 💬 场景: 私聊")
        private_replies = [
            "戳我干嘛呀～",
            "哎呀，被你发现了！",
            "戳回去！(￣ε(#￣)☆╰╮o(￣皿￣///)",
            "我在呢！别戳啦～"
        ]
        reply_msg = random.choice(private_replies)  # 这里是普通字符串

    # 3. 发送回复
    if reply_msg:  # 此时 reply_msg 必定有值
        logger.info(f"{debug_id} 💬 准备回复: {reply_msg}")
        try:
            await poke_matcher.send(reply_msg)
            logger.success(f"{debug_id} ✅ 回复发送成功！")
        except Exception as e:
            logger.error(f"{debug_id} ❌ 回复发送失败: {e}")
    else:
        # 安全兜底，理论上不会执行到这里
        logger.error(f"{debug_id} 🚨 严重: 回复内容为空！")

    # 性能日志
    elapsed = (time.time() - start_time) * 1000
    logger.debug(f"{debug_id} ⏱️ 处理耗时: {elapsed:.2f}ms")