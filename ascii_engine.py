#!/usr/bin/env python3
import curses
import math
import random
import time
from dataclasses import dataclass


PALETTE_CHARS = " .,:;irsXA253hMHGS#9B&@"
MATRIX_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789@#$%^&*()[]{}<>?/\\|"
STAR_CHARS = " .:+*xX#$@"
FIRE_CHARS = " .,:;irsXA253hMHGS#9B&@"
SPECTRUM_CHARS = " ▁▂▃▄▅▆▇█"


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def safe_addch(stdscr, y, x, ch, attr=0):
    h, w = stdscr.getmaxyx()
    if 0 <= y < h and 0 <= x < w:
        try:
            stdscr.addch(y, x, ch, attr)
        except curses.error:
            pass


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


def line_points(x0, y0, x1, y1):
    points = []
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    x, y = x0, y0
    while True:
        points.append((x, y))
        if x == x1 and y == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x += sx
        if e2 <= dx:
            err += dx
            y += sy
    return points


class PaletteManager:
    def __init__(self):
        self.base_pairs = {}
        self.palettes = []
        self.palette_names = []
        self.active = 0
        self.auto_cycle = False
        self._last_auto = time.perf_counter()

    def init(self):
        curses.start_color()
        curses.use_default_colors()

        color_defs = [
            ("blue", curses.COLOR_BLUE),
            ("cyan", curses.COLOR_CYAN),
            ("green", curses.COLOR_GREEN),
            ("yellow", curses.COLOR_YELLOW),
            ("magenta", curses.COLOR_MAGENTA),
            ("red", curses.COLOR_RED),
            ("white", curses.COLOR_WHITE),
        ]

        for i, (name, c) in enumerate(color_defs, start=1):
            try:
                curses.init_pair(i, c, -1)
            except curses.error:
                pass
            self.base_pairs[name] = i

        b = self.base_pairs
        self.palettes = [
            ("Neon",   [b["blue"], b["cyan"], b["green"], b["yellow"], b["white"]]),
            ("Aurora", [b["magenta"], b["blue"], b["cyan"], b["green"], b["white"]]),
            ("Ember",  [b["red"], b["yellow"], b["magenta"], b["white"], b["white"]]),
            ("Ocean",  [b["blue"], b["cyan"], b["blue"], b["white"], b["white"]]),
            ("Mono",   [b["white"], b["white"], b["white"], b["white"], b["white"]]),
        ]
        self.palette_names = [name for name, _ in self.palettes]

    def maybe_cycle(self):
        if not self.auto_cycle:
            return
        now = time.perf_counter()
        if now - self._last_auto > 2.5:
            self.active = (self.active + 1) % len(self.palettes)
            self._last_auto = now

    def next_palette(self):
        self.active = (self.active + 1) % len(self.palettes)
        self._last_auto = time.perf_counter()

    def current_name(self):
        return self.palettes[self.active][0]

    def attr(self, level, bold_high=True):
        _, pal = self.palettes[self.active]
        level = clamp(level, 0.0, 1.0)
        idx = int(level * (len(pal) - 1))
        idx = clamp(idx, 0, len(pal) - 1)
        attr = curses.color_pair(pal[idx])
        if bold_high and level > 0.78:
            attr |= curses.A_BOLD
        return attr

    def special(self, name, bold=False):
        pair = self.base_pairs.get(name, self.base_pairs.get("white", 1))
        attr = curses.color_pair(pair)
        if bold:
            attr |= curses.A_BOLD
        return attr


class PlasmaMode:
    name = "Plasma"

    def draw(self, stdscr, engine, dt):
        h, w = stdscr.getmaxyx()
        t = engine.t * engine.speed
        for y in range(h - 1):
            yy = y - h / 2
            for x in range(w):
                xx = x - w / 2
                v = (
                    math.sin(xx * 0.11 + t * 1.8)
                    + math.sin(yy * 0.19 - t * 1.5)
                    + math.sin((xx + yy) * 0.06 + t * 1.1)
                    + math.sin(math.sqrt(xx * xx + yy * yy) * 0.13 - t * 2.0)
                )
                n = (v + 4.0) / 8.0
                idx = int(clamp(n, 0.0, 0.999) * len(PALETTE_CHARS))
                ch = PALETTE_CHARS[clamp(idx, 0, len(PALETTE_CHARS) - 1)]
                safe_addch(stdscr, y, x, ch, engine.palette.attr(n))


