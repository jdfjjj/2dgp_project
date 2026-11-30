import os
import math
import struct
import zlib

from pico2d import load_image

import game_settings
import draw_util

ASSET_VERSION = 'w3f'


def gp(name):
    return os.path.join(game_settings.GEN_DIR, name)


def write_png(path, w, h, pixel):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw.extend(max(0, min(255, int(c))) for c in pixel(x, y))

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data
                + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))

    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
        f.write(chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)))
        f.write(chunk(b'IDAT', zlib.compress(bytes(raw), 9)))
        f.write(chunk(b'IEND', b''))


def rgba(c, a=255):
    return (c[0], c[1], c[2], c[3] if len(c) > 3 else a)


def shade(col, d):
    return (col[0] + d, col[1] + d, col[2] + d, col[3])


def mix(a, b, t):
    return (a[0] * (1 - t) + b[0] * t, a[1] * (1 - t) + b[1] * t, a[2] * (1 - t) + b[2] * t)


def noise(x, y, seed=0):
    n = (x * 374761393 + y * 668265263 + seed * 2147483647) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return (n & 0xffff) / 65535.0


def vary(col, n, amt):
    d = (n - 0.5) * 2 * amt
    return (col[0] + d, col[1] + d, col[2] + d, col[3])


NAMES = []
SMOOTH = set()
REBUILD = [False]
OUTLINE = (12, 8, 20, 255)


def gen(name, w, h, fn, smooth=False):
    NAMES.append(name)
    if smooth:
        SMOOTH.add(name)
    if REBUILD[0]:
        write_png(gp(name + '.png'), w, h, fn)


def sprite(name, rows, pal):
    """글자 그림(한 글자 = 한 픽셀)으로 작은 픽셀 아이콘을 만듦"""
    h, w = len(rows), len(rows[0])

    def px(x, y):
        c = rows[y][x]
        return rgba(pal[c]) if c in pal else (0, 0, 0, 0)
    gen(name, w, h, px)


def _inside(px, py, pts):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


