#!/usr/bin/env python3
import curses
import math
import random
import time


PALETTE = " .,:;irsXA253hMHGS#9B&@"
STAR_CHARS = ".,*+xX$#"
MATRIX_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789@#$%^&*()[]{}<>?/\\|"


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def safe_addstr(stdscr, y, x, s, attr=0):
    h, w = stdscr.getmaxyx()
    if y < 0 or y >= h or x >= w:
        return
    if x < 0:
        s = s[-x:]
        x = 0
    if not s:
        return
    s = s[: max(0, w - x)]
    if not s:
        return
    try:
        stdscr.addstr(y, x, s, attr)
    except curses.error:
        pass


def safe_addch(stdscr, y, x, ch, attr=0):
    h, w = stdscr.getmaxyx()
    if 0 <= y < h and 0 <= x < w:
        try:
            stdscr.addch(y, x, ch, attr)
        except curses.error:
            pass


def init_colors():
    curses.start_color()
    curses.use_default_colors()
    if not curses.has_colors():
        return 1

    base_colors = [
        curses.COLOR_BLUE,
        curses.COLOR_CYAN,
        curses.COLOR_GREEN,
        curses.COLOR_YELLOW,
        curses.COLOR_MAGENTA,
        curses.COLOR_RED,
        curses.COLOR_WHITE,
    ]

    for i, c in enumerate(base_colors, start=1):
        try:
            curses.init_pair(i, c, -1)
        except curses.error:
            pass

    return len(base_colors)


def color_attr(level, color_count):
    if color_count <= 1:
        return curses.A_NORMAL

    idx = 1 + int(level * (color_count - 1))
    idx = clamp(idx, 1, color_count)
    attr = curses.color_pair(idx)

    if level > 0.85:
        attr |= curses.A_BOLD
    return attr


def shade_char(v):
    idx = int(clamp(v, 0.0, 0.9999) * len(PALETTE))
    idx = clamp(idx, 0, len(PALETTE) - 1)
    return PALETTE[idx]