class MatrixMode:
    name = "Matrix Rain"

    def __init__(self):
        self.cols = []
        self.last_size = None

    def reset(self, w, h):
        self.last_size = (w, h)
        self.cols = []
        for _ in range(w):
            self.cols.append({
                "head": random.randint(-h, h),
                "length": random.randint(5, max(7, h // 2)),
                "speed": random.uniform(10, 35),
                "frac": 0.0,
            })

    def draw(self, stdscr, engine, dt):
        h, w = stdscr.getmaxyx()
        if self.last_size != (w, h) or not self.cols:
            self.reset(w, h)

        for x in range(w):
            c = self.cols[x]
            c["frac"] += c["speed"] * dt * engine.speed
            while c["frac"] >= 1.0:
                c["head"] += 1
                c["frac"] -= 1.0

            if c["head"] - c["length"] > h:
                c["head"] = random.randint(-h // 2, 0)
                c["length"] = random.randint(5, max(7, h // 2))
                c["speed"] = random.uniform(10, 35)

            for y in range(h - 1):
                d = c["head"] - y
                if 0 <= d < c["length"]:
                    tail = 1.0 - (d / max(1, c["length"]))
                    ch = random.choice(MATRIX_CHARS)
                    attr = engine.palette.special("green", bold=tail > 0.7)
                    if engine.palette.current_name() != "Mono":
                        attr = engine.palette.attr(tail)
                    if d == 0:
                        ch = random.choice("01@#")
                        attr = engine.palette.special("white", bold=True)
                    safe_addch(stdscr, y, x, ch, attr)


class StarfieldMode:
    name = "Starfield"

    def __init__(self):
        self.stars = []
        self.last_size = None

    def reset(self, w, h):
        count = max(80, (w * h) // 70)
        self.last_size = (w, h)
        self.stars = []
        for _ in range(count):
            self.stars.append(self.new_star(w, h))

    def new_star(self, w, h):
        return {
            "x": random.uniform(-w / 2, w / 2),
            "y": random.uniform(-h / 2, h / 2),
            "z": random.uniform(1.0, max(8.0, w * 0.7)),
            "vz": random.uniform(10.0, 55.0),
        }

    def draw(self, stdscr, engine, dt):
        h, w = stdscr.getmaxyx()
        if self.last_size != (w, h) or not self.stars:
            self.reset(w, h)

        cx, cy = w // 2, (h - 1) // 2
        depth = max(12.0, w * 0.8)

        for s in self.stars:
            s["z"] -= s["vz"] * dt * engine.speed
            if s["z"] <= 0.7:
                s.update(self.new_star(w, h))

            px = int(cx + (s["x"] / s["z"]) * depth)
            py = int(cy + (s["y"] / s["z"]) * depth)
            if not (0 <= px < w and 0 <= py < h - 1):
                s.update(self.new_star(w, h))
                continue

            intensity = 1.0 - s["z"] / max(1.0, w * 0.7)
            intensity = clamp(intensity, 0.0, 1.0)
            idx = int(intensity * (len(STAR_CHARS) - 1))
            ch = STAR_CHARS[clamp(idx, 0, len(STAR_CHARS) - 1)]
            safe_addch(stdscr, py, px, ch, engine.palette.attr(intensity))


@dataclass
class Boid:
    x: float
    y: float
    vx: float
    vy: float


class BoidsMode:
    name = "Boids"

    def __init__(self):
        self.boids = []
        self.last_size = None

    def reset(self, w, h):
        self.last_size = (w, h)
        count = clamp((w * h) // 180, 18, 80)
        self.boids = []
        for _ in range(count):
            x = random.uniform(0, max(1, w - 1))
            y = random.uniform(0, max(1, h - 2))
            angle = random.uniform(0, math.tau)
            speed = random.uniform(7, 18)
            self.boids.append(Boid(x, y, math.cos(angle) * speed, math.sin(angle) * speed))

    def draw(self, stdscr, engine, dt):
        h, w = stdscr.getmaxyx()
        hh = h - 1
        if self.last_size != (w, h) or not self.boids:
            self.reset(w, h)

        neighbor_r = 8.0
        sep_r = 2.0
        max_speed = 20.0 * engine.speed
        min_speed = 5.0
        align_w = 0.6
        coh_w = 0.3
        sep_w = 1.0

        new_vels = []
        for i, b in enumerate(self.boids):
            count = 0
            avg_vx = avg_vy = 0.0
            center_x = center_y = 0.0
            sep_x = sep_y = 0.0

            for j, o in enumerate(self.boids):
                if i == j:
                    continue
                dx = o.x - b.x
                dy = o.y - b.y
                d2 = dx * dx + dy * dy
                if d2 < neighbor_r * neighbor_r:
                    count += 1
                    avg_vx += o.vx
                    avg_vy += o.vy
                    center_x += o.x
                    center_y += o.y
                    if d2 < sep_r * sep_r and d2 > 1e-6:
                        inv = 1.0 / math.sqrt(d2)
                        sep_x -= dx * inv
                        sep_y -= dy * inv

            vx, vy = b.vx, b.vy
            if count > 0:
                avg_vx /= count
                avg_vy /= count
                center_x /= count
                center_y /= count
                vx += (avg_vx - vx) * align_w * dt
                vy += (avg_vy - vy) * align_w * dt
                vx += (center_x - b.x) * coh_w * dt
                vy += (center_y - b.y) * coh_w * dt
                vx += sep_x * sep_w * dt * 8.0
                vy += sep_y * sep_w * dt * 8.0

            margin = 3
            turn = 18.0 * dt
            if b.x < margin:
                vx += turn
            elif b.x > w - 1 - margin:
                vx -= turn
            if b.y < margin:
                vy += turn
            elif b.y > hh - 1 - margin:
                vy -= turn

            speed = math.hypot(vx, vy)
            if speed > max_speed:
                scale = max_speed / speed
                vx *= scale
                vy *= scale
            elif speed < min_speed:
                ang = math.atan2(vy, vx)
                vx = math.cos(ang) * min_speed
                vy = math.sin(ang) * min_speed

            new_vels.append((vx, vy))

        for b, (vx, vy) in zip(self.boids, new_vels):
            b.vx, b.vy = vx, vy
            b.x += vx * dt
            b.y += vy * dt

            if b.x < 0:
                b.x = 0
                b.vx = abs(b.vx)
            elif b.x > w - 1:
                b.x = w - 1
                b.vx = -abs(b.vx)
            if b.y < 0:
                b.y = 0
                b.vy = abs(b.vy)
            elif b.y > hh - 1:
                b.y = hh - 1
                b.vy = -abs(b.vy)

        for b in self.boids:
            x, y = int(b.x), int(b.y)
            ang = math.atan2(b.vy, b.vx)
            if -0.5 <= ang < 0.5:
                ch = ">"
            elif 0.5 <= ang < 1.9:
                ch = "v"
            elif -1.9 <= ang < -0.5:
                ch = "^"
            else:
                ch = "<"
            speed_n = clamp(math.hypot(b.vx, b.vy) / max_speed, 0.1, 1.0)
            safe_addch(stdscr, y, x, ch, engine.palette.attr(speed_n))


class CubeMode:
    name = "Wireframe Cube"

    def __init__(self):
        self.vertices = [
            (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
            (-1, -1,  1), (1, -1,  1), (1, 1,  1), (-1, 1,  1),
        ]
        self.edges = [
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
            (0, 4), (1, 5), (2, 6), (3, 7),
        ]

    def rotate(self, x, y, z, ax, ay, az):
        cy, sy = math.cos(ay), math.sin(ay)
        x, z = x * cy + z * sy, -x * sy + z * cy
        cx, sx = math.cos(ax), math.sin(ax)
        y, z = y * cx - z * sx, y * sx + z * cx
        cz, sz = math.cos(az), math.sin(az)
        x, y = x * cz - y * sz, x * sz + y * cz
        return x, y, z

    def draw(self, stdscr, engine, dt):
        h, w = stdscr.getmaxyx()
        hh = h - 1
        cx, cy = w // 2, hh // 2
        scale = min(w, hh) * 0.22

        ax = engine.t * 0.9 * engine.speed
        ay = engine.t * 0.7 * engine.speed
        az = engine.t * 0.5 * engine.speed

        pts = []
        depths = []
        for v in self.vertices:
            x, y, z = self.rotate(*v, ax, ay, az)
            z += 4.0
            sx = int(cx + (x / z) * scale * 4.0)
            sy = int(cy + (y / z) * scale * 2.0)
            pts.append((sx, sy))
            depths.append(z)

        for a, b in self.edges:
            x0, y0 = pts[a]
            x1, y1 = pts[b]
            z = (depths[a] + depths[b]) / 2.0
            intensity = 1.0 - (z - 3.0) / 2.5
            intensity = clamp(intensity, 0.15, 1.0)
            for px, py in line_points(x0, y0, x1, y1):
                ch = "#" if intensity > 0.72 else "*" if intensity > 0.45 else "."
                safe_addch(stdscr, py, px, ch, engine.palette.attr(intensity))

        for (x, y), z in zip(pts, depths):
            intensity = clamp(1.0 - (z - 3.0) / 2.5, 0.2, 1.0)
            safe_addch(stdscr, y, x, "@", engine.palette.attr(intensity))


class FireMode:
    name = "Fire"

    def __init__(self):
        self.buf = []
        self.w = 0
        self.h = 0

    def reset(self, w, h):
        self.w = w
        self.h = max(2, h - 1)
        self.buf = [[0 for _ in range(w)] for _ in range(self.h)]

    def draw(self, stdscr, engine, dt):
        h, w = stdscr.getmaxyx()
        if self.w != w or self.h != max(2, h - 1) or not self.buf:
            self.reset(w, h)

        base = self.h - 1
        for x in range(w):
            self.buf[base][x] = random.randint(12, 35)

        for y in range(self.h - 1):
            for x in range(w):
                below = self.buf[min(self.h - 1, y + 1)][x]
                below_l = self.buf[min(self.h - 1, y + 1)][(x - 1) % w]
                below_r = self.buf[min(self.h - 1, y + 1)][(x + 1) % w]
                below2 = self.buf[min(self.h - 1, y + 2)][x] if y + 2 < self.h else below
                v = (below + below_l + below_r + below2) / 4.0
                cool = random.uniform(0.2, 1.4) * (1.2 / max(engine.speed, 0.2))
                self.buf[y][x] = max(0, int(v - cool))

        maxv = len(FIRE_CHARS) - 1
        for y in range(self.h):
            for x in range(w):
                v = self.buf[y][x]
                idx = clamp(int(v / 35 * maxv), 0, maxv)
                ch = FIRE_CHARS[idx]
                n = idx / max(1, maxv)
                if engine.palette.current_name() == "Mono":
                    attr = curses.A_BOLD if n > 0.7 else curses.A_NORMAL
                else:
                    if n < 0.35:
                        attr = engine.palette.special("red", bold=False)
                    elif n < 0.7:
                        attr = engine.palette.special("yellow", bold=False)
                    else:
                        attr = engine.palette.special("white", bold=True)
                safe_addch(stdscr, y, x, ch, attr)


class SpectrumMode:
    name = "Fake Spectrum"

    def __init__(self):
        self.peaks = []
        self.last_bands = 0

    def draw(self, stdscr, engine, dt):
        h, w = stdscr.getmaxyx()
        hh = h - 1
        bands = clamp(w // 3, 8, 64)
        if self.last_bands != bands:
            self.peaks = [0.0] * bands
            self.last_bands = bands

        band_w = max(1, w // bands)
        t = engine.t * engine.speed
        for i in range(bands):
            a = (
                0.45
                + 0.35 * math.sin(t * 2.5 + i * 0.33)
                + 0.20 * math.sin(t * 4.9 - i * 0.17)
                + 0.12 * random.random()
            )
            a = clamp(a, 0.02, 1.0)
            height = int(a * (hh - 2))
            self.peaks[i] = max(self.peaks[i] - dt * 8.0, height)

            x0 = i * band_w
            x1 = min(w, x0 + band_w)

            for x in range(x0, x1):
                for y in range(hh - 1, hh - 1 - height, -1):
                    n = 1.0 - (hh - 1 - y) / max(1, hh - 2)
                    ch = "█" if x == x0 else "▉"
                    safe_addch(stdscr, y, x, ch, engine.palette.attr(n))
                peak_y = hh - 1 - int(self.peaks[i])
                if 0 <= peak_y < hh:
                    safe_addch(stdscr, peak_y, x, "─", engine.palette.special("white", bold=True))


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float


class FountainMode:
    name = "Particle Fountain"

    def __init__(self):
        self.parts = []
        self.accum = 0.0

    def emit(self, w, h, amount):
        cx = w / 2.0
        base_y = h - 2
        for _ in range(amount):
            ang = random.uniform(-1.25, -1.9)
            spd = random.uniform(12.0, 28.0)
            vx = math.cos(ang) * spd + random.uniform(-5, 5)
            vy = math.sin(ang) * spd
            life = random.uniform(0.8, 2.0)
            self.parts.append(Particle(cx, base_y, vx, vy, life, life))

    def draw(self, stdscr, engine, dt):
        h, w = stdscr.getmaxyx()
        rate = 70.0 * engine.speed
        self.accum += rate * dt
        emit_n = int(self.accum)
        self.accum -= emit_n
        if emit_n > 0:
            self.emit(w, h, min(emit_n, 25))

        gravity = 24.0
        drag = 0.992
        alive = []
        for p in self.parts:
            p.life -= dt
            if p.life <= 0:
                continue
            p.vy += gravity * dt
            p.vx *= drag
            p.vy *= drag
            p.x += p.vx * dt
            p.y += p.vy * dt
            if 0 <= p.x < w and 0 <= p.y < h - 1:
                alive.append(p)
        self.parts = alive[-2000:]

        for p in self.parts:
            n = p.life / p.max_life
            if n > 0.75:
                ch = "@"
            elif n > 0.5:
                ch = "*"
            elif n > 0.25:
                ch = "+"
            else:
                ch = "."
            safe_addch(stdscr, int(p.y), int(p.x), ch, engine.palette.attr(n, bold_high=True))


class Engine:
    def __init__(self, stdscr):
        self.stdscr = stdscr
        self.palette = PaletteManager()
        self.palette.init()
        self.speed = 1.0
        self.mode_index = 0
        self.modes = [
            PlasmaMode(),
            MatrixMode(),
            StarfieldMode(),
            BoidsMode(),
            CubeMode(),
            FireMode(),
            SpectrumMode(),
            FountainMode(),
        ]
        self.running = True
        self.show_help = False
        self.paused = False
        self.t = 0.0
        self.fps = 0.0
        self._fps_frames = 0
        self._fps_last = time.perf_counter()

    def current_mode(self):
        return self.modes[self.mode_index]

    def next_mode(self):
        self.mode_index = (self.mode_index + 1) % len(self.modes)

    def prev_mode(self):
        self.mode_index = (self.mode_index - 1) % len(self.modes)

    def handle_key(self, key):
        if key == -1:
            return

        if key in (ord("q"), ord("Q")):
            self.running = False
        elif key in (ord("1"), ord("2"), ord("3"), ord("4"), ord("5"), ord("6"), ord("7"), ord("8")):
            self.mode_index = int(chr(key)) - 1
        elif key in (ord("n"), ord("N"), 9):
            self.next_mode()
        elif key in (ord("b"), ord("B")):
            self.prev_mode()
        elif key in (ord("+"), ord("=")):
            self.speed = min(4.0, self.speed + 0.1)
        elif key in (ord("-"), ord("_")):
            self.speed = max(0.1, self.speed - 0.1)
        elif key in (ord("p"), ord("P")):
            self.palette.next_palette()
        elif key in (ord("c"), ord("C")):
            self.palette.auto_cycle = not self.palette.auto_cycle
        elif key in (ord(" "),):
            self.paused = not self.paused
        elif key in (ord("h"), ord("H"), ord("?")):
            self.show_help = not self.show_help

    def draw_hud(self):
        h, w = self.stdscr.getmaxyx()
        hud = (
            f"[1-8] mode  [n/b] next-prev  [+/-] speed  [p] palette  [c] cycle "
            f"[space] pause  [h] help  [q] quit   "
            f"Mode:{self.current_mode().name}   Palette:{self.palette.current_name()}   "
            f"Speed:{self.speed:.1f}   FPS:{self.fps:5.1f}"
        )
        safe_addstr(self.stdscr, h - 1, 0, hud[: max(0, w - 1)], curses.A_REVERSE)

    def draw_help_overlay(self):
        h, w = self.stdscr.getmaxyx()
        box_w = min(w - 4, 74)
        lines = [
            "ASCII / ANSI CURSES ENGINE",
            "",
            "Modes:",
            "  1 Plasma          2 Matrix Rain      3 Starfield       4 Boids",
            "  5 Wireframe Cube  6 Fire             7 Fake Spectrum   8 Particle Fountain",
            "",
            "Controls:",
            "  q quit        h toggle help       space pause",
            "  n / Tab next  b previous          + / - speed",
            "  p palette     c auto-cycle palette",
            "",
            "WSL tip: export TERM=xterm-256color",
        ]
        box_h = len(lines) + 2
        y0 = max(1, (h - box_h) // 2)
        x0 = max(2, (w - box_w) // 2)

        for y in range(y0, y0 + box_h):
            for x in range(x0, x0 + box_w):
                ch = " "
                attr = curses.A_REVERSE if y in (y0, y0 + box_h - 1) or x in (x0, x0 + box_w - 1) else curses.A_NORMAL
                safe_addch(self.stdscr, y, x, ch, attr)

        for i, line in enumerate(lines, start=1):
            safe_addstr(self.stdscr, y0 + i, x0 + 2, line[: box_w - 4], curses.A_BOLD if i == 1 else 0)

    def run(self):
        curses.curs_set(0)
        self.stdscr.nodelay(True)
        self.stdscr.keypad(True)
        self.stdscr.timeout(0)

        last = time.perf_counter()

        while self.running:
            now = time.perf_counter()
            dt = now - last
            last = now
            dt = min(dt, 0.05)

            self.palette.maybe_cycle()

            while True:
                key = self.stdscr.getch()
                if key == -1:
                    break
                self.handle_key(key)

            if not self.paused:
                self.t += dt

            self.stdscr.erase()
            if not self.paused:
                self.current_mode().draw(self.stdscr, self, dt)
            else:
                self.current_mode().draw(self.stdscr, self, 0.0)
                h, w = self.stdscr.getmaxyx()
                safe_addstr(self.stdscr, max(0, h // 2), max(0, w // 2 - 4), "[PAUSED]", curses.A_BOLD)

            self._fps_frames += 1
            if now - self._fps_last >= 0.5:
                self.fps = self._fps_frames / (now - self._fps_last)
                self._fps_frames = 0
                self._fps_last = now

            self.draw_hud()
            if self.show_help:
                self.draw_help_overlay()

            self.stdscr.refresh()

            target_fps = 30.0
            delay = max(0.0, 1.0 / target_fps - (time.perf_counter() - now))
            time.sleep(delay)


def main(stdscr):
    engine = Engine(stdscr)
    engine.run()


if __name__ == "__main__":
    curses.wrapper(main)
