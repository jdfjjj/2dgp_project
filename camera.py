"""원근 시점: 맵을 비스듬히 내려다보는 카메라 (게임 규칙과 좌표는 그대로, 그리는 위치만 바뀜)
- 월드 좌표(px)를 카메라 기준으로 원근 투영해서 화면 좌표로 바꿈: 멀리 있을수록 작고 위쪽에 보임
- 바닥·벽·구덩이·출구·나무통은 SDL_RenderGeometry 로 삼각형을 모아 그림 (타일 그림을 입히거나 색만 칠함)
- 캐릭터·아이템·이펙트는 draw_util.CAM 이 켜져 있으면 img_draw, Sheet.draw 가 알아서 투영함
- 어둠은 화면 기준으로 그림 (빛 위치만 투영해서 넘겨줌)"""
import math
import ctypes

import sdl2
import pico2d

import game_settings
import game_framework
import level
import server
from game_settings import W, H, TILE, COLS, ROWS, HUD_Y
from draw_util import IMG, OFF, img_draw

try:
    from pico2d import pico2d as _pc            # pico2d 패키지 안의 실제 모듈 (renderer 가 여기 있음)
except ImportError:
    _pc = pico2d

TILT = math.radians(game_settings.VIEW_TILT)
CENTER_Y = HUD_Y * 0.42                         # 주인공이 보이는 화면 높이 (맵 영역 가운데보다 조금 아래)
E = 0.01                                        # 타일 그림 가장자리를 살짝 안쪽만 써서 이음매를 숨김
UV = [(E, E), (1 - E, E), (1 - E, 1 - E), (E, 1 - E)]
NO_UV = [(0, 0), (0, 0), (0, 0)]                # 그림 없이 색만 칠하는 삼각형
PAD = 4                                         # 맵 바깥에 둘러 그릴 바위 두께 (칸): 가장자리에서도 빈 화면이 안 보이게
CUT_WIDE, CUT_DEPTH, CUT_H = 2.5, 3.0, 0.35     # 주인공 앞을 가리는 벽을 낮추는 범위 (가로 칸, 아래쪽 칸), 낮춘 높이
PIT_D = 1.0                                     # 구덩이 깊이 (타일)
SPIKE_L, SPIKE_S = 0.32, 0.09                   # 가시벽 가시의 길이, 밑동 반지름 (타일)
STEEL_TIP, STEEL_LIT, STEEL_DARK = (235, 238, 250), (175, 180, 200), (95, 98, 120)   # 가시 색
ARCH_W, ARCH_H, ARCH_D = 1.7, 2.3, 0.5          # 출구 아치 크기 (타일): 너비, 높이, 두께
PILLAR = 0.32                                   # 출구 기둥 굵기 (타일)
STEPS = 4                                       # 출구 안 계단 수
IRON = (58, 58, 74)                             # 잠긴 출구 쇠창살 색
WOOD, BAND, LID = (122, 86, 64), (72, 68, 84), (138, 100, 74)   # 나무통 색: 몸통, 쇠테, 뚜껑
cx = cz = 0.0                                   # 카메라가 보는 곳 (타일 단위, z는 아래쪽 줄일수록 큼)


def look_at(x, y):
    """카메라를 (x, y) 월드 위치로 바로 옮김 (새 층 시작)"""
    global cx, cz
    cx, cz = x / TILE, (HUD_Y - y) / TILE


def follow(p):
    """카메라가 주인공을 부드럽게 따라감 (멀리 떨어져 있으면 바로 옮김: 구덩이에 빠져 처음 자리로 갔을 때)"""
    global cx, cz
    tx, tz = p.x / TILE, (HUD_Y - p.y) / TILE
    if abs(tx - cx) + abs(tz - cz) > 6:
        cx, cz = tx, tz
        return
    k = min(1.0, game_framework.frame_time * 6)
    cx += (tx - cx) * k
    cz += (tz - cz) * k


