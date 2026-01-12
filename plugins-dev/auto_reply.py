import random
from doctest import debug

from nonebot import on_message
from nonebot.adapters.onebot.v11 import Bot, MessageEvent, GroupMessageEvent, PrivateMessageEvent, PokeNotifyEvent
from nonebot.log import logger
import time

# 创建一个消息事件响应器，优先级设为10（数字越小优先级越高），不阻塞其他插件
reply_test = on_message(priority=10, block=False)


@reply_test.handle()
async def handle_reply(bot: Bot, event: MessageEvent):
    # 1. 打印基础调试信息，确认插件被触发
    logger.debug(f"🔄 [插件触发] 收到消息事件，正在处理...")

    # 获取消息的纯文本内容
    user_msg = event.get_plaintext().strip()
    user_id = event.get_user_id()

    # 2. 打印收到的具体内容
    logger.info(f"📩 [收到消息] 来自用户 {user_id} 的内容: 「{user_msg}」")

    # 3. 根据消息内容决定是否回复
    reply_text = None
    if user_msg in ["你好", "在吗", "hello", "hi"]:
        reply_text = "你好！我是mifan机器人，很高兴为你服务！"
    elif user_msg in ["今天天气", "天气怎么样"]:
        reply_text = "今天是个晴朗的好天气！"
    elif user_msg in ["米饭是天才！"]:
        reply_text = "米饭是天才！"
    elif user_msg in ["米饭是笨蛋！", "笨蛋", "米饭是笨蛋", "笨蛋！"]:
        reply_text = "你才是笨蛋！"
    elif user_msg in ["早上好","早安"]:
        reply_text = "早上好master！祝你有元气满满的一天哦~~"
    elif user_msg in ["中午好", "午安"]:
        reply_text = "中午好~ 现在在吃饭了嘛？mifan也想吃一口呢~"
    elif user_msg in ["下午好"]:
        reply_text = "mifan温馨提示您，不要忘记摸鱼哦，休息的时候要多喝水！"
    elif user_msg in ["晚上好"]:
        reply_text = "晚上好~终于结束了忙碌的一天，辛苦啦！"
    elif user_msg in ["晚安","睡觉"]:
        reply_text = "好梦！记得起来跟我说早安哦~"
    elif user_msg in ["今天吃什么","中午吃什么","晚上吃什么","宵夜吃什么"]:
        food_responses=[
            random.choice(["米线","饺子","炒菜","疯狂星期四","烧烤","🍚"])
        ]
        reply_text = random.choice(food_responses)
    # 你可以在这里无限扩展你的关键词和回复...

    # 4. 如果判断需要回复，则执行发送
    if reply_text:
        try:
            logger.info(f"💬 [准备回复] 将发送内容: 「{reply_text}」")
            # 关键：调用 send 方法进行回复
            await reply_test.send(reply_text)
            logger.success(f"✅ [回复成功] 消息已发送。")
        except Exception as e:
            logger.error(f"❌ [回复失败] 发送消息时出现异常: {e}")
    else:
        logger.debug(f"⏭️ [未触发回复] 消息内容未匹配任何关键词，已忽略。")


