"""Conversation state and small reply/follow-up helpers (no vehicle data is stored here)."""
import re
from dataclasses import dataclass, field

MENU = ("I can help with range and energy use, battery temperature or health, driver-assist events, fault codes, "
        "tires, the 12 V system, or an overall check. What would you like to know?")
MAX_REASKS = 2

YES = re.compile(r"^(y|yes|yeah|yep|yup|sure|correct|right|exactly|that one|ok|okay)\b")
NO = re.compile(r"^(n|no|nope|nah|not really|wrong)\b")
ORDINALS = [(re.compile(r"\b(1|1st|first|former|one)\b"), 0), (re.compile(r"\b(2|2nd|second|latter|two)\b"), 1),
            (re.compile(r"\b(3|3rd|third|three)\b"), 2), (re.compile(r"\b(4|4th|fourth|four)\b"), 3)]
FOLLOWUP_START = re.compile(r"^(and|also|then|what about|how about|and what about|same for|how was)\b")
WHY = re.compile(r"^(why|why is that|why did that happen|how come|explain|explain that|more detail|more details|"
                 r"tell me more|what caused (that|it)|what's the reason)\W*$")


@dataclass
class Session:
    pending: dict | None = None          # clarification waiting for a reply
    clarifications: int = 0               # consecutive clarifications asked
    last: dict | None = None              # last successfully answered frame/result
    turns: int = 0
    history: list = field(default_factory=list)
