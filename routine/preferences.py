"""Presentation preferences only. No profile or simulation dependencies at runtime."""

import json, os
from pathlib import Path
from .content import ACTIONS
from .world import KINDS
from .storage import atomic

TOOLS = ACTIONS + ("imagination",)


class Preferences:
    def __init__(self, root=None):
        self.path = (
            root or Path(os.getenv("LOCALAPPDATA", Path.home())) / "RoutineDemo" / "v03"
        ) / "ui_preferences.json"
        self.slots = KINDS
        self.mode = "compact"
        self.display = 0
        self.warning = ""
        self.future = False
        try:
            obj = json.loads(self.path.read_text("utf8"))
            v = obj["schema_version"]
            if type(v) != int or v != 1:
                self.future = True
                self.warning = "偏好版本不兼容，使用默认值并保留原文件"
                return
            keys = obj["quick_slots"]
            mode = obj["inspector_mode"]
            if (
                not isinstance(keys, list)
                or len(keys) != 5
                or len(set(keys)) != 5
                or not set(keys) <= set(TOOLS)
                or mode not in ("compact", "detail")
            ):
                raise ValueError
            self.slots, self.mode = tuple(keys), mode
            if type(obj.get("display")) is int and obj["display"] in range(4):self.display=obj["display"]
        except FileNotFoundError:
            pass
        except (ValueError, KeyError, TypeError, OSError):
            self.warning = "无法读取偏好，已恢复默认显示"

    def save(self, slots=None, mode=None, display=None):
        new = (slots or self.slots, mode or self.mode)
        if display is not None:self.display=display
        elif new == (self.slots, self.mode):
            return
        self.slots, self.mode = new
        if self.future:
            return
        try:
            atomic(
                self.path,
                json.dumps(
                    dict(
                        schema_version=1,
                        quick_slots=self.slots,
                        inspector_mode=self.mode,display=self.display,
                    )
                ).encode(),
            )
            self.warning = ""
        except OSError:
            self.warning = "偏好写入失败，仅本次有效"

    def replace(self, i, k, eligible):
        if not 0 <= i < 5 or k not in eligible or k not in TOOLS:
            raise ValueError
        slots = list(self.slots)
        if k in slots:
            slots[slots.index(k)] = slots[i]
        slots[i] = k
        self.save(tuple(slots))
