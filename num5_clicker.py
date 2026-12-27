# -*- coding: utf-8 -*-
"""
Multi-Key Auto Clicker - 自定义按键 / 组合键连发器
纯标准库实现（Win32 SendInput），无需第三方依赖。
全局热键 F5：开始 / 停止
"""
import ctypes
import ctypes.wintypes as w
import os
import sys
import time
import threading
import json

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
VK_F5 = 0x74
VK_NUMLOCK = 0x90

# 键名 -> (扫描码, 是否扩展键)
KEY_MAP = {
    '1': (0x02, False), '2': (0x03, False), '3': (0x04, False), '4': (0x05, False),
    '5': (0x06, False), '6': (0x07, False), '7': (0x08, False), '8': (0x09, False),
    '9': (0x0A, False), '0': (0x0B, False), '-': (0x0C, False), '=': (0x0D, False),
    'a': (0x1E, False), 'b': (0x30, False), 'c': (0x2E, False), 'd': (0x20, False),
    'e': (0x12, False), 'f': (0x21, False), 'g': (0x22, False), 'h': (0x23, False),
    'i': (0x17, False), 'j': (0x24, False), 'k': (0x25, False), 'l': (0x26, False),
    'm': (0x32, False), 'n': (0x31, False), 'o': (0x18, False), 'p': (0x19, False),
    'q': (0x10, False), 'r': (0x13, False), 's': (0x1F, False), 't': (0x14, False),
    'u': (0x16, False), 'v': (0x2F, False), 'w': (0x11, False), 'x': (0x2D, False),
    'y': (0x15, False), 'z': (0x2C, False),
    'f1': (0x3B, False), 'f2': (0x3C, False), 'f3': (0x3D, False), 'f4': (0x3E, False),
    'f5': (0x3F, False), 'f6': (0x40, False), 'f7': (0x41, False), 'f8': (0x42, False),
    'f9': (0x43, False), 'f10': (0x44, False), 'f11': (0x57, False), 'f12': (0x58, False),
    'numpad0': (0x52, False), 'numpad1': (0x4F, False), 'numpad2': (0x50, False),
    'numpad3': (0x51, False), 'numpad4': (0x4B, False), 'numpad5': (0x4C, False),
    'numpad6': (0x4D, False), 'numpad7': (0x47, False), 'numpad8': (0x48, False),
    'numpad9': (0x49, False), 'numlock': (0x45, False), 'numadd': (0x4E, False),
    'numsub': (0x4A, False), 'nummul': (0x37, False), 'numdot': (0x53, False),
    'numdiv': (0xB5, True), 'numpadenter': (0x1C, True),
    'shift': (0x2A, False), 'leftshift': (0x2A, False), 'rightshift': (0x36, False),
    'ctrl': (0x1D, False), 'leftctrl': (0x1D, False), 'rightctrl': (0x1D, True),
    'alt': (0x38, False), 'leftalt': (0x38, False), 'rightalt': (0x38, True),
    'space': (0x39, False), 'enter': (0x1C, False), 'tab': (0x0F, False),
    'esc': (0x01, False), 'escape': (0x01, False), 'backspace': (0x0E, False),
    'up': (0x48, True), 'down': (0x50, True), 'left': (0x4B, True), 'right': (0x4D, True),
    'insert': (0x52, True), 'delete': (0x53, True), 'del': (0x53, True),
    'home': (0x47, True), 'end': (0x4F, True), 'pageup': (0x49, True), 'pagedown': (0x51, True),
}

ALIASES = {f'小键盘{i}': f'numpad{i}' for i in range(10)}
ALIASES.update({
    '空格': 'space', '回车': 'enter', '方向键上': 'up', '方向键下': 'down',
    '方向键左': 'left', '方向键右': 'right',
})

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, 'clicker_config.json')