class Starfield:
    def __init__(self):
        self.stars = []
        self.last_size = None

    def reset(self, w, h, count=180):
        self.last_size = (w, h)
        self.stars = []
        for _ in range(count):
            self.stars.append(self.new_star(w, h))

    def new_star(self, w, h):
        return {
            "x": random.uniform(-w / 2, w / 2),
            "y": random.uniform(-h / 2, h / 2),
            "z": random.uniform(0.2, max(1.0, w / 2)),
            "vz": random.uniform(0.35, 1.3),
        }

    def draw(self, stdscr, t, speed, color_count):
        h, w = stdscr.getmaxyx()
        if self.last_size != (w, h) or not self.stars:
            self.reset(w, h, count=max(80, (w * h) // 80))

        cx = w // 2
        cy = h // 2
        depth = max(10.0, w / 1.7)

        for s in self.stars:
            s["z"] -= s["vz"] * speed
            if s["z"] <= 0.5:
                ns = self.new_star(w, h)
                s.update(ns)

            px = int(cx + (s["x"] / s["z"]) * depth)
            py = int(cy + (s["y"] / s["z"]) * depth)

            if px < 0 or px >= w or py < 0 or py >= h:
                ns = self.new_star(w, h)
                s.update(ns)
                continue

            intensity = 1.0 - (s["z"] / max(1.0, w / 2))
            intensity = clamp(intensity, 0.0, 1.0)
            ch = STAR_CHARS[clamp(int(intensity * len(STAR_CHARS)), 0, len(STAR_CHARS) - 1)]
            safe_addch(stdscr, py, px, ch, color_attr(intensity, color_count))


class MatrixRain:
    def __init__(self):
        self.columns = []
        self.last_size = None

    def reset(self, w, h):
        self.last_size = (w, h)
        self.columns = []
        for x in range(w):
            self.columns.append({
                "head": random.randint(-h, h),
                "length": random.randint(4, max(6, h // 2)),
                "speed": random.uniform(0.3, 1.4),
                "frac": 0.0,
            })

    def draw(self, stdscr, t, speed, color_count):
        h, w = stdscr.getmaxyx()
        if self.last_size != (w, h) or not self.columns:
            self.reset(w, h)

        for x in range(w):
            col = self.columns[x]
            col["frac"] += col["speed"] * speed * 0.45
            while col["frac"] >= 1.0:
                col["head"] += 1
                col["frac"] -= 1.0

            if col["head"] - col["length"] > h:
                col["head"] = random.randint(-h // 2, 0)
                col["length"] = random.randint(4, max(6, h // 2))
                col["speed"] = random.uniform(0.3, 1.4)

            for y in range(h):
                d = col["head"] - y
                if 0 <= d < col["length"]:
                    tail_level = 1.0 - (d / max(1, col["length"]))
                    ch = random.choice(MATRIX_CHARS)
                    attr = color_attr(tail_level, color_count)
                    if d == 0:
                        attr = curses.A_BOLD | curses.color_pair(min(color_count, 7))
                        ch = random.choice("01@#")
                    safe_addch(stdscr, y, x, ch, attr)


class Plasma:
    def draw(self, stdscr, t, speed, color_count):
        h, w = stdscr.getmaxyx()
        sx = 0.11
        sy = 0.19
        for y in range(h - 1):
            yy = y - h / 2
            for x in range(w):
                xx = x - w / 2
                v = (
                    math.sin(xx * sx + t * 1.2 * speed)
                    + math.sin((yy * sy) - t * 1.5 * speed)
                    + math.sin((xx + yy) * 0.07 + t * 0.8 * speed)
                    + math.sin(math.sqrt(xx * xx + yy * yy) * 0.12 - t * 1.8 * speed)
                )
                n = (v + 4.0) / 8.0
                ch = shade_char(n)
                safe_addch(stdscr, y, x, ch, color_attr(n, color_count))


class WaveField:
    def draw(self, stdscr, t, speed, color_count):
        h, w = stdscr.getmaxyx()
        for y in range(h - 1):
            yf = y / max(1, h - 1)
            for x in range(w):
                xf = x / max(1, w - 1)

                v = (
                    math.sin((xf * 10.0) + t * 2.0 * speed)
                    + 0.7 * math.cos((yf * 13.0) - t * 1.6 * speed)
                    + 0.5 * math.sin((xf * 7.0 + yf * 9.0) + t * 2.7 * speed)
                )

                n = (v + 2.2) / 4.4
                n = clamp(n, 0.0, 1.0)

                if n > 0.83:
                    ch = "@"
                elif n > 0.68:
                    ch = "#"
                elif n > 0.52:
                    ch = "*"
                elif n > 0.36:
                    ch = "~"
                elif n > 0.22:
                    ch = "-"
                else:
                    ch = " "
                safe_addch(stdscr, y, x, ch, color_attr(n, color_count))


def draw_hud(stdscr, mode_name, fps, speed):
    h, w = stdscr.getmaxyx()
    hud = f"[1]Plasma [2]Matrix [3]Starfield [4]Wave  [+/-]Speed  [q]Quit   Mode:{mode_name}   FPS:{fps:5.1f}   Speed:{speed:0.2f}"
    safe_addstr(stdscr, h - 1, 0, hud[:w - 1], curses.A_REVERSE)


def main(stdscr):
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.keypad(True)
    stdscr.timeout(0)

    color_count = init_colors()

    plasma = Plasma()
    matrix = MatrixRain()
    starfield = Starfield()
    wavefield = WaveField()

    modes = [
        ("Plasma", plasma),
        ("Matrix", matrix),
        ("Starfield", starfield),
        ("Wave", wavefield),
    ]
    mode_idx = 0
    speed = 1.0

    last = time.perf_counter()
    fps = 0.0
    frame_counter = 0
    fps_timer = last

    while True:
        now = time.perf_counter()
        dt = now - last
        last = now
        t = now

        key = stdscr.getch()
        if key != -1:
            if key in (ord("q"), ord("Q")):
                break
            elif key == ord("1"):
                mode_idx = 0
            elif key == ord("2"):
                mode_idx = 1
            elif key == ord("3"):
                mode_idx = 2
            elif key == ord("4"):
                mode_idx = 3
            elif key in (ord("+"), ord("=")):
                speed = min(4.0, speed + 0.1)
            elif key in (ord("-"), ord("_")):
                speed = max(0.1, speed - 0.1)

        stdscr.erase()
        mode_name, renderer = modes[mode_idx]
        renderer.draw(stdscr, t, speed, color_count)

        frame_counter += 1
        if now - fps_timer >= 0.5:
            fps = frame_counter / (now - fps_timer)
            frame_counter = 0
            fps_timer = now

        draw_hud(stdscr, mode_name, fps, speed)
        stdscr.refresh()

        target_fps = 30.0
        sleep_time = max(0.0, (1.0 / target_fps) - (time.perf_counter() - now))
        time.sleep(sleep_time)


if __name__ == "__main__":
    curses.wrapper(main)