class Canvas:
    """원·다각형으로 픽셀 그림을 그리는 도화지.
    칸마다 '재질' 글자를 기록해 두고, 저장할 때 재질별 색 + 빛(오른쪽 위) + 외곽선을 입힌다."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.m = [[None] * w for _ in range(h)]

    def put(self, x, y, mat):
        x, y = int(x), int(y)
        if 0 <= x < self.w and 0 <= y < self.h:
            self.m[y][x] = mat

    def rect(self, x1, y1, x2, y2, mat):
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                self.put(x, y, mat)

    def ellipse(self, cx, cy, rx, ry, mat, keep=None):
        for y in range(self.h):
            for x in range(self.w):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1.0:
                    if keep is None or self.m[y][x] in keep:
                        self.m[y][x] = mat

    def poly(self, pts, mat, keep=None):
        for y in range(self.h):
            for x in range(self.w):
                if _inside(x + 0.5, y + 0.5, pts) and (keep is None or self.m[y][x] in keep):
                    self.m[y][x] = mat

    def save(self, name, pal, silhouette=None, grad=False):
        m, w, h = self.m, self.w, self.h

        def mat(x, y):
            return m[y][x] if 0 <= x < w and 0 <= y < h else None

        def flat(c):
            return isinstance(pal[c][0], (int, float))

        def px(x, y):
            gx, gy = x - 1, y - 1
            c = mat(gx, gy)
            if c is None:
                if any(mat(gx + dx, gy + dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    return silhouette or OUTLINE
                return (0, 0, 0, 0)
            if silhouette:
                return silhouette
            if flat(c):
                return rgba(pal[c])
            light, mid, dark = pal[c]
            if grad and gy > h * 0.6:
                mid = mix(mid, dark, 0.45)
            if mat(gx + 1, gy) is None or mat(gx, gy - 1) is None or mat(gx + 1, gy - 1) is None:
                return rgba(light)
            if mat(gx - 1, gy) is None or mat(gx, gy + 1) is None:
                return rgba(dark)
            below = mat(gx, gy + 1)
            if below is not None and below != c and not flat(below):
                return rgba(dark)
            col = rgba(mid)
            if noise(gx, gy, len(name)) > 0.86:
                col = shade(col, -8)
            return col
        gen(name, w + 2, h + 2, px)


# ─────────── 타일 (32×32) ───────────
BARREL_PAL = {'W': ((130, 100, 120), (88, 64, 86), (54, 38, 56)), 'V': (62, 44, 62),
              'R': ((156, 150, 176), (104, 98, 126), (62, 58, 80)),
              'P': ((122, 94, 114), (84, 62, 82), (52, 36, 52)), 'Q': (40, 28, 42)}


def barrel_canvas():
    c = Canvas(26, 24)
    for y in range(2, 24):
        t = (y - 13) / 11.0
        half = 10.5 - 2.0 * t * t
        for x in range(26):
            if abs(x + 0.5 - 13) <= half:
                c.m[y][x] = 'W'
    for x in (6, 11, 16, 21):
        for y in range(5, 23):
            if c.m[y][x] == 'W':
                c.m[y][x] = 'V'
    for y in (8, 9, 17, 18):
        for x in range(26):
            if c.m[y][x] in ('W', 'V'):
                c.m[y][x] = 'R'
    c.ellipse(13, 3, 10.3, 2.6, 'P')
    c.ellipse(13, 3, 8.2, 1.6, 'Q', keep={'P'})
    return c


CRACK = {(5, 6), (6, 7), (7, 7), (8, 8), (8, 9), (9, 10), (10, 10), (11, 11), (11, 12),
         (21, 20), (22, 21), (22, 22), (23, 23), (24, 23), (25, 24), (26, 25)}


def floor_fn(th, seed, cracked):
    base, line = rgba(th['floor']), rgba(th['line'])

    def px(x, y):
        sx, sy, lx, ly = x // 16, y // 16, x % 16, y % 16
        if lx == 0 or ly == 0:
            return line
        col = shade(base, (noise(sx, sy, seed * 7) - 0.5) * 10)
        if lx == 1 or ly == 1:
            col = shade(col, 9)
        elif lx == 15 or ly == 15:
            col = shade(col, -10)
        col = vary(col, noise(x, y, seed), 5)
        if noise(x, y, seed + 50) > 0.93:
            col = shade(col, -10)
        if cracked and (x, y) in CRACK:
            col = shade(col, -22)
        return col
    return px


def wall_fn(th):
    base, dk = rgba(th['wall']), rgba(th['wdark'])

    def px(x, y):
        row, ly = y // 8, y % 8
        off = 8 if row % 2 else 0
        lx = (x + off) % 16
        if ly == 7 or lx == 15:
            return dk
        col = shade(base, (noise((x + off) // 16, row, 3) - 0.5) * 12)
        if ly == 0:
            col = shade(col, 18)
        elif lx == 0:
            col = shade(col, 8)
        elif ly == 6:
            col = shade(col, -16)
        elif lx == 14:
            col = shade(col, -10)
        return vary(col, noise(x, y, 3), 5)
    return px


def fspike_fn(th, seed, up):
    """바닥 가시: up이면 솟은 가시 4개, 아니면 가시가 들어간 구멍 4개 (바닥 무늬 위에)"""
    base = floor_fn(th, seed, False)

    def px(x, y):
        for cx, cy in ((8, 9), (24, 9), (8, 25), (24, 25)):
            u, v = x + 0.5 - cx, y - cy
            if not up:
                if math.hypot(u, v) < 2.2:
                    return (16, 14, 22, 255)
            elif -7 <= v <= 2 and abs(u) <= (v + 7) * 0.45:
                return (215, 220, 235, 255) if u >= 0 else (135, 140, 165, 255)   # 오른쪽이 밝음
            elif v == 3 and abs(u) <= 4:
                return (20, 18, 28, 255)                                         # 가시 그림자
        return base(x, y)
    return px


def spikewall_px(x, y):
    """가시벽: 어두운 돌 위로 날카로운 가시 4개가 솟아 있음"""
    for cx in (4, 12, 20, 28):
        u = x + 0.5 - cx
        if 4 <= y <= 28 and abs(u) <= (y - 4) * 3.6 / 24:
            if y == 28:
                return (30, 28, 40, 255)
            return (225, 228, 240, 255) if u >= 0 else (140, 144, 168, 255)
    return vary((44, 40, 58, 255), noise(x, y, 7), 5)


def pit_px(x, y):
    """구덩이 바닥: 거의 검은색"""
    return vary((10, 8, 14, 255), noise(x, y, 9), 3)


def pit_edge_px(x, y):
    """구덩이 안쪽 벽 (위쪽 가장자리에 붙임): 아래로 갈수록 어두워짐"""
    if y == 0:
        return (120, 112, 140, 255)
    v = 90 - y * 7
    col = (v, v - 6, v + 12, 255)
    if y in (4, 8) or x % 16 == (0 if y < 4 else 8):
        col = shade(col, -18)
    return vary(col, noise(x, y, 11), 4)


def pit_lip_px(x, y):
    """구덩이 아래쪽 가장자리의 얇은 턱"""
    return (70, 64, 86, 255) if y == 0 else (40, 36, 52, 255)


def door_px(x, y):
    """출구 아치문 (32×40): 돌 테두리, 안쪽은 아래로 갈수록 밝아지는 어두운 통로"""
    cx = 15.5
    inner = (8 <= x <= 23 and y >= 18) or (y < 18 and math.hypot(x - cx, y - 18) <= 8.2)
    outer = (2 <= x <= 29 and y >= 14) or (y < 14 and math.hypot(x - cx, y - 14) <= 13.8)
    if inner:
        k = y / 39.0
        return (24 + 30 * k, 14 + 18 * k, 40 + 50 * k, 255)
    if outer:
        stone = (92, 84, 118, 255)
        row = y // 6
        if y % 6 == 0 or (row % 2 == 0 and x % 8 == 0) or (row % 2 == 1 and x % 8 == 4):
            stone = (52, 46, 70, 255)
        return vary(stone, noise(x, y, 21), 6)
    return (0, 0, 0, 0)


# ─────────── 빛 효과 ───────────
def glow_fn(color, size=128):
    c = (size - 1) / 2

    def px(x, y):
        a = max(0.0, 1.0 - math.hypot(x - c, y - c) / c) ** 2
        return (color[0], color[1], color[2], 255 * a)
    return px


def shadow_px(x, y):
    d = ((x - 15.5) / 16) ** 2 + ((y - 4.5) / 5) ** 2
    return (0, 0, 0, 120 * (1 - d)) if d < 1 else (0, 0, 0, 0)


LIGHT_PAL = {'Y': (232, 188, 84), 'L': (250, 222, 130), 'W': (255, 248, 220)}
LIGHT_ICON = [                           # 십자로 빛이 뻗는 반짝이 별 (9 × 9)
    '....Y....',
    '....L....',
    '...YWY...',
    '..YLWLY..',
    'YLWWWWWLY',
    '..YLWLY..',
    '...YWY...',
    '....L....',
    '....Y....',
]

HEART_PAL = {'o': (60, 14, 30), 'R': (255, 90, 110), 'r': (190, 50, 80), 'W': (255, 200, 210)}
HEART_EMPTY_PAL = {'o': (90, 70, 110), 'R': (30, 22, 44), 'r': (30, 22, 44), 'W': (50, 40, 70)}
HEART_ICON = [
    '.oo...oo.',
    'oWRo.oRRo',
    'oWRRoRRro',
    'oRRRRRRro',
    '.oRRRRro.',
    '..oRRro..',
    '...oro...',
    '....o....',
]

SHIELD_PAL = {'o': (40, 28, 80), 'L': (190, 160, 255), 'l': (120, 90, 210), 'W': (240, 230, 255)}
SHIELD_ICON = [                          # 방어막 (9 × 9)
    '.ooooooo.',
    'oWWLLLLlo',
    'oWLLLLLlo',
    'oLLLLLLlo',
    'oLLLLLllo',
    '.oLLLllo.',
    '..oLllo..',
    '...olo...',
    '....o....',
]

KEY_PAL = {'Y': (255, 215, 110), 'D': (180, 130, 40)}
KEY_ICON = [                             # 열쇠 (11 × 5)
    '.YY........',
    'Y..Y.......',
    'Y..YYYYYYYY',
    'Y..Y....Y.Y',
    '.YY.....D.D',
]


SOLIDS = {
    'dark': (0, 0, 0, 255), 'shade': (0, 0, 0, 170), 'panel': (18, 14, 30, 235),
    'bar_light': (190, 160, 255, 255), 'px_white': (240, 240, 255, 255), 'px_lav': (200, 170, 255, 255),
    'px_red': (255, 90, 110, 255),
    'px_gold': (255, 215, 110, 255), 'bar_gold': (255, 230, 140, 255),
}


def fan_fn(deg):
    """공격 범위 부채꼴 (오른쪽을 향함). 빛으로 베는 공격이라 금빛: 안쪽은 은은하게, 테두리는 밝게"""
    half = math.radians(deg) / 2

    def px(x, y):
        dx, dy = x - 63.5, 63.5 - y
        d = math.hypot(dx, dy) / 63.5
        if d > 1.0 or d < 0.12:
            return (0, 0, 0, 0)
        a = abs(math.atan2(dy, dx))
        if a > half:
            return (0, 0, 0, 0)
        if d > 0.94 or (half - a) * 63.5 * d < 1.5:
            return (255, 236, 170, 210)
        return (255, 210, 90, 255 * (0.08 + 0.2 * d))
    return px


WARN_RED, WARN_DEEP = (255, 72, 72), (190, 20, 40)   # 내려찍기 경고: 테두리 빨강, 안쪽 검붉은색
WARN_R = 124                                          # 경고 그림(256px) 안의 테두리 반지름 (px)


def _over(base, col, a):
    """색 (r, g, b, 투명도 0~1) 위에 col 을 투명도 a 로 덮음"""
    r, g, b, ba = base
    na = a + ba * (1 - a)
    if na <= 0:
        return 0, 0, 0, 0.0
    return tuple((c * a + bc * ba * (1 - a)) / na for c, bc in zip(col, (r, g, b))) + (na,)


def _band(r, center, w):
    """반지름 r 이 center 둘레 두께 w 띠에 얼마나 걸치는지 0~1 (가장자리 1px 부드럽게)"""
    return max(0.0, min(1.0, w / 2 + 0.5 - abs(r - center)))


def warn_fn(x, y):
    """내려찍기 경고 범위 (256px): 가운데는 투명하고 가장자리로 갈수록 붉어지는 바탕 + 가는 테두리 +
    네 조각 꺾쇠 (조준경 느낌, 은은한 빛 번짐)"""
    dx, dy = x + 0.5 - 128, y + 0.5 - 128
    r = math.hypot(dx, dy)
    if r > WARN_R + 8:
        return (0, 0, 0, 0)
    d = r / WARN_R
    px = WARN_DEEP + ((100 / 255) * d ** 3 if d <= 1 else 0.0,)
    px = _over(px, WARN_RED, 0.3 * _band(r, WARN_R - 0.5, 1))           # 가는 테두리
    ang = math.degrees(math.atan2(dy, dx)) % 360
    p = (ang - 12) % 90
    if p < 66:                                                        # 꺾쇠 네 조각 (각 66도)
        edge = min(1.0, p / 2, (66 - p) / 2)
        glow = math.exp(-((r - (WARN_R - 2)) / 3.0) ** 2) * 0.55
        px = _over(px, WARN_RED, glow * edge)
        px = _over(px, WARN_RED, _band(r, WARN_R - 2, 3.5) * edge)
    return px[:3] + (255 * px[3],)


def warn_in_fn(x, y):
    """내려찍기 경고 안쪽 (256px): 가운데부터 커지는 원. 가장자리로 갈수록 붉은 바탕 + 밝은 가는 테두리"""
    r = math.hypot(x + 0.5 - 128, y + 0.5 - 128)
    if r > WARN_R + 2:
        return (0, 0, 0, 0)
    d = r / WARN_R
    px = WARN_DEEP + (((25 + 115 * d ** 2) / 255) if d <= 1 else 0.0,)
    px = _over(px, (255, 140, 130), 0.86 * _band(r, WARN_R - 1, 2))
    return px[:3] + (255 * px[3],)


def build_images():
    os.makedirs(game_settings.GEN_DIR, exist_ok=True)
    ver = gp('version.txt')
    try:
        with open(ver) as f:
            REBUILD[0] = f.read().strip() != ASSET_VERSION
    except Exception:
        REBUILD[0] = True
    if REBUILD[0]:
        print('그림 만드는 중... (처음 한 번만)')

    barrel_canvas().save('barrel', BARREL_PAL)
    for i, th in enumerate(game_settings.THEMES):
        gen('t_floor%da' % i, 32, 32, floor_fn(th, i + 1, False))
        gen('t_floor%db' % i, 32, 32, floor_fn(th, i + 1, True))
        gen('t_wall%d' % i, 32, 32, wall_fn(th))
        gen('t_fspike%d' % i, 32, 32, fspike_fn(th, i + 1, True))
        gen('t_fdown%d' % i, 32, 32, fspike_fn(th, i + 1, False))
    gen('t_spike', 32, 32, spikewall_px)
    gen('t_pit', 32, 32, pit_px)
    gen('pit_edge', 32, 12, pit_edge_px)
    gen('pit_lip', 32, 4, pit_lip_px)
    gen('door', 32, 40, door_px)
    gen('glow_w', 128, 128, glow_fn((255, 250, 255)), True)
    gen('glow_l', 128, 128, glow_fn((190, 160, 255)), True)
    gen('glow_y', 128, 128, glow_fn((255, 210, 90)), True)
    gen('glow_r', 128, 128, glow_fn((255, 50, 70)), True)
    gen('shadow', 32, 10, shadow_px, True)
    for deg in (110, 140, 170, 200, 230):        # 강화 단계별 공격 각도
        gen('fan%d' % deg, 128, 128, fan_fn(deg), True)
    gen('warn', 256, 256, warn_fn, True)
    gen('warn_in', 256, 256, warn_in_fn, True)
    sprite('i_light', LIGHT_ICON, LIGHT_PAL)
    sprite('i_heart', HEART_ICON, HEART_PAL)
    sprite('i_heart_e', HEART_ICON, HEART_EMPTY_PAL)
    sprite('i_key', KEY_ICON, KEY_PAL)
    sprite('i_shield', SHIELD_ICON, SHIELD_PAL)
    for name, col in SOLIDS.items():
        gen(name, 1, 1, lambda x, y, col=col: col)

    if REBUILD[0]:
        with open(ver, 'w') as f:
            f.write(ASSET_VERSION)


def load_images():
    for n in NAMES:
        draw_util.set_smooth(n in SMOOTH)
        draw_util.IMG[n] = load_image(gp(n + '.png'))
    draw_util.set_smooth(False)


def prepare():
    """캔버스를 열기 전에: 그림 파일이 없으면 만든다"""
    build_images()


def load():
    """캔버스를 연 뒤에: 그림을 불러온다"""
    load_images()