class KeyBdInput(ctypes.Structure):
    _fields_ = [
        ("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD),
        ("time", w.DWORD), ("dwExtraInfo", ctypes.POINTER(w.ULONG)),
    ]


class MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", w.LONG), ("dy", w.LONG), ("mouseData", w.DWORD),
        ("dwFlags", w.DWORD), ("time", w.DWORD), ("dwExtraInfo", ctypes.POINTER(w.ULONG)),
    ]


class InputUnion(ctypes.Union):
    _fields_ = [("ki", KeyBdInput), ("mi", MouseInput)]


class Input(ctypes.Structure):
    _fields_ = [("type", w.DWORD), ("union", InputUnion)]


user32.SendInput.argtypes = [w.UINT, ctypes.POINTER(Input), ctypes.c_int]
user32.SendInput.restype = w.UINT


def send_key(scancode, ext=False, is_up=False):
    flags = KEYEVENTF_SCANCODE
    if ext:
        flags |= KEYEVENTF_EXTENDEDKEY
    if is_up:
        flags |= KEYEVENTF_KEYUP
    extra = w.ULONG(0)
    ki = KeyBdInput(0, scancode, flags, 0, ctypes.pointer(extra))
    inp = Input(INPUT_KEYBOARD, InputUnion(ki=ki))
    n = user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))
    return 0 if n == 1 else kernel32.GetLastError()


def normalize_key(k):
    k = k.strip().lower()
    return ALIASES.get(k, k)


def parse_keys(spec):
    """解析按键规则：+ 号内为一组同时按下，逗号分隔为多组依次执行"""
    clean = spec.replace('，', ',').replace('＋', '+').strip()
    if not clean:
        raise ValueError("按键不能为空")
    groups = []
    for part in clean.split(','):
        part = part.strip()
        if not part:
            continue
        names = [normalize_key(x) for x in part.split('+') if x.strip()]
        if not names:
            continue
        scans = []
        for name in names:
            if name == 'f5':
                raise ValueError("F5 已用作全局开始/停止热键，不能设为被连发的按键")
            if name not in KEY_MAP:
                raise ValueError(f"不认识的按键：{name}（请用英文键名或 help 查看说明）")
            scans.append(KEY_MAP[name])
        groups.append((scans, '+'.join(names)))
    if not groups:
        raise ValueError("未识别到有效按键")
    return groups


def execute_groups(groups):
    """执行完整一轮所有按键组，返回错误码（0 为成功）"""
    err = 0
    for scans, _label in groups:
        for scan, ext in scans:
            err = err or send_key(scan, ext, False)
            time.sleep(0.01)
        time.sleep(0.02)
        for scan, ext in reversed(scans):
            err = err or send_key(scan, ext, True)
            time.sleep(0.008)
    return err


def is_numlock_on():
    return bool(user32.GetKeyState(VK_NUMLOCK) & 0x0001)


def safe_write(text):
    try:
        sys.stdout.write(text)
        sys.stdout.flush()
    except Exception:
        pass


def load_config():
    try:
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            cfg = json.load(f)
        keys = cfg.get('keys', 'numpad5')
        interval = float(cfg.get('interval', 0.2))
        groups = parse_keys(keys)
        return groups, max(0.01, min(10.0, interval)), keys
    except Exception:
        return parse_keys('numpad5'), 0.2, 'numpad5'


def save_config():
    try:
        with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump({'keys': state.key_spec, 'interval': state.interval}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.running = False
        self.groups, self.interval, self.key_spec = load_config()
        self.count = 0
        self.err_code = 0
        self.dirty = True

    def render(self, force=False):
        with self.lock:
            if not (self.dirty or force):
                return
            self.dirty = False
            nl = "开" if is_numlock_on() else "关(请按NumLock)"
            status = "【运行中 ▶】" if self.running else "【已停止 ■】"
            err = f" | 发送错误码:{self.err_code}" if self.err_code else ""
            safe_write(
                f"\r\033[K{status} 按键: {self.key_spec} | 间隔: {self.interval:.2f}秒 | 已执行: {self.count}轮 | NumLock: {nl}{err}   "
            )


state = State()


def print_help():
    lines = [
        "\n================ 按键设置说明 ================",
        "在本窗口输入下面任意内容后按【回车】，立即生效并自动保存：",
        "  1) 换单个键：    numpad5  或  小键盘5  或  q  或  numpad1",
        "  2) 同时按组合键（用 + 连接）：",
        "       ctrl+1      -> 按住Ctrl同时按1",
        "       shift+w     -> 按住Shift同时按W",
        "  3) 多个键轮流按（用英文逗号 , 分隔）：",
        "       q,w,e       -> 依次按Q、按W、按E（一轮完成）",
        "  4) 混合组合轮流按：",
        "       shift+1,shift+2  -> 先按Shift+1，再按Shift+2",
        "  5) 只改间隔秒数：输入小数（如 0.5）回车",
        "  6) 查看本说明：输入 help 回车",
        "",
        "  常用键名：a~z、0~9、numpad0~numpad9（或中文 小键盘0~9）、",
        "            f1~f12、space(空格)、enter(回车)、tab、shift、ctrl、alt、",
        "            up/down/left/right（方向键）。",
        "  注意：F5 是开始/停止热键，不能设为被连发的按键。",
        "================================================\n",
    ]
    safe_write("\n".join(lines) + "\n")


def input_listener():
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            text = line.strip()
            if not text:
                continue
            if text.lower() in ('help', '?', '帮助'):
                print_help()
                continue

            # 输入小数或普通多位数当间隔；单字符 0-9 视为按键 0-9
            is_number = text.replace('.', '', 1).isdigit()
            if is_number and not (len(text) == 1 and text.isdigit()):
                val = max(0.01, min(10.0, float(text)))
                with state.lock:
                    state.interval = val
                    state.dirty = True
                save_config()
                safe_write(f"\n[已生效] 间隔改为 {val:.2f} 秒\n")
                continue

            # 其余情况一律按按键规则解析（输入数字单键如 5 也会连按主键盘 5）
            try:
                groups = parse_keys(text)
                with state.lock:
                    state.groups = groups
                    state.key_spec = text
                    state.count = 0
                    state.dirty = True
                save_config()
                safe_write(f"\n[已生效] 连发按键改为：{text}（每 {state.interval:.2f} 秒一轮）\n")
            except ValueError as e:
                safe_write(f"\n[设置失败] {e}\n")
        except Exception:
            break


def main():
    try:
        user32.SetConsoleTitleW("自定义按键连发器 (F5启停)")
    except Exception:
        pass
    os.system("")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    print("=" * 68)
    print("  自定义按键 / 组合键连发器")
    print("  • 全局热键 F5：开始 / 停止")
    print("  • 关闭本窗口即退出程序")
    print("=" * 68)
    print_help()
    state.render(force=True)

    threading.Thread(target=input_listener, daemon=True).start()

    prev_f5 = False
    last_toggle = 0.0
    next_press = 0.0
    last_render = 0.0

    while True:
        now = time.monotonic()

        f5_down = (user32.GetAsyncKeyState(VK_F5) & 0x8000) != 0
        if f5_down and not prev_f5 and (now - last_toggle) > 0.25:
            last_toggle = now
            with state.lock:
                state.running = not state.running
                state.dirty = True
            next_press = now
        prev_f5 = f5_down

        with state.lock:
            running = state.running
            interval = state.interval
            groups = state.groups

        if running and now >= next_press:
            err = execute_groups(groups)
            with state.lock:
                if err:
                    state.err_code = err
                else:
                    state.count += 1
                state.dirty = True
            next_press = now + interval

        if now - last_render >= 0.25:
            state.render()
            last_render = now

        time.sleep(0.005)


if __name__ == "__main__":
    main()
