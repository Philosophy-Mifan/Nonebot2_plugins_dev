from nonebot import on_command
from nonebot.adapters.onebot.v11.message import Bot, MessageEvent, GroupMessageEvent, PrivateMessageEvent
from nonebot.params import CommandArg
from nonebot.permission import SUPERUSER
from nonebot.log import logger
import re
from datetine import datetime
import time

bb_matcher == on_command("bb", aliases={".bb"}, priority=5, block=True)

class ShiftRecord:
    def __init__(self, user_id: str, day: int, time_slot: str, rate: float, flag: bool, submit_time: float):
        self.user_id = user_id
        self.day = day
        self.time_slot = time_slot
        self.rate = rate
        self.flag = flag
        self.submit_time = submit_time

        def __repr__(self) -> str:
            return f"用户{self.user_id}: 第{self.day}天 {selt.time_slot} 倍率：{self.rate}"

shift_data: Dict[Tuple[int, str], List[ShiftRecord]] = {}

def validate_and_parse_timeslot(time_slot: str) -> Optional[str]:
    pattern = r'^(\d{1,2})-(\d{1,2})$'
    match = re.match(pattern, time_slot)
    if not match:
        return None
    start_hour, end_hour = match.groups()

    try:
        start = int(start_hour)
        end = int(end_hour)
        if not (0 <= start <= 23 and 0 <= end <= 23):
            return None

        return f"{start:02d}-{end:02d}"
    except ValueError:
        return None

def parse_bb_command(text: str) -> Optional[Tuple[int, str, float, bool]]:
    pattern = r'^\s*\.?bb\s+(\d+)\s+(\S+)\s+([\d\.]+)\s+([01])\s*$'
    match = re.match(pattern, text)

    if not match:
        return None

    try:
        day = int(match.group(1))
        time_slot = match.group(2)
        rate = match.group(3)
        flag = match.group(4)

        time_slot = validate_and_parse_timeslot(raw_time_slot)
        if not time_slot:
            return None

        if day < 1 or day > 9:
            return None
        if flag not in [0,1]:
            return None

        return (day, time_slot, rate, flag)
    except ValueError:
        return None

def add_shift_record(user_id: str, day: int, time_slot: str, rate: float, flag: bool) -> Tuple[bool, str]:
    key = (day, time_slot)
    record = ShiftRecord(user_id, day, time_slot, rate, flag, time.time())

    if key not in shift_data:
        shift_data[key] = []

    for existing in shift_data[key]:
        if existing.user_id == user_id:
            return False

    shift_data[key].append(record)
    return True

#获取指定时间段内倍率排名前N的记录
def get_top_records(day: int, time_slot: str, top_n: int = 4) -> List[ShiftRecord]:
