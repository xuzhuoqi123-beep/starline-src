"""游戏窗口身份：默认认日服标题，配置可以改成别的标题或 exe 名。

只描述「怎样算是游戏窗口」。真正的枚举在 capture.py，并且只读标题和进程映像名。
"""
from __future__ import annotations

from dataclasses import dataclass

# 日服客户端任务栏缩略图上的窗口标题。exe 名未确认，默认不按进程名匹配。
DEFAULT_WINDOW_TITLE = "AzurPromiliaJP"


@dataclass(frozen=True)
class GameTarget:
    """要找的窗口。titles 是精确标题；processes 是不含路径、不含 .exe 的小写文件名。"""

    titles: tuple[str, ...] = ()
    processes: tuple[str, ...] = ()

    @property
    def using_default(self) -> bool:
        return self.titles == (DEFAULT_WINDOW_TITLE,) and not self.processes


def normalize_process(name: str | None) -> str:
    """exe 名：去掉路径和 .exe，转小写。空串表示「没有进程条件」。"""
    text = str(name or "").strip().strip('"')
    if not text:
        return ""
    text = text.replace("/", "\\").rsplit("\\", 1)[-1].strip()
    if text.lower().endswith(".exe"):
        text = text[:-4].strip()
    return text.lower()


def game_target(window_title: str | None = None, process: str | None = None) -> GameTarget:
    """由配置得到匹配目标。

    两个都空：只匹配标题恰好是 ``AzurPromiliaJP`` 的窗口。
    任一非空：改用填写的标题和/或进程名，不再套用默认标题。
    两个都填时，标题或进程名对上一个即可。
    """
    title = str(window_title or "").strip()
    proc = normalize_process(process)
    if title or proc:
        return GameTarget(
            titles=(title,) if title else (),
            processes=(proc,) if proc else (),
        )
    return GameTarget(titles=(DEFAULT_WINDOW_TITLE,))


def window_matches(exe: str | None, title: str, target: GameTarget) -> bool:
    """可见窗口的映像名和标题是否落在 target 里。标题区分大小写，进程名不区分。"""
    if target.titles and title in target.titles:
        return True
    if target.processes and normalize_process(exe) in target.processes:
        return True
    return False
