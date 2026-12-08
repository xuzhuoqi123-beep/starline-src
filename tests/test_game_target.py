"""日服窗口识别与 config 覆盖。

默认只认窗口标题恰好是 AzurPromiliaJP。game_window_title / game_process
任一非空就改用填写值，不再套用这个默认标题。匹配是纯函数；枚举窗口的
Win32 调用在这里用假列表替掉，所以本文件在没有游戏、没有 Windows 时也能跑。
"""
from __future__ import annotations

import json

import pytest

from starline import capture
from starline.config import Config
from starline.gameid import DEFAULT_WINDOW_TITLE, game_target, normalize_process, window_matches


def test_default_target_is_jp_title_only():
    target = game_target()
    assert target.titles == (DEFAULT_WINDOW_TITLE,)
    assert target.titles == ("AzurPromiliaJP",)
    assert target.processes == ()
    assert target.using_default
    assert game_target(None, None) == target
    assert game_target("", "  ") == target
    assert game_target("  ", None) == target


def test_title_match_is_exact():
    target = game_target()
    assert window_matches(None, "AzurPromiliaJP", target)
    assert window_matches("anything.exe", "AzurPromiliaJP", target)
    assert not window_matches("AzurPromilia.exe", "AzurPromilia", target)
    assert not window_matches(None, "azurpromiliajp", target)
    assert not window_matches(None, "AzurPromiliaJP ", target)
    assert not window_matches(None, "xAzurPromiliaJP", target)
    assert not window_matches("AzurPromiliaJP.exe", "", target)


def test_title_override_replaces_default():
    target = game_target("  Custom Title  ")
    assert target.titles == ("Custom Title",)
    assert target.processes == ()
    assert not target.using_default
    assert window_matches(None, "Custom Title", target)
    assert not window_matches(None, "AzurPromiliaJP", target)


def test_process_override_normalizes_and_ignores_default_title():
    assert normalize_process(r"D:\Games\My Game.EXE") == "my game"
    assert normalize_process("C:/bin/Foo.exe") == "foo"
    assert normalize_process('"Game.exe"') == "game"
    assert normalize_process(".exe") == ""
    assert normalize_process(None) == ""

    target = game_target(process="MyGame.EXE")
    assert target.titles == ()
    assert target.processes == ("mygame",)
    assert window_matches(r"C:\Game\MyGame.exe", "", target)
    assert window_matches("MYGAME", "not the title", target)
    assert not window_matches("other.exe", "AzurPromiliaJP", target)


def test_both_overrides_match_either_signal():
    target = game_target("AzurPromiliaJP", r"C:\jp\Client.exe")
    assert window_matches(None, "AzurPromiliaJP", target)
    assert window_matches("client.exe", "launcher", target)
    assert not window_matches("launcher.exe", "launcher", target)


def test_find_window_default_uses_exact_title_and_skips_process(monkeypatch):
    monkeypatch.setattr(capture, "list_visible_hwnds", lambda: [11, 22, 33])
    titles = {11: "Notepad", 22: "AzurPromiliaJP", 33: "AzurPromiliaJP"}
    monkeypatch.setattr(capture, "window_title", lambda hwnd: titles[hwnd])

    def boom(_hwnd):
        raise AssertionError("标题已经对上，不应再查进程映像")

    monkeypatch.setattr(capture, "process_basename", boom)
    assert capture.find_window() == 22


def test_find_window_process_override_does_not_read_title(monkeypatch):
    monkeypatch.setattr(capture, "list_visible_hwnds", lambda: [1, 2])

    def boom(_hwnd):
        raise AssertionError("只配了进程名，不应读标题")

    monkeypatch.setattr(capture, "window_title", boom)
    exes = {1: r"C:\Windows\notepad.exe", 2: r"D:\jp\Client.EXE"}
    monkeypatch.setattr(capture, "process_basename", lambda hwnd: exes[hwnd])
    assert capture.find_window(game_target(process="client.exe")) == 2


def test_find_window_title_miss_then_process(monkeypatch):
    monkeypatch.setattr(capture, "list_visible_hwnds", lambda: [1, 2])
    monkeypatch.setattr(capture, "window_title", lambda hwnd: {1: "other", 2: "other"}[hwnd])
    queried = []

    def exe(hwnd):
        queried.append(hwnd)
        return {1: "nope.exe", 2: "client.exe"}[hwnd]

    monkeypatch.setattr(capture, "process_basename", exe)
    found = capture.find_window(game_target("AzurPromiliaJP", "Client.exe"))
    assert found == 2
    assert queried == [1, 2]


def test_find_window_empty_when_nothing_visible(monkeypatch):
    monkeypatch.setattr(capture, "list_visible_hwnds", lambda: [])
    assert capture.find_window() is None


def test_list_visible_hwnds_skips_hidden(monkeypatch):
    class User32:
        def IsWindowVisible(self, hwnd):
            return hwnd == 2

        def EnumWindows(self, proc, _data):
            for hwnd in (1, 2, 3):
                if not proc(hwnd, 0):
                    break
            return 1

    monkeypatch.setattr(capture, "_user32", User32())
    assert capture.list_visible_hwnds() == [2]


def test_same_process_requires_a_real_pid(monkeypatch):
    monkeypatch.setattr(capture, "window_pid", lambda hwnd: {1: 9, 2: 9, 3: 4, 0: 0}[hwnd])
    assert capture.same_process(1, 2)
    assert not capture.same_process(1, 3)
    assert not capture.same_process(1, 0)


def test_foreground_matches_title_without_process(monkeypatch):
    monkeypatch.setattr(capture, "foreground_window", lambda: 7)
    monkeypatch.setattr(capture, "window_title", lambda hwnd: "AzurPromiliaJP" if hwnd == 7 else "")

    def boom(_hwnd):
        raise AssertionError("默认前台判断不应查 exe")

    monkeypatch.setattr(capture, "process_basename", boom)
    assert capture.foreground_matches()
    monkeypatch.setattr(capture, "window_title", lambda _hwnd: "Other")
    assert not capture.foreground_matches()


def test_config_roundtrip_and_blank_means_default(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr("starline.config.CONFIG_PATH", path)

    cfg = Config()
    cfg.game_window_title = "Custom"
    cfg.game_process = r"D:\jp\Client.exe"
    cfg.region = "fls"
    cfg.save()
    loaded = Config().load()
    assert loaded.game_window_title == "Custom"
    assert loaded.game_process == r"D:\jp\Client.exe"
    assert loaded.region == "fls"
    assert game_target(loaded.game_window_title, loaded.game_process).processes == ("client",)

    path.write_text(json.dumps({"region": "xysg", "game_window_title": None,
                                 "unknown": 1}), "utf-8")
    legacy = Config().load()
    assert legacy.region == "xysg"
    assert legacy.game_window_title == ""
    assert legacy.game_process == ""
    assert game_target(legacy.game_window_title, legacy.game_process).using_default


def test_refresh_window_passes_configured_target(monkeypatch):
    try:
        from starline import app as app_mod
    except (AttributeError, OSError) as exc:
        pytest.skip("导航进程导入依赖 Win32：%s" % exc)

    seen = {}

    def fake(target=None):
        seen["target"] = target
        return 5

    monkeypatch.setattr(app_mod, "find_window", fake)
    monkeypatch.setattr(app_mod, "client_rect", lambda _hwnd: (10, 20, 110, 220))

    shim = type("Shim", (), {})()
    shim._hwnd = 0
    shim._client = None
    shim._win_at = 0.0
    shim.cfg = type("Cfg", (), {"game_window_title": "Custom", "game_process": "Client.exe"})()
    shim._refresh_window = app_mod.App._refresh_window.__get__(shim)
    assert shim._refresh_window() is True
    assert shim._hwnd == 5
    assert seen["target"] == game_target("Custom", "Client.exe")
