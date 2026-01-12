import nonebot
from nonebot import get_driver, logger  # 添加logger导入
from nonebot.adapters.onebot.v11 import MessageEvent, MessageSegment
from nonebot.rule import to_me
from nonebot.plugin import on_message
from nonebot.params import CommandArg
import httpx
import json
from typing import Optional

# 获取配置
config = get_driver().config

# 创建事件响应器：当被@或称呼时触发
chat = on_message(rule=to_me(), priority=10)


@chat.handle()
async def handle_chat(event: MessageEvent):
    # 记录日志：收到消息
    user_id = event.user_id
    user_msg = event.get_plaintext().strip()

    logger.info(f"收到用户 {user_id} 的AI对话请求: {user_msg[:50]}{'...' if len(user_msg) > 50 else ''}")

    if not user_msg:
        logger.warning(f"用户 {user_id} 的消息为空或仅包含空白字符")
        await chat.finish()

    # 检查API密钥配置
    if not hasattr(config, 'deepseek_api_key') or not config.deepseek_api_key:
        logger.error("未找到DEEPSEEK_API_KEY配置，请在.env文件中设置")
        await chat.finish(MessageSegment.text("机器人AI服务未配置，请联系管理员"))
        return

    # 准备请求AI API
    api_key = config.deepseek_api_key
    api_url = "https://api.deepseek.com/v1/chat/completions"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }

    data = {
        "model": getattr(config, 'deepseek_model', 'deepseek-chat'),  # 支持自定义模型
        "messages": [{"role": "user", "content": user_msg}],
        "stream": False,
        "max_tokens": getattr(config, 'max_tokens', 2048),  # 可选配置
        "temperature": getattr(config, 'temperature', 0.7),  # 可选配置
    }

    logger.debug(f"准备请求DeepSeek API，模型: {data['model']}, 消息长度: {len(user_msg)}")

    # 异步发送请求
    start_time = nonebot.get_driver().config.bot_start_time if hasattr(nonebot.get_driver().config,
                                                                       'bot_start_time') else None
    request_timeout = getattr(config, 'api_timeout', 30.0)

    try:
        async with httpx.AsyncClient(timeout=request_timeout) as client:
            logger.info(f"开始向DeepSeek API发送请求 (超时: {request_timeout}s)")

            resp = await client.post(api_url, headers=headers, json=data)
            resp.raise_for_status()  # 检查HTTP错误

            result = resp.json()

            # 记录API调用统计信息
            usage = result.get("usage", {})
            logger.info(
                f"DeepSeek API调用成功 - "
                f"请求tokens: {usage.get('prompt_tokens', 'N/A')}, "
                f"回复tokens: {usage.get('completion_tokens', 'N/A')}, "
                f"总tokens: {usage.get('total_tokens', 'N/A')}"
            )

            # 提取AI回复
            ai_reply = result["choices"][0]["message"]["content"].strip()

            # 记录回复摘要
            logger.info(f"AI回复用户 {user_id}: {ai_reply[:100]}{'...' if len(ai_reply) > 100 else ''}")

    except httpx.TimeoutException:
        logger.error(f"DeepSeek API请求超时 (timeout={request_timeout}s)")
        ai_reply = "抱歉，AI服务响应超时，请稍后再试。"

    except httpx.RequestError as e:
        logger.error(f"DeepSeek API请求失败: {str(e)}")
        ai_reply = f"AI服务请求失败: {str(e)}"

    except httpx.HTTPStatusError as e:
        logger.error(f"DeepSeek API返回HTTP错误: {e.response.status_code} - {e.response.text[:200]}")

        # 根据HTTP状态码提供更友好的错误信息
        if e.response.status_code == 401:
            ai_reply = "AI服务认证失败，请检查API密钥配置。"
        elif e.response.status_code == 429:
            ai_reply = "AI服务请求过于频繁，请稍后再试。"
        elif e.response.status_code == 503:
            ai_reply = "AI服务暂时不可用，请稍后再试。"
        else:
            ai_reply = f"AI服务错误 (HTTP {e.response.status_code})"

    except (KeyError, json.JSONDecodeError) as e:
        logger.error(
            f"解析DeepSeek API响应时出错: {str(e)}，响应内容: {resp.text[:200] if 'resp' in locals() else 'N/A'}")
        ai_reply = "解析AI回复时出现错误。"

    except Exception as e:
        logger.error(f"处理AI对话时发生未预期错误: {str(e)}", exc_info=True)
        ai_reply = "AI服务处理出现未知错误。"

    # 发送AI回复给用户
    await chat.finish(MessageSegment.text(ai_reply))