def depth_of(tz, th):
    """카메라에서 앞쪽으로 얼마나 떨어져 있는지 (작을수록 가깝고 크게 보임)"""
    return game_settings.VIEW_DIST + (cz - tz) * math.cos(TILT) - th * math.sin(TILT)


def project_tile(tx, tz, th=0.0):
    """타일 좌표 (tx, tz, 높이 th) → 화면 좌표 (pico2d 기준: 아래에서 위로 y 증가), 타일 한 칸의 화면 크기(px)"""
    ppt = game_settings.VIEW_FOV / max(0.3, depth_of(tz, th))
    up = th * math.cos(TILT) + (cz - tz) * math.sin(TILT)
    return W / 2 + (tx - cx) * ppt, CENTER_Y + up * ppt, ppt


def project(x, y, h=0.0):
    """월드 좌표(px) → 화면 좌표와 크기 배율 (평면 화면에서 1px이던 것이 몇 px로 보이는지)"""
    sx, sy, ppt = project_tile(x / TILE, (HUD_Y - y) / TILE, h / TILE)
    return sx, sy, ppt / TILE


def squash():
    """바닥에 놓인 원이 비스듬히 보일 때 세로로 눌리는 비율"""
    return math.sin(TILT)


def screen_lights(lights):
    """빛 목록 (월드 x, y, 반경) → 화면 기준 빛 목록 (어둠 그리기용)"""
    out = []
    for lx, ly, rad in lights:
        sx, sy, k = project(lx, ly)
        out.append((sx, sy, rad * k))
    return out


def cell(c, r):
    """칸 글자 (맵 바깥은 벽으로 봄)"""
    if 0 <= c < COLS and 0 <= r < ROWS:
        return level.grid[r][c]
    return '#'


def solid(c, r):
    """벽처럼 높이가 있는 칸인지 (벽, 가시벽, 맵 바깥 바위)"""
    return cell(c, r) in '#S'


def wall_height(c, r):
    """벽 높이 (타일). 주인공 바로 앞(아래쪽 1~2줄, 좌우 한 칸)에서 주인공을 가리는 벽만 낮춤 (옆쪽 벽은 그대로)"""
    p = server.player
    if p is None:
        return game_settings.VIEW_WALL_H
    pc, pr = level.cell_of(p.x, p.y)                   # 주인공이 있는 칸
    if pr < r <= pr + 2 and abs(c - pc) <= 1:
        return CUT_H
    return game_settings.VIEW_WALL_H


class Batch:
    """삼각형들을 모았다가 SDL_RenderGeometry 한 번으로 그림 (같은 타일 그림끼리, 또는 색만 칠하는 것끼리)"""

    def __init__(self):
        self.v, self.i = [], []

    def poly(self, corners, uv, shades, tris):
        """꼭짓점들(타일 좌표 tx, tz, th)을 투영해서 담음. shades: 꼭짓점마다 밝기(0~1) 또는 색 (r, g, b)"""
        pts = []
        for tx, tz, th in corners:
            if depth_of(tz, th) < 0.3:
                return                                  # 카메라 뒤쪽은 그리지 않음
            sx, sy, _ = project_tile(tx, tz, th)
            pts.append((sx + OFF[0], H - sy - OFF[1]))  # SDL 은 위에서 아래로 y 증가
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        if max(xs) < 0 or min(xs) > W or max(ys) < 0 or min(ys) > H:
            return                                      # 화면 밖은 그리지 않음
        n = len(self.v)
        for (sx, sy), (u, v), s in zip(pts, uv, shades):
            col = s if isinstance(s, tuple) else (255 * s, 255 * s, 255 * s)
            self.v.append((sx, sy, col, u, v))
        self.i += [n + k for k in tris]

    def quad(self, corners, uv, shade):
        """사각형 하나 (화면에서 왼위, 오위, 오아래, 왼아래). shade: 밝기 하나, 또는 꼭짓점마다 4개 (목록)"""
        shades = shade if isinstance(shade, list) else [shade] * 4
        self.poly(corners, uv, shades, (0, 1, 2, 0, 2, 3))

    def draw(self, name=None):
        """name: 입힐 타일 그림 이름 (None 이면 꼭짓점 색만 칠함)"""
        if not self.v:
            return
        verts = (sdl2.SDL_Vertex * len(self.v))()
        for k, (sx, sy, col, u, v) in enumerate(self.v):
            vt = verts[k]
            vt.position.x, vt.position.y = sx, sy
            vt.color.r, vt.color.g, vt.color.b = (max(0, min(255, int(ch))) for ch in col)
            vt.color.a = 255
            vt.tex_coord.x, vt.tex_coord.y = u, v
        idx = (ctypes.c_int * len(self.i))(*self.i)
        tex = IMG[name].texture if name else None
        if tex is None:
            sdl2.SDL_SetRenderDrawBlendMode(_pc.renderer, sdl2.SDL_BLENDMODE_BLEND)
        sdl2.SDL_RenderGeometry(_pc.renderer, tex, verts, len(self.v), idx, len(self.i))
        self.v, self.i = [], []


def box3(b, x1, x2, z1, z2, h1, h2, tint=(1.0, 1.0, 1.0)):
    """네모 블록 하나에서 보이는 면만 담음: 옆면(카메라 쪽), 앞면, 윗면. tint: 색을 물들이는 비율 (r, g, b)"""
    def col(s):
        return [tuple(255 * s * t for t in tint)] * 4
    if cx < x1:
        b.quad([(x1, z1, h2), (x1, z2, h2), (x1, z2, h1), (x1, z1, h1)], UV, col(0.55))
    if cx > x2:
        b.quad([(x2, z2, h2), (x2, z1, h2), (x2, z1, h1), (x2, z2, h1)], UV, col(0.55))
    b.quad([(x1, z2, h2), (x2, z2, h2), (x2, z2, h1), (x1, z2, h1)], UV, col(0.8))
    b.quad([(x1, z1, h2), (x2, z1, h2), (x2, z2, h2), (x1, z2, h2)], UV, col(1.0))


def spike(b, base, tip, side):
    """가시 하나: 밑동 base 에서 끝 tip 까지, 십자로 겹친 삼각형 두 장 (side: 밑동이 붙은 면의 가로 방향)"""
    bx, bz, bh = base
    sx, sz = side
    b.poly([(bx - sx * SPIKE_S, bz - sz * SPIKE_S, bh), (bx + sx * SPIKE_S, bz + sz * SPIKE_S, bh), tip],
           NO_UV, [STEEL_DARK, STEEL_DARK, STEEL_TIP], (0, 1, 2))          # 가로 날
    b.poly([(bx, bz, bh + SPIKE_S), (bx, bz, bh - SPIKE_S), tip],
           NO_UV, [STEEL_LIT, STEEL_DARK, STEEL_TIP], (0, 1, 2))           # 세로 날


def face_spikes(b, c, r, h):
    """가시벽 블록의 열린 면(앞, 왼쪽, 오른쪽)에서 옆으로 튀어나온 가시 3 × 2"""
    for hh in (h * 0.3, h * 0.72):
        for t in (0.2, 0.5, 0.8):
            if not solid(c, r + 1):                                 # 앞면 (아래쪽 칸 방향)
                spike(b, (c + t, r + 1, hh), (c + t, r + 1 + SPIKE_L, hh), (1, 0))
            if not solid(c - 1, r):                                 # 왼쪽 면
                spike(b, (c, r + t, hh), (c - SPIKE_L, r + t, hh), (0, 1))
            if not solid(c + 1, r):                                 # 오른쪽 면
                spike(b, (c + 1, r + t, hh), (c + 1 + SPIKE_L, r + t, hh), (0, 1))


def floor_name(c, r):
    """칸마다 바닥에 입힐 타일 그림 이름 (벽·가시벽·구덩이 칸은 None: 따로 그림)"""
    ch = level.grid[r][c]
    t = level.theme
    if ch in '#SO':
        return None
    if ch == '^':
        return 't_fdown%d' % t                  # 바닥 가시는 구멍만 깔고, 올라온 가시는 WallRow 가 세워서 그림
    return 't_floor%d%s' % (t, 'b' if (c * 7 + r * 13) % 11 == 0 else 'a')


def draw_pits():
    """구덩이: 바닥보다 PIT_D 만큼 꺼진 밑바닥 + 안쪽 벽 (위는 밝고 아래로 갈수록 어두움).
    바닥보다 먼저 그려서, 앞쪽 바닥이 구덩이 안쪽을 자연스럽게 가리게 함"""
    bottom, walls = Batch(), Batch()
    d = -PIT_D
    for r in range(ROWS):
        for c in range(COLS):
            if level.grid[r][c] != 'O':
                continue
            bottom.quad([(c, r, d), (c + 1, r, d), (c + 1, r + 1, d), (c, r + 1, d)], UV, 0.35)
            if cell(c, r - 1) != 'O':                      # 안쪽 위쪽 벽 (정면으로 보임)
                walls.quad([(c, r, 0), (c + 1, r, 0), (c + 1, r, d), (c, r, d)], UV, [0.8, 0.8, 0.15, 0.15])
            if cell(c - 1, r) != 'O' and cx > c:           # 안쪽 왼쪽 벽 (카메라가 오른쪽에 있을 때 보임)
                walls.quad([(c, r, 0), (c, r + 1, 0), (c, r + 1, d), (c, r, d)], UV, [0.6, 0.6, 0.1, 0.1])
            if cell(c + 1, r) != 'O' and cx < c + 1:       # 안쪽 오른쪽 벽 (카메라가 왼쪽에 있을 때 보임)
                walls.quad([(c + 1, r + 1, 0), (c + 1, r, 0), (c + 1, r, d), (c + 1, r + 1, d)],
                           UV, [0.6, 0.6, 0.1, 0.1])
    bottom.draw('t_pit')
    walls.draw('t_wall%d' % level.theme)


def draw_floor():
    """바닥: 구덩이를 먼저 그리고, 칸마다 사각형 하나 (같은 그림끼리 묶어서 그림)"""
    draw_pits()
    batches = {}
    for r in range(ROWS):
        for c in range(COLS):
            name = floor_name(c, r)
            if name:
                batches.setdefault(name, Batch()).quad(
                    [(c, r, 0), (c + 1, r, 0), (c + 1, r + 1, 0), (c, r + 1, 0)], UV, 1.0)
    for name, b in batches.items():
        b.draw(name)


def draw_exit(c, r):
    """출구: 기둥 두 개와 위를 잇는 돌 사이로, 위층으로 올라가는 계단이 보이는 아치.
    열쇠가 없으면 쇠창살로 잠겨 있고, 열쇠를 들면 창살이 사라지고 계단이 금빛으로 물들며 끝에서 빛이 남"""
    x1, x2 = c + 0.5 - ARCH_W / 2, c + 0.5 + ARCH_W / 2
    z1, z2 = r + 0.5 - ARCH_D / 2, r + 0.5 + ARCH_D / 2
    top = ARCH_H * 0.78                                         # 통로 높이 (위를 잇는 돌 아래)
    ix1, ix2 = x1 + PILLAR, x2 - PILLAR                         # 통로 안쪽 가로 범위
    opened = server.has_key
    dz, sh = 0.3, top / (STEPS + 1)                             # 계단 한 칸의 깊이, 높이
    zt = z2 - STEPS * dz                                        # 계단 맨 끝 (위층으로 이어지는 곳)
    glow = (255, 210, 120) if opened else (20, 16, 30)
    back = Batch()                                              # 계단 끝: 열리면 빛, 잠기면 어둠
    back.quad([(ix1, zt, top), (ix2, zt, top), (ix2, zt, STEPS * sh), (ix1, zt, STEPS * sh)], UV, [glow] * 4)
    back.draw()
    stairs = Batch()
    tint = (1.25, 1.05, 0.7) if opened else (0.8, 0.8, 0.9)     # 열리면 계단이 금빛으로 물듦
    for k in reversed(range(STEPS)):                            # 먼(높은) 계단부터
        box3(stairs, ix1, ix2, z2 - (k + 1) * dz, z2 - k * dz, 0, (k + 1) * sh, tint)
    stairs.draw('t_wall%d' % level.theme)
    stone = Batch()
    box3(stone, x1, ix1, z1, z2, 0, ARCH_H)                     # 왼쪽 기둥
    box3(stone, ix2, x2, z1, z2, 0, ARCH_H)                     # 오른쪽 기둥
    box3(stone, x1, x2, z1, z2, top, ARCH_H)                    # 위를 잇는 돌
    stone.draw('t_wall%d' % level.theme)
    if opened:
        return
    bars = Batch()                                              # 잠겨 있으면 쇠창살 (세로 5개, 가로 2개)
    for i in range(5):
        bx = ix1 + (ix2 - ix1) * (i + 0.5) / 5
        bars.quad([(bx - 0.03, z2, top), (bx + 0.03, z2, top), (bx + 0.03, z2, 0), (bx - 0.03, z2, 0)],
                  UV, [IRON] * 4)
    for hh in (top * 0.35, top * 0.75):
        bars.quad([(ix1, z2, hh + 0.04), (ix2, z2, hh + 0.04), (ix2, z2, hh - 0.04), (ix1, z2, hh - 0.04)],
                  UV, [IRON] * 4)
    bars.draw()


def draw_barrel(bx, bz, rad, h, n=10):
    """나무통: 몸통을 n 조각으로 둘러 세운 원통 + 쇠테 두 줄 + 둥근 뚜껑 (색만 칠함, 오른쪽이 밝음).
    카메라 쪽을 보는 조각만, 먼 조각부터 그림"""
    b = Batch()
    segs = []
    for i in range(n):
        a1, a2 = math.tau * i / n, math.tau * (i + 1) / n
        am = (a1 + a2) / 2
        if math.sin(am) < -0.2:                                 # 뒤쪽(위쪽 칸 방향)을 보는 조각은 안 보임
            continue
        segs.append((math.sin(am), a1, a2, am))
    for _, a1, a2, am in sorted(segs):                          # 먼 조각부터
        lit = 0.55 + 0.35 * math.cos(am)                        # 오른쪽이 밝음
        p1 = (bx + math.cos(a1) * rad, bz + math.sin(a1) * rad)
        p2 = (bx + math.cos(a2) * rad, bz + math.sin(a2) * rad)
        wood = tuple(v * lit for v in WOOD)
        band = tuple(v * lit for v in BAND)
        b.quad([(p1[0], p1[1], h), (p2[0], p2[1], h), (p2[0], p2[1], 0), (p1[0], p1[1], 0)],
               UV, [wood] * 4)
        for t1, t2 in ((0.22, 0.32), (0.68, 0.78)):            # 쇠테 두 줄
            b.quad([(p1[0], p1[1], h * t2), (p2[0], p2[1], h * t2), (p2[0], p2[1], h * t1), (p1[0], p1[1], h * t1)],
                   UV, [band] * 4)
    pts = [(bx, bz, h)]                                         # 뚜껑: 가운데에서 둘레로 부채꼴
    for i in range(n):
        a = math.tau * i / n
        pts.append((bx + math.cos(a) * rad, bz + math.sin(a) * rad, h))
    cols = [tuple(min(255, v * 1.15) for v in LID)] + [LID] * n
    b.poly(pts, [(0, 0)] * (n + 1), cols, [k for i in range(n) for k in (0, 1 + i, 1 + (i + 1) % n)])
    b.draw()


def stand(name, x, y, w, h, lift=0.0):
    """세워서 그리기: 바닥 (x, y)에서 lift(px) 높이에 아래쪽을 붙이고 화면에서 위로 h 만큼 (바닥 가시)"""
    sx, sy, k = project(x, y, lift)
    IMG[name].draw(sx + OFF[0], sy + h * k / 2 + OFF[1], w * k, h * k)


class WallRow:
    """한 줄의 벽·가시벽 블록과 나무통·출구·바닥 가시.
    캐릭터 레이어에 넣어서, 줄 가운데보다 위(뒤)에 있는 캐릭터는 이 줄의 벽에 가려지게 함"""

    def __init__(self, r):
        self.r = r
        self.y = HUD_Y - r * TILE - TILE / 2       # 캐릭터 레이어 앞뒤 정렬용 (줄 가운데)

    def update(self):
        pass

    def draw(self):
        r = self.r
        cols = sorted((c for c in range(-PAD, COLS + PAD) if solid(c, r)), key=lambda c: -abs(c + 0.5 - cx))
        walls, steel = Batch(), Batch()                            # 이 줄의 벽, 가시를 각각 한 번에 그림
        for c in cols:                                             # 화면 가운데에서 먼 벽부터
            h = wall_height(c, r)
            left = wall_height(c - 1, r) if solid(c - 1, r) else 0.0     # 옆·앞 칸이 낮으면 그 차이만큼 면을 그림
            right = wall_height(c + 1, r) if solid(c + 1, r) else 0.0
            front = wall_height(c, r + 1) if solid(c, r + 1) else 0.0
            if c > cx and left < h:                                # 왼쪽 옆면 (카메라보다 오른쪽 벽)
                walls.quad([(c, r, h), (c, r + 1, h), (c, r + 1, left), (c, r, left)], UV, 0.55)
            if c + 1 < cx and right < h:                           # 오른쪽 옆면 (카메라보다 왼쪽 벽)
                walls.quad([(c + 1, r + 1, h), (c + 1, r, h), (c + 1, r, right), (c + 1, r + 1, right)], UV, 0.55)
            if front < h:                                          # 앞면
                walls.quad([(c, r + 1, h), (c + 1, r + 1, h), (c + 1, r + 1, front), (c, r + 1, front)], UV, 0.75)
            walls.quad([(c, r, h), (c + 1, r, h), (c + 1, r + 1, h), (c, r + 1, h)], UV, 1.0)   # 윗면
            if cell(c, r) == 'S':
                face_spikes(steel, c, r, h)
        walls.draw('t_wall%d' % level.theme)
        steel.draw()                                               # 옆으로 튀어나온 가시 (색만)
        if not 0 <= r < ROWS:
            return
        for c in range(COLS):                                      # 나무통, 출구, 올라온 바닥 가시
            ch = level.grid[r][c]
            x, y = level.tile_center(c, r)
            if ch == 'B':
                s = 0.8 + ((c * 31 + r * 17) % 4) * 0.1          # 통마다 크기가 조금씩 다름
                img_draw('shadow', x, y - 6, 34 * s, 10 * s, 0.8)
                draw_barrel(c + 0.5, r + 0.5, 0.38 * s, 0.95 * s)
            elif ch == 'E':
                draw_exit(c, r)
            elif ch == '^' and level.spikes_up(c, r):
                self.draw_spikes(c, 2, 16, 8, 12)                  # 구멍에서 가시 2 × 2

    def draw_spikes(self, c, n, span, w, h):
        """바닥 칸 위에 가시를 n × n 개 세워서 그림 (먼 줄부터). span = 가시가 퍼진 너비(px)"""
        x0, y0 = level.tile_center(c, self.r)
        for j in range(n):
            for i in range(n):
                ox = (i / (n - 1) - 0.5) * span
                oy = (0.5 - j / (n - 1)) * span
                stand('spike', x0 + ox, y0 + oy, w, h)