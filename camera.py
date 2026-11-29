"""원근 시점: 맵을 비스듬히 내려다보는 카메라 (게임 규칙과 좌표는 그대로, 그리는 위치만 바뀜)
- 월드 좌표(px)를 카메라 기준으로 원근 투영해서 화면 좌표로 바꿈: 멀리 있을수록 작고 위쪽에 보임
- 바닥·벽·구덩이·출구·나무통은 SDL_RenderGeometry 로 삼각형을 모아 그림 (타일 그림을 입히거나 색만 칠함)
- AI 그림(art.ok)이 있으면 그 그림을 입히고 층 테마 색으로 물들임, 없으면 코드로 그린 타일
- 캐릭터·아이템·이펙트는 draw_util.CAM 이 켜져 있으면 img_draw, Sheet.draw 가 알아서 투영함
- 어둠은 화면 기준으로 그림 (빛 위치만 투영해서 넘겨줌)"""
import math
import ctypes
import struct

import sdl2
import pico2d

import game_settings
import game_framework
import level
import server
import art
from game_settings import W, H, TILE, COLS, ROWS, HUD_Y
from draw_util import IMG, OFF, img_draw

try:
    from pico2d import pico2d as _pc            # pico2d 패키지 안의 실제 모듈 (renderer 가 여기 있음)
except ImportError:
    _pc = pico2d

TILT = math.radians(game_settings.VIEW_TILT)
COS_T, SIN_T = math.cos(TILT), math.sin(TILT)   # 매번 계산하지 않게 미리 구해 둠 (빠르게)
VIEW_C, VIEW_UP, VIEW_DOWN = 21, 16, 8          # 화면에 보일 수 있는 칸 범위: 카메라에서 좌우, 위(먼 쪽), 아래(가까운 쪽)
VTX = struct.Struct('<ffBBBBff')                # SDL_Vertex 하나 (위치 x, y, 색 r, g, b, a, 그림 좌표 u, v) = 20바이트
CENTER_Y = HUD_Y * 0.42                         # 주인공이 보이는 화면 높이 (맵 영역 가운데보다 조금 아래)
E = 0.01                                        # 타일 그림 가장자리를 살짝 안쪽만 써서 이음매를 숨김
UV = [(E, E), (1 - E, E), (1 - E, 1 - E), (E, 1 - E)]
NO_UV = [(0, 0), (0, 0), (0, 0)]                # 그림 없이 색만 칠하는 삼각형
PAD = 4                                         # 맵 바깥에 둘러 그릴 바위 두께 (칸): 가장자리에서도 빈 화면이 안 보이게
VOID_FADE = 5                                   # 바깥 심연의 가장 먼 줄 수: 점점 검게 해서 끝이 일자로 끊겨 보이지 않게
CUT_H = 0.35                                    # 맵 맨 아래 가장자리 벽 높이 (카메라 쪽이라 낮게)
CLIFF = 2.5                                     # 탑 바깥 심연의 깊이 (타일): 맵 바깥은 바닥보다 이만큼 아래
PARAPET = 0.4                                   # 맵 가장자리 낮은 돌 담 높이 (타일)
PIT_D = 1.3                                     # 구덩이 깊이 (타일)
SPIKE_L, SPIKE_S = 0.32, 0.09                   # 가시벽 가시의 길이, 밑동 반지름 (타일)
STEEL_TIP, STEEL_LIT, STEEL_DARK = (235, 238, 250), (175, 180, 200), (95, 98, 120)   # 가시 색
ARCH_W, ARCH_H, ARCH_D = 1.7, 2.3, 0.5          # 출구 아치 크기 (타일): 너비, 높이, 두께
PILLAR = 0.32                                   # 출구 기둥 굵기 (타일)
STEPS, STEP_D, STEP_H = 4, 0.22, 0.14           # 출구 계단 수, 한 칸의 깊이·높이 (타일)
IRON = (58, 58, 74)                             # 잠긴 출구 쇠창살 색
IRON_LIT = (128, 126, 150)                      # 쇠창살 밝은 부분 (창끝, 받침 윗면)
GATE_H = 1.0                                    # 옆 출구 쇠창살 높이 (타일)
STAIR_STEPS = 9                                 # 출구 계단 칸 수 (계단 세 칸에 나눠서)
STAIR_TOP_W = 2.2                               # 위쪽 출구 계단 그림 너비 (타일)
STAIR_SHADE = 0.6                               # 출구 계단 밝기: 0.6 = 벽 윗면과 같게, 1.0 = 바닥과 같게 (층 테마 색·보랏빛 조명도 같이 입힘)
STAIR_SIDE_Z = 0.55                             # 옆 계단 그림 바닥을 담 틈 칸의 어디에 맞출지 (0 = 위쪽 끝, 1 = 아래쪽 끝)
STAIR_FADE = 0.15                               # 위쪽 출구 계단 그림의 위쪽 이만큼(비율)은 위로 갈수록 투명하게 (계단 끝이 심연 속으로 사라지게)
TRIM_LOCK, TRIM_OPEN, TRIM_W = (190, 150, 255), (255, 215, 120), 0.07   # 출구 테두리 색 (잠김, 열림), 두께 (타일)
WOOD, BAND, LID = (122, 86, 64), (72, 68, 84), (138, 100, 74)   # 나무통 색: 몸통, 쇠테, 뚜껑
BARREL_LID = 0.25                               # AI 나무통 그림에서 위쪽 뚜껑 부분 비율 (몸통에는 그 아래만 감쌈)
WALL_TOP, WALL_FRONT, WALL_SIDE = 0.6, 0.42, 0.32   # 벽 밝기: 윗면, 앞면, 옆면 (바닥은 1.0이라 벽이 더 어두움)
RIM, RIM_W = (150, 138, 182), 0.0               # 벽 윗면 앞쪽 가장자리의 밝은 테두리 색, 두께 (0이면 안 그림)
AI_TILES = True                                 # True면 바닥·벽도 AI 그림, False면 예전 바닥·벽 (소품·구덩이·이펙트는 AI 그림)
TINTS = [(1.0, 1.0, 1.0), (0.75, 1.0, 0.82), (1.0, 0.74, 0.68),
         (0.74, 0.86, 1.0), (0.82, 0.66, 0.96)]  # 층 테마마다 AI 그림을 물들이는 색 (보라, 이끼, 불씨, 얼음, 심연)
AMBIENT = (0.92, 0.8, 1.0)                      # 게임 전체에 깔리는 은은한 보랏빛 조명 (AI 바닥·벽·구덩이·출구 돌에 곱함)
DECOR_SKULL, DECOR_CANDLE = 23, 9999            # 해골 더미, 촛대가 놓이는 드문 정도 (클수록 드묾, 촛대는 안 씀)
ABYSS_TOP = False                               # True면 맵 안 벽 윗면도 심연, False면 돌 (바깥 심연은 그대로)
ABYSS_DARK, ABYSS_LIT = (8, 4, 16), (46, 22, 80)       # 벽 윗면 심연 색: 가장 어두울 때, 일렁여 밝을 때
ABYSS_EDGE, ABYSS_EDGE_W = (110, 70, 180), 0.035       # 심연 가장자리의 가는 보랏빛 선 색, 두께 (타일)
MOTE_EVERY, MOTE_RISE, MOTE_A = 4, 1.2, 0.35           # 빛 알갱이가 나오는 벽 칸 간격, 떠오르는 높이 (타일), 밝기
CANDLE_LIGHT = 72                               # 촛불이 밝히는 반경 (px)
SKULL_S = 1.3                                   # 해골 더미 크기 (타일)
CANDLE_W, CANDLE_H = 22, 46                     # 촛대 크기 (px)
SPIKE_W, SPIKE_H = 64, 52                       # 올라온 바닥 가시 그림 크기 (px): 칸(32px)보다 크게
SPOTS = (0.25, 0.75)                            # 바닥 가시 칸 안의 가시 자리 (2 × 2)
UP_S, UP_H, RISE = 0.13, 0.6, 0.25              # 바닥 가시 밑동 반지름, 높이 (타일), 솟고 내려가는 데 걸리는 시간 (초)
PLATE_W, PLATE_STRETCH = 1.15, 1.25             # AI 바닥 가시 판 너비 (타일), 세로로 늘리는 비율 (카메라 각도에 맞춤)
HOLE, HOLE_COL = 0.1, (14, 10, 20)              # 가시 구멍 반지름 (타일), 색
cx = cz = 0.0                                   # 카메라가 보는 곳 (타일 단위, z는 아래쪽 줄일수록 큼)
_decor = (None, [], [])                         # (맵, 해골 자리, 촛대 자리): 층마다 한 번만 계산
_floor_eq = {}                                  # AI 바닥 그림 4종의 밝기 맞춤 배율 (한 번만 계산)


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
    return game_settings.VIEW_DIST + (cz - tz) * COS_T - th * SIN_T


def project_tile(tx, tz, th=0.0):
    """타일 좌표 (tx, tz, 높이 th) → 화면 좌표 (pico2d 기준: 아래에서 위로 y 증가), 타일 한 칸의 화면 크기(px)"""
    ppt = game_settings.VIEW_FOV / max(0.3, depth_of(tz, th))
    up = th * COS_T + (cz - tz) * SIN_T
    return W / 2 + (tx - cx) * ppt, CENTER_Y + up * ppt, ppt


def project(x, y, h=0.0):
    """월드 좌표(px) → 화면 좌표와 크기 배율 (평면 화면에서 1px이던 것이 몇 px로 보이는지)"""
    sx, sy, ppt = project_tile(x / TILE, (HUD_Y - y) / TILE, h / TILE)
    return sx, sy, ppt / TILE


def squash():
    """바닥에 놓인 원이 비스듬히 보일 때 세로로 눌리는 비율"""
    return math.sin(TILT)


def screen_to_tile(sx, sy):
    """화면 점 (pico2d 기준) → 그 점에 보이는 바닥의 타일 좌표 (tx, tz). 지평선보다 위면 None.
    project_tile 의 거꾸로 (높이 0인 바닥 기준): 어둠 칸 꼭짓점이 어느 바닥 칸인지 찾을 때 씀"""
    u = sy - CENTER_Y
    den = SIN_T * game_settings.VIEW_FOV - u * COS_T
    if den <= 0:
        return None
    d = u * game_settings.VIEW_DIST / den                   # 카메라가 보는 곳에서 먼 쪽으로 몇 칸
    ppt = game_settings.VIEW_FOV / (game_settings.VIEW_DIST + d * COS_T)
    return cx + (sx - W / 2) / ppt, cz - d


def screen_lights(lights):
    """빛 목록 (월드 x, y, 반경) → 화면 기준 빛 목록 (어둠 그리기용)"""
    out = []
    for lx, ly, rad in lights:
        sx, sy, k = project(lx, ly)
        out.append((sx, sy, rad * k))
    return out


def view_range():
    """화면에 보일 수 있는 칸 범위 (c0, c1, r0, r1): 카메라 둘레만 계산해서 그리는 양을 줄임 (맵 바깥 PAD 칸까지)"""
    return (max(-PAD, int(cx) - VIEW_C), min(COLS + PAD, int(cx) + VIEW_C + 1),
            max(-PAD, int(cz) - VIEW_UP), min(ROWS + PAD, int(cz) + VIEW_DOWN + 1))


def map_range():
    """화면에 보일 수 있는 맵 안 칸 범위 (c0, c1, r0, r1)"""
    c0, c1, r0, r1 = view_range()
    return max(0, c0), min(COLS, c1), max(0, r0), min(ROWS, r1)


def cell(c, r):
    """칸 글자 (맵 바깥은 벽으로 봄)"""
    if 0 <= c < COLS and 0 <= r < ROWS:
        return level.grid[r][c]
    return '#'


def solid(c, r):
    """벽처럼 높이가 있는 칸인지 (벽, 가시벽, 맵 바깥 바위)"""
    return cell(c, r) in '#S'


def is_void(c, r):
    """맵 바깥인지 (탑 바깥 심연)"""
    return not (0 <= c < COLS and 0 <= r < ROWS)


def is_rim(c, r):
    """맵 맨 가장자리 칸인지 (낮은 돌 담)"""
    return c == 0 or r == 0 or c == COLS - 1 or r == ROWS - 1


def ground(c, r):
    """칸 윗면의 높이 (타일): 탑 바깥 심연은 -CLIFF, 가장자리 담은 PARAPET, 안쪽 벽은 VIEW_WALL_H, 나머지 바닥은 0"""
    if is_void(c, r):
        return -CLIFF
    if level.grid[r][c] not in '#S':
        return 0.0
    if is_rim(c, r):
        return PARAPET
    return game_settings.VIEW_WALL_H


def wall_height(c, r):
    """벽 높이 (타일): ground 와 같음 (가장자리 담은 낮고, 안쪽 벽은 높음)"""
    return ground(c, r)


def wall_tex(c, r, part):
    """벽 칸에 입힐 그림 이름. part: 'top'(윗면) 또는 'face'(앞·옆면)"""
    if not (art.ok and AI_TILES):
        return 't_wall%d' % level.theme
    if part == 'face' and cell(c, r) == 'S':
        return 'a_spikewall'
    v = (c * 7 + r * 13) % 2
    return ('a_wtop%d' if part == 'top' else 'a_wfront%d') % v


def abyss_col(x, z):
    """벽 윗면·탑 바깥 한 점의 심연 색: 시간에 따라 보랏빛이 천천히 일렁임.
    층이 올라갈수록 밝을 때 색이 ABYSS_HIGH(밝은 보라)에 가까워짐 (꼭대기에 가까워질수록 빛에 가까워지는 느낌)"""
    k = 0.5 + 0.5 * math.sin(level.clock * 1.3 + x * 0.9 + z * 1.7)
    k *= k
    f = min(1.0, server.floor / game_settings.ABYSS_TOP_FLOOR)
    lit = tuple(a + (b - a) * f for a, b in zip(ABYSS_LIT, game_settings.ABYSS_HIGH))
    return tuple(a + (b - a) * k for a, b in zip(ABYSS_DARK, lit))


def abyss_motes(t):
    """벽 윗면 심연에서 작은 보랏빛 알갱이가 천천히 떠올랐다 사라짐 (어둠 위에서 부름: 어두운 곳에서도 희미하게 보임)"""
    glow, dot = IMG['glow_l'], IMG['px_lav']
    for r in range(max(-PAD, int(cz) - 16), min(ROWS + PAD, int(cz) + 8)):
        for c in range(max(-PAD, int(cx) - 14), min(COLS + PAD, int(cx) + 15)):
            if (c * 7 + r * 3) % MOTE_EVERY or not (is_void(c, r) or (ABYSS_TOP and solid(c, r))):
                continue
            p = (t * 0.35 + ((c * 13 + r * 29) % 17) / 17) % 1.0      # 0 → 1 로 떠오름
            x = c + 0.5 + 0.25 * math.sin(t * 0.8 + c)
            sx, sy, ppt = project_tile(x, r + 0.5, ground(c, r) + p * MOTE_RISE)
            a = math.sin(p * math.pi) * MOTE_A
            s = ppt / TILE
            glow.opacify(a * 0.6)
            glow.draw(sx + OFF[0], sy + OFF[1], 14 * s, 14 * s)
            dot.opacify(a * 1.6 if a < 0.6 else 1.0)
            dot.draw(sx + OFF[0], sy + OFF[1], 2 * s, 2 * s)
    glow.opacify(1.0)
    dot.opacify(1.0)


class Batch:
    """삼각형들을 모았다가 SDL_RenderGeometry 한 번으로 그림 (같은 타일 그림끼리, 또는 색만 칠하는 것끼리)"""

    def __init__(self):
        self.v, self.i = [], []

    def poly(self, corners, uv, shades, tris):
        """꼭짓점들(타일 좌표 tx, tz, th)을 투영해서 담음 (깊이와 화면 위치를 한 번에 계산).
        shades: 꼭짓점마다 밝기(0~1, AI 그림이면 층 테마 색으로 물듦) 또는 색 (r, g, b) / (r, g, b, a).
        색은 여기서 0~255 정수로 만들어 둠 (draw 에서 바로 묶어 넘기게)"""
        pts = []
        dist, fov = game_settings.VIEW_DIST, game_settings.VIEW_FOV
        for tx, tz, th in corners:
            dz = cz - tz
            depth = dist + dz * COS_T - th * SIN_T
            if depth < 0.3:
                return                                  # 카메라 뒤쪽은 그리지 않음
            ppt = fov / depth
            pts.append((W / 2 + (tx - cx) * ppt + OFF[0],
                        H - CENTER_Y - (th * COS_T + dz * SIN_T) * ppt - OFF[1]))   # SDL 은 위에서 아래로 y 증가
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        if max(xs) < 0 or min(xs) > W or max(ys) < 0 or min(ys) > H:
            return                                      # 화면 밖은 그리지 않음
        t = (tuple(a * b for a, b in zip(TINTS[level.theme % len(TINTS)], AMBIENT))
             if art.ok and AI_TILES else (1.0, 1.0, 1.0))           # 층 테마 색 × 보랏빛 조명
        n = len(self.v)
        for (sx, sy), (u, v), s in zip(pts, uv, shades):
            if isinstance(s, tuple):
                r, g, b = (max(0, min(255, int(ch))) for ch in s[:3])
                a = max(0, min(255, int(s[3]))) if len(s) > 3 else 255
            else:
                lv = 255 * max(0.0, min(1.0, s))
                r, g, b, a = int(lv * t[0]), int(lv * t[1]), int(lv * t[2]), 255
            self.v.append((sx, sy, r, g, b, a, u, v))
        self.i += [n + k for k in tris]

    def quad(self, corners, uv, shade):
        """사각형 하나 (화면에서 왼위, 오위, 오아래, 왼아래). shade: 밝기 하나, 또는 꼭짓점마다 4개 (목록)"""
        shades = shade if isinstance(shade, list) else [shade] * 4
        self.poly(corners, uv, shades, (0, 1, 2, 0, 2, 3))

    def draw(self, name=None):
        """name: 입힐 그림 이름 (None 이면 꼭짓점 색만 칠함). 꼭짓점을 바이트로 한꺼번에 묶어서 SDL 로 넘김 (빠르게)"""
        if not self.v:
            return
        n = len(self.v)
        verts = (sdl2.SDL_Vertex * n).from_buffer_copy(b''.join([VTX.pack(*p) for p in self.v]))
        idx = (ctypes.c_int * len(self.i))(*self.i)
        tex = IMG[name].texture if name else None
        if tex is None:
            sdl2.SDL_SetRenderDrawBlendMode(_pc.renderer, sdl2.SDL_BLENDMODE_BLEND)
        sdl2.SDL_RenderGeometry(_pc.renderer, tex, verts, n, idx, len(self.i))
        self.v, self.i = [], []


class Group:
    """그림 이름마다 Batch 를 하나씩 두고, 모았다가 한꺼번에 그림"""

    def __init__(self):
        self.b = {}

    def get(self, name):
        if name not in self.b:
            self.b[name] = Batch()
        return self.b[name]

    def draw(self):
        for name, b in self.b.items():
            b.draw(name)


def box3(b, x1, x2, z1, z2, h1, h2, tint=(1.0, 1.0, 1.0)):
    """네모 블록 하나에서 보이는 면만 담음: 옆면(카메라 쪽), 앞면, 윗면.
    tint: 색을 물들이는 비율 (r, g, b). AI 그림이면 보랏빛 조명도 같이 곱함"""
    amb = AMBIENT if art.ok and AI_TILES else (1.0, 1.0, 1.0)

    def col(s):
        return [tuple(255 * s * t * a for t, a in zip(tint, amb))] * 4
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


def spike_rise(c, r):
    """바닥 가시가 솟은 정도 0~1 (level.spikes_up 과 같은 주기). 올라올 때와 내려갈 때 RISE 초 동안 부드럽게"""
    t = game_settings.SPIKE_TIME
    p = (level.clock + ((c + r) % 2) * t) % (t * 2)
    if p >= t:
        return 0.0
    return max(0.0, min(1.0, p / RISE, (t - p) / RISE))


def draw_spike_plates():
    """바닥 가시 (AI 그림 4장): 판을 칸에 세워서 그리고, 솟은 정도에 따라 장을 고름 (먼 줄부터).
    바닥과 함께 캐릭터보다 먼저 그려서, 판 위에 선 캐릭터의 발이 가려지지 않게 함"""
    img = IMG['a_spike0']
    w = PLATE_W * TILE
    h = w * img.h / img.w * PLATE_STRETCH
    c0, c1, r0, r1 = map_range()                    # 화면에 보일 수 있는 칸만
    for r in range(r0, r1):
        for c in range(c0, c1):
            if level.grid[r][c] != '^':
                continue
            k = spike_rise(c, r)
            f = 0 if k <= 0 else (1 if k < 0.34 else (2 if k < 0.67 else 3))
            x, y = level.tile_center(c, r)
            stand('a_spike%d' % f, x, y - TILE / 2, w, h)


def up_spike(b, x, z, hgt):
    """바닥에서 위로 솟은 가시 하나: 십자로 겹친 삼각형 두 장 (옆을 보는 날 먼저, 앞을 보는 날 나중)"""
    s = UP_S
    tip = (x, z, hgt)
    b.poly([(x, z - s, 0), (x, z + s, 0), tip], NO_UV, [STEEL_DARK, STEEL_DARK, STEEL_TIP], (0, 1, 2))
    b.poly([(x - s, z, 0), (x + s, z, 0), tip], NO_UV, [STEEL_DARK, STEEL_LIT, STEEL_TIP], (0, 1, 2))


def decor():
    """해골 더미, 촛대 자리 (층마다 한 번만 계산). 촛대는 위쪽이 벽인 바닥에만, 시작 위치와 출구 근처는 비움"""
    global _decor
    if _decor[0] is level.grid:
        return _decor[1], _decor[2]
    skulls, candles = [], []
    sc, sr = level.cell_of(*level.start)
    ec, er = level.cell_of(*level.exit_pos)
    f = server.floor * 7
    for r in range(1, ROWS - 1):
        for c in range(1, COLS - 1):
            if level.grid[r][c] != '.' or abs(c - sc) + abs(r - sr) < 3 or abs(c - ec) + abs(r - er) < 2:
                continue
            if cell(c, r - 1) == '#' and (c * 37 + r * 91 + f) % DECOR_CANDLE == 0:
                candles.append((c, r))
            elif (c * 73 + r * 151 + f) % DECOR_SKULL == 0:
                skulls.append((c, r))
    _decor = (level.grid, skulls, candles)
    return skulls, candles


def candle_lights(t):
    """촛대 불빛 (월드 x, y, 반경): 어둠에 더하는 작은 빛, 살짝 일렁임"""
    if not art.ok:
        return []
    out = []
    for c, r in decor()[1]:
        x, y = level.tile_center(c, r)
        out.append((x, y + 14, CANDLE_LIGHT * (1 + 0.06 * math.sin(t * 7 + c))))
    return out


def candle_glows(t):
    """촛불 자리에 부드러운 따뜻한 빛 번짐을 덧그림 (어둠 위에서 부름: 네모난 어둠 칸이 덜 보이게)"""
    if not art.ok:
        return
    for c, r in decor()[1]:
        x, y = level.tile_center(c, r)
        k = 1 + 0.06 * math.sin(t * 7 + c)
        img_draw('glow_y', x, y + 14, CANDLE_LIGHT * 2.2 * k, CANDLE_LIGHT * 2.2 * k, 0.16)
        img_draw('glow_y', x, y + 20, 22, 22, 0.55 + 0.15 * math.sin(t * 9 + c))   # 불꽃


def floor_name(c, r):
    """칸마다 바닥에 입힐 그림 이름 (벽·가시벽·구덩이 칸은 None: 따로 그림)"""
    ch = level.grid[r][c]
    if ch in '#SO':
        return None
    if art.ok and AI_TILES:
        return 'a_floor%d' % (((c // 2) * 5 + (r // 2) * 11) % 4)
    if ch == '^':
        return 't_fdown%d' % level.theme
    return 't_floor%d%s' % (level.theme, 'b' if (c * 7 + r * 13) % 11 == 0 else 'a')


def floor_shade(name):
    """AI 바닥 그림 4종의 밝기를 가장 어두운 것에 맞추는 배율 (그림마다 밝기가 달라 2×2칸 경계가 네모 줄처럼 보이지 않게).
    처음 한 번만 escape_assets 의 그림 평균 색으로 계산. 코드로 그린 타일이면 1.0"""
    if not _floor_eq and art.ok and AI_TILES:
        lum = {}
        for i in range(4):
            n = 'a_floor%d' % i
            c = art._avg_color([n])
            lum[n] = 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2] if c else 0.0
        lo = min((v for v in lum.values() if v > 0), default=0.0)
        for n, v in lum.items():
            _floor_eq[n] = lo / v if v > 0 and lo > 0 else 1.0
    return _floor_eq.get(name, 1.0)


def floor_uv(c, r):
    """AI 바닥 그림 한 칸은 게임 타일 2 × 2 를 덮음: 이 타일이 쓰는 4분의 1 영역 (코드 타일이면 전체)"""
    if not (art.ok and AI_TILES):
        return UV
    u0, v0 = (c % 2) * 0.5, (r % 2) * 0.5
    return [(u0 + E, v0 + E), (u0 + 0.5 - E, v0 + E), (u0 + 0.5 - E, v0 + 0.5 - E), (u0 + E, v0 + 0.5 - E)]


def draw_pits():
    """구덩이: 바닥보다 PIT_D 만큼 꺼진 밑바닥 + 안쪽 벽 (위는 밝고 아래로 갈수록 거의 검게).
    바닥보다 먼저 그려서, 앞쪽 바닥이 구덩이 안쪽을 자연스럽게 가리게 함"""
    bottom, walls = Batch(), Batch()
    d = -PIT_D
    c0, c1, r0, r1 = map_range()                    # 화면에 보일 수 있는 칸만
    for r in range(r0, r1):
        for c in range(c0, c1):
            if level.grid[r][c] != 'O':
                continue
            bottom.quad([(c, r, d), (c + 1, r, d), (c + 1, r + 1, d), (c, r + 1, d)], UV, 0.15)
            if cell(c, r - 1) != 'O':                      # 안쪽 위쪽 벽 (정면으로 보임)
                walls.quad([(c, r, 0), (c + 1, r, 0), (c + 1, r, d), (c, r, d)], UV, [1.0, 1.0, 0.08, 0.08])
            if cell(c - 1, r) != 'O' and cx > c:           # 안쪽 왼쪽 벽 (카메라가 오른쪽에 있을 때 보임)
                walls.quad([(c, r, 0), (c, r + 1, 0), (c, r + 1, d), (c, r, d)], UV, [0.7, 0.7, 0.05, 0.05])
            if cell(c + 1, r) != 'O' and cx < c + 1:       # 안쪽 오른쪽 벽 (카메라가 왼쪽에 있을 때 보임)
                walls.quad([(c + 1, r + 1, 0), (c + 1, r, 0), (c + 1, r, d), (c + 1, r + 1, d)],
                           UV, [0.7, 0.7, 0.05, 0.05])
    bottom.draw('a_pit' if art.ok else 't_pit')
    walls.draw('a_pitrim' if art.ok else 't_wall%d' % level.theme)


def draw_void():
    """탑 바깥 심연: 맵 둘레를 바닥보다 CLIFF 만큼 아래에 일렁이는 어둠으로 깔기 (바닥보다 먼저 그림).
    맵 바깥 PAD 칸에서 멈추지 않고 화면에 보일 수 있는 끝까지 그리고, 가장 먼 VOID_FADE 줄은 점점 검게 함.
    꼭짓점 색은 한 번만 계산해서 이웃 칸이 같이 씀"""
    b = Batch()
    d = -CLIFF
    c0, c1 = int(cx) - VIEW_C, int(cx) + VIEW_C + 1
    r0, r1 = int(cz) - VIEW_UP, int(cz) + VIEW_DOWN + 1
    cols = {}

    def at(x, z):
        k = (x, z)
        if k not in cols:
            f = max(0.0, min(1.0, (z - r0) / VOID_FADE))
            cols[k] = tuple(v * f for v in abyss_col(x, z))
        return cols[k]
    for r in range(r0, r1):
        for c in range(c0, c1):
            if not is_void(c, r):
                continue
            b.quad([(c, r, d), (c + 1, r, d), (c + 1, r + 1, d), (c, r + 1, d)], UV,
                   [at(c, r), at(c + 1, r), at(c + 1, r + 1), at(c, r + 1)])
    b.draw()


def draw_floor():
    """바닥: 구덩이를 먼저 그리고, 칸마다 사각형 하나 (같은 그림끼리 묶어서 그림).
    바닥 가시는 AI 가시 그림이 있으면 판 그림을, 없으면 가시 구멍 4개(색만)를 그림. 해골 더미는 바닥에 눕혀서 깔기"""
    draw_void()
    draw_pits()
    floors, holes = Group(), Batch()
    c0, c1, r0, r1 = map_range()                    # 화면에 보일 수 있는 칸만
    for r in range(r0, r1):
        for c in range(c0, c1):
            name = floor_name(c, r)
            if not name:
                continue
            floors.get(name).quad([(c, r, 0), (c + 1, r, 0), (c + 1, r + 1, 0), (c, r + 1, 0)],
                                  floor_uv(c, r), floor_shade(name))
            if art.ok and AI_TILES and not art.spike_ok and level.grid[r][c] == '^':
                for oz in SPOTS:
                    for ox in SPOTS:
                        x, z, k = c + ox, r + oz, HOLE
                        holes.quad([(x - k, z - k, 0), (x + k, z - k, 0), (x + k, z + k, 0), (x - k, z + k, 0)],
                                   UV, [HOLE_COL] * 4)
    floors.draw()
    holes.draw()
    if not art.ok:
        return
    skulls = Batch()
    for c, r in decor()[0]:
        k = SKULL_S / 2
        skulls.quad([(c + 0.5 - k, r + 0.5 - k, 0), (c + 0.5 + k, r + 0.5 - k, 0),
                     (c + 0.5 + k, r + 0.5 + k, 0), (c + 0.5 - k, r + 0.5 + k, 0)], UV, 0.9)
    skulls.draw('a_skull')
    if art.spike_ok:
        draw_spike_plates()


def draw_exit(c, r):
    """출구: 아치 앞(카메라 쪽)에서 아치까지 올라가는 계단과, 계단 꼭대기에서 이어지는 아치 안쪽 통로.
    아치 가장자리에 빛나는 테두리 (잠기면 보라, 열리면 금색).
    열쇠가 없으면 아치가 쇠창살로 잠겨 있고, 열쇠를 들면 창살이 사라지고 계단이 금빛으로 물들며 통로에서 빛이 남"""
    x1, x2 = c + 0.5 - ARCH_W / 2, c + 0.5 + ARCH_W / 2
    z1, z2 = r + 0.5 - ARCH_D / 2, r + 0.5 + ARCH_D / 2
    top = ARCH_H * 0.78                                         # 통로 위쪽 (위를 잇는 돌 아래)
    ix1, ix2 = x1 + PILLAR, x2 - PILLAR                         # 통로 안쪽 가로 범위
    land = STEPS * STEP_H                                       # 계단 꼭대기 = 아치 안 바닥 높이
    opened = server.has_key
    tint = (1.25, 1.05, 0.7) if opened else (0.8, 0.8, 0.9)     # 열리면 계단이 금빛으로 물듦
    glow = (255, 210, 120) if opened else (40, 26, 70)
    trim = TRIM_OPEN if opened else TRIM_LOCK
    stone_tex = 'a_wfront0' if art.ok and AI_TILES else 't_wall%d' % level.theme
    step_tex = 'a_wtop1' if art.ok and AI_TILES else stone_tex
    back = Batch()                                              # 아치 안쪽 통로: 열리면 빛, 잠기면 어둠
    back.quad([(ix1, z1, top), (ix2, z1, top), (ix2, z1, land), (ix1, z1, land)], UV, [glow] * 4)
    back.draw()
    stone = Batch()
    box3(stone, ix1, ix2, z1, z2, 0, land, tint)                # 아치 안 바닥 (계단 꼭대기)
    box3(stone, x1, ix1, z1, z2, 0, ARCH_H)                     # 왼쪽 기둥
    box3(stone, ix2, x2, z1, z2, 0, ARCH_H)                     # 오른쪽 기둥
    box3(stone, x1, x2, z1, z2, top, ARCH_H)                    # 위를 잇는 돌
    stone.draw(stone_tex)
    w = TRIM_W
    frame = Batch()                                             # 아치 앞면 테두리: 안쪽 가장자리 세 줄 + 맨 위 한 줄
    frame.quad([(ix1 - w, z2, top), (ix1, z2, top), (ix1, z2, land), (ix1 - w, z2, land)], UV, [trim] * 4)
    frame.quad([(ix2, z2, top), (ix2 + w, z2, top), (ix2 + w, z2, land), (ix2, z2, land)], UV, [trim] * 4)
    frame.quad([(ix1 - w, z2, top + w), (ix2 + w, z2, top + w), (ix2 + w, z2, top), (ix1 - w, z2, top)],
               UV, [trim] * 4)
    frame.quad([(x1, z2, ARCH_H), (x2, z2, ARCH_H), (x2, z2, ARCH_H - w), (x1, z2, ARCH_H - w)], UV, [trim] * 4)
    frame.draw()
    if not opened:
        bars = Batch()                                          # 잠겨 있으면 쇠창살 (세로 5개, 가로 2개)
        for i in range(5):
            bx = ix1 + (ix2 - ix1) * (i + 0.5) / 5
            bars.quad([(bx - 0.03, z2, top), (bx + 0.03, z2, top), (bx + 0.03, z2, land), (bx - 0.03, z2, land)],
                      UV, [IRON] * 4)
        for k in (0.35, 0.75):
            hh = land + (top - land) * k
            bars.quad([(ix1, z2, hh + 0.04), (ix2, z2, hh + 0.04), (ix2, z2, hh - 0.04), (ix1, z2, hh - 0.04)],
                      UV, [IRON] * 4)
        bars.draw()
    stairs = Batch()
    for i in range(STEPS):                                      # 아치 쪽(높은 계단)부터 앞쪽(낮은 계단) 순서로
        box3(stairs, ix1, ix2, z2 + i * STEP_D, z2 + (i + 1) * STEP_D, 0, (STEPS - i) * STEP_H, tint)
    stairs.draw(step_tex)


def draw_stairs(c, r):
    """출구 계단의 한 칸 (줄마다 WallRow 가 부름): 맨 아래 칸(E)에서 위쪽 두 칸(U)까지 STAIR_STEPS 칸으로 올라가는 돌계단.
    꼭대기 칸 뒤에는 어두운 입구가 뚫린 돌 문간, 잠겨 있으면 맨 아래에 쇠창살"""
    ec, er = level.cell_of(*level.exit_pos)
    part = er - r                                               # 0: 맨 아래 칸, 1·2: 위쪽 칸
    per = STAIR_STEPS // 3
    hs = game_settings.EXIT_STAIR_H / STAIR_STEPS               # 계단 한 칸 높이
    ds = 1.0 / per                                              # 계단 한 칸 깊이
    tint = (1.0, 0.95, 0.85) if server.has_key else (0.85, 0.85, 0.95)
    face_tex, top_tex = wall_tex(c, r, 'face'), wall_tex(c, r, 'top')
    x1, x2 = c + 0.06, c + 0.94
    if part == 2:                                               # 꼭대기 뒤 돌 문간 + 어두운 입구 (계단보다 먼저)
        top = game_settings.EXIT_STAIR_H
        gate = Batch()
        box3(gate, c - 1.0, c + 2.0, r - 0.5, r, 0, top + 0.9)        # 가로 3칸짜리 높은 돌벽에 입구가 뚫린 모양
        gate.draw(face_tex)
        dark = Batch()
        dark.quad([(c + 0.12, r, top + 0.85), (c + 0.88, r, top + 0.85), (c + 0.88, r, top), (c + 0.12, r, top)],
                  UV, [(10, 6, 18)] * 4)
        dark.draw()
    steps = Batch()
    for s in reversed(range(per * part, per * part + per)):    # 이 칸의 계단: 위쪽(높은) 계단부터
        za, zb = er + 1 - (s + 1) * ds, er + 1 - s * ds
        box3(steps, x1, x2, za, zb, 0, (s + 1) * hs, tint)
    steps.draw(top_tex)
    if part == 0 and not server.has_key:                        # 잠겨 있으면 계단 아래 쇠창살
        bars = Batch()
        z, hb = er + 1, 0.9
        for i in range(5):
            bx = x1 + (x2 - x1) * (i + 0.5) / 5
            bars.quad([(bx - 0.03, z, hb), (bx + 0.03, z, hb), (bx + 0.03, z, 0), (bx - 0.03, z, 0)], UV, [IRON] * 4)
        for hh in (0.3, 0.7):
            bars.quad([(x1, z, hh + 0.04), (x2, z, hh + 0.04), (x2, z, hh - 0.04), (x1, z, hh - 0.04)],
                      UV, [IRON] * 4)
        bars.draw()


def draw_exit_sprite(c, r):
    """출구 계단 (AI 그림): 위쪽 담 틈 칸(E)의 맵 쪽 끝에서 화면 위로 세워 그림 (계단이 틈 칸을 덮음).
    잠기면 계단 아래 쇠창살 그림, 열쇠를 들면 열린 그림. 층 테마 색·보랏빛 조명을 STAIR_SHADE 밝기로 입힘.
    위쪽 STAIR_FADE 만큼은 위로 갈수록 투명해져서 계단 끝이 보이지 않고 심연 속으로 사라짐"""
    if not art.stairs_ok:
        return
    img = IMG['a_stair%d' % (1 if server.has_key else 0)]
    w = STAIR_TOP_W * TILE
    h = w * img.h / img.w
    sx, sy, k = project((c + 0.5) * TILE, HUD_Y - (r + 1) * TILE)
    t = TINTS[level.theme % len(TINTS)] if art.ok and AI_TILES else (1.0, 1.0, 1.0)
    rgb = [int(255 * STAIR_SHADE * a * b) for a, b in zip(AMBIENT, t)]
    x1, x2 = sx - w * k / 2 + OFF[0], sx + w * k / 2 + OFF[0]
    yb = H - sy - OFF[1]                                        # SDL 은 위에서 아래로 y 증가: 계단 아래쪽
    yt = yb - h * k                                             # 계단 위쪽 끝
    ym = yt + h * k * STAIR_FADE                                # 여기부터 위로 갈수록 투명해짐
    pts = [(x1, yt, 0, 0.0, 0.0), (x2, yt, 0, 1.0, 0.0),
           (x1, ym, 255, 0.0, STAIR_FADE), (x2, ym, 255, 1.0, STAIR_FADE),
           (x1, yb, 255, 0.0, 1.0), (x2, yb, 255, 1.0, 1.0)]
    data = b''.join([VTX.pack(x, y, rgb[0], rgb[1], rgb[2], a, u, v) for x, y, a, u, v in pts])
    verts = (sdl2.SDL_Vertex * 6).from_buffer_copy(data)
    idx = (ctypes.c_int * 12)(0, 1, 3, 0, 3, 2, 2, 3, 5, 2, 5, 4)
    sdl2.SDL_SetTextureBlendMode(img.texture, sdl2.SDL_BLENDMODE_BLEND)
    sdl2.SDL_RenderGeometry(_pc.renderer, img.texture, verts, 6, idx, 12)

def draw_side_gate(x, r):
    """옆 출구의 쇠창살: 담 틈 칸(r)을 담 줄 방향(위아래)으로 막는 창살. 세로 창살 6개 + 창끝 + 가로 받침 두 줄 (먼 쪽부터)"""
    b = Batch()
    n = 6
    for i in range(n):                                          # 세로 창살 (위쪽 = 먼 쪽부터)
        z = r + 0.08 + 0.84 * i / (n - 1)
        b.quad([(x - 0.03, z, GATE_H), (x + 0.03, z, GATE_H), (x + 0.03, z, 0), (x - 0.03, z, 0)], UV, [IRON] * 4)
        b.poly([(x - 0.05, z, GATE_H), (x + 0.05, z, GATE_H), (x, z, GATE_H + 0.14)],
               NO_UV, [IRON, IRON, IRON_LIT], (0, 1, 2))      # 창끝
    for hh in (GATE_H * 0.3, GATE_H * 0.75):                    # 가로 받침: 옆면 + 윗면
        b.quad([(x, r + 0.05, hh + 0.05), (x, r + 0.95, hh + 0.05), (x, r + 0.95, hh - 0.05), (x, r + 0.05, hh - 0.05)],
               UV, [IRON] * 4)
        b.quad([(x - 0.04, r + 0.05, hh + 0.05), (x + 0.04, r + 0.05, hh + 0.05),
                (x + 0.04, r + 0.95, hh + 0.05), (x - 0.04, r + 0.95, hh + 0.05)], UV, [IRON_LIT] * 4)
    b.draw()


def draw_barrel(bx, bz, rad, h, n=10):
    """나무통: 몸통을 n 조각으로 둘러 세운 원통 + 둥근 뚜껑 (오른쪽이 밝음).
    AI 그림이 있으면 몸통에 AI 나무통 그림을 감싸고, 없으면 나무색 + 쇠테 두 줄. 카메라 쪽 조각만, 먼 조각부터"""
    body = Batch()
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
        side = [(p1[0], p1[1], h), (p2[0], p2[1], h), (p2[0], p2[1], 0), (p1[0], p1[1], 0)]
        if art.ok:                                              # 그림의 왼쪽~오른쪽을 원통 둘레에 펼쳐 붙임
            u1, u2 = 0.5 + 0.5 * math.cos(a1), 0.5 + 0.5 * math.cos(a2)
            body.quad(side, [(u1, BARREL_LID), (u2, BARREL_LID), (u2, 1 - E), (u1, 1 - E)],
                      [(255 * lit, 255 * lit, 255 * lit)] * 4)
            continue
        body.quad(side, UV, [tuple(v * lit for v in WOOD)] * 4)
        for t1, t2 in ((0.22, 0.32), (0.68, 0.78)):            # 쇠테 두 줄
            body.quad([(p1[0], p1[1], h * t2), (p2[0], p2[1], h * t2), (p2[0], p2[1], h * t1), (p1[0], p1[1], h * t1)],
                      UV, [tuple(v * lit for v in BAND)] * 4)
    body.draw('a_barrel' if art.ok else None)
    lid = Batch()                                               # 뚜껑: 가운데에서 둘레로 부채꼴
    pts = [(bx, bz, h)]
    uvs = [(0.5, BARREL_LID / 2)]                               # AI 그림의 뚜껑 타원 가운데
    for i in range(n):
        a = math.tau * i / n
        pts.append((bx + math.cos(a) * rad, bz + math.sin(a) * rad, h))
        uvs.append((0.5 + 0.48 * math.cos(a), BARREL_LID / 2 + BARREL_LID * 0.48 * math.sin(a)))
    tris = [k for i in range(n) for k in (0, 1 + i, 1 + (i + 1) % n)]
    if art.ok:                                                  # AI 나무통 그림의 윗부분(뚜껑 타원)을 그대로 입힘
        lid.poly(pts, uvs, [(255, 255, 255)] * (n + 1), tris)
        lid.draw('a_barrel')
        return
    cols = [tuple(min(255, v * 1.15) for v in LID)] + [LID] * n
    lid.poly(pts, [(0, 0)] * (n + 1), cols, tris)
    lid.draw()

def stand(name, x, y, w, h, lift=0.0):
    """세워서 그리기: 바닥 (x, y)에서 lift(px) 높이에 아래쪽을 붙이고 화면에서 위로 h 만큼 (기둥, 촛대, 바닥 가시)"""
    sx, sy, k = project(x, y, lift)
    IMG[name].draw(sx + OFF[0], sy + h * k / 2 + OFF[1], w * k, h * k)


class WallRow:
    """한 줄의 벽·가시벽 블록과 나무통·기둥·출구·바닥 가시·촛대.
    캐릭터 레이어에 넣어서, 줄 가운데보다 위(뒤)에 있는 캐릭터는 이 줄의 벽에 가려지게 함"""

    def __init__(self, r):
        self.r = r
        self.y = HUD_Y - r * TILE - TILE / 2       # 캐릭터 레이어 앞뒤 정렬용 (줄 가운데)

    def update(self):
        pass

    def draw(self):
        r = self.r
        c0, c1, r0, r1 = map_range()
        if not r0 <= r < r1:                        # 맵 바깥 줄이나 화면에 안 보이는 줄은 그리지 않음
            return
        cols = sorted((c for c in range(c0, c1) if solid(c, r)), key=lambda c: -abs(c + 0.5 - cx))
        faces, tops, abyss, steel = Group(), Group(), Batch(), Batch()   # 앞·옆면(돌), 담 윗면(돌), 벽 윗면(심연), 선·가시
        e = ABYSS_EDGE_W
        for c in cols:                                             # 화면 가운데에서 먼 벽부터
            h = ground(c, r)
            left, right, front = ground(c - 1, r), ground(c + 1, r), ground(c, r + 1)   # 옆·앞 칸이 낮으면 그 차이만큼 면
            face = faces.get(wall_tex(c, r, 'face'))

            def shade(low, s):                                     # 바닥 아래(절벽)로 내려가는 면은 아래로 갈수록 어둡게
                return s if low >= 0 else [s, s, 0.08, 0.08]
            if c > cx and left < h:                                # 왼쪽 옆면 (카메라보다 오른쪽 벽)
                face.quad([(c, r, h), (c, r + 1, h), (c, r + 1, left), (c, r, left)], UV, shade(left, WALL_SIDE))
            if c + 1 < cx and right < h:                           # 오른쪽 옆면 (카메라보다 왼쪽 벽)
                face.quad([(c + 1, r + 1, h), (c + 1, r, h), (c + 1, r, right), (c + 1, r + 1, right)],
                          UV, shade(right, WALL_SIDE))
            if front < h:                                          # 앞면 (아래쪽 담은 바깥 심연까지 절벽으로)
                face.quad([(c, r + 1, h), (c + 1, r + 1, h), (c + 1, r + 1, front), (c, r + 1, front)],
                          UV, shade(front, WALL_FRONT))
            top = [(c, r, h), (c + 1, r, h), (c + 1, r + 1, h), (c, r + 1, h)]
            if is_rim(c, r) or not ABYSS_TOP:                      # 돌 윗면 (가장자리 담, 그리고 ABYSS_TOP 이 꺼져 있으면 안쪽 벽도)
                tops.get(wall_tex(c, r, 'top')).quad(top, UV, WALL_TOP)
            else:                                                  # 안쪽 벽: 일렁이는 심연 윗면 + 가장자리 보랏빛 선
                abyss.quad(top, UV, [abyss_col(x, z) for x, z, _ in top])
                edge = [ABYSS_EDGE] * 4
                if front < h:
                    steel.quad([(c, r + 1 - e, h), (c + 1, r + 1 - e, h), (c + 1, r + 1, h), (c, r + 1, h)], UV, edge)
                if ground(c, r - 1) < h:
                    steel.quad([(c, r, h), (c + 1, r, h), (c + 1, r + e, h), (c, r + e, h)], UV, edge)
                if left < h:
                    steel.quad([(c, r, h), (c + e, r, h), (c + e, r + 1, h), (c, r + 1, h)], UV, edge)
                if right < h:
                    steel.quad([(c + 1 - e, r, h), (c + 1, r, h), (c + 1, r + 1, h), (c + 1 - e, r + 1, h)], UV, edge)
            if cell(c, r) == 'S':
                face_spikes(steel, c, r, h)
        faces.draw()
        tops.draw()
        abyss.draw()
        steel.draw()                                               # 심연 가장자리 선, 옆으로 튀어나온 가시
        candles = decor()[1] if art.ok else []
        for c in range(c0, c1):                                    # 나무통·기둥, 출구, 바닥 가시(도형), 촛대
            ch = level.grid[r][c]
            x, y = level.tile_center(c, r)
            if ch == 'B':
                s = 0.8 + ((c * 31 + r * 17) % 4) * 0.1          # 통마다 크기가 조금씩 다름
                if art.ok and (c * 31 + r * 17) % 3 == 0:          # 셋 중 하나는 부서진 기둥
                    img_draw('shadow', x, y - 8, 30, 9, 0.8)
                    stand('a_pillar', x, y - 14, 30, 38)
                else:
                    img_draw('shadow', x, y - 6, 34 * s, 10 * s, 0.8)
                    draw_barrel(c + 0.5, r + 0.5, 0.38 * s, 0.95 * s)
            elif ch == 'E':                                        # 출구 계단 (담 다음에 그려서 계단이 담 위로 보임)
                draw_exit_sprite(c, r)                             # 가장자리 담 틈에서 바깥으로 올라가는 계단
            elif ch == '^' and not art.spike_ok:
                k = spike_rise(c, r)
                if k > 0:
                    self.draw_up_spikes(c, k)                      # 구멍에서 솟은 입체 가시 2 × 2
            elif (c, r) in candles:
                stand('a_candle', x, y + 6, CANDLE_W, CANDLE_H)    # 벽 앞 촛대 (지금은 안 씀)

    def draw_spikes(self, c, n, span, w, h):
        """바닥 칸 위에 가시를 n × n 개 세워서 그림 (먼 줄부터). span = 가시가 퍼진 너비(px)"""
        x0, y0 = level.tile_center(c, self.r)
        for j in range(n):
            for i in range(n):
                ox = (i / (n - 1) - 0.5) * span
                oy = (0.5 - j / (n - 1)) * span
                stand('spike', x0 + ox, y0 + oy, w, h)

    def draw_up_spikes(self, c, k):
        """바닥 가시 칸에서 위로 솟은 입체 가시 2 × 2 (먼 줄부터). k: 솟은 정도 0~1"""
        b = Batch()
        for oz in SPOTS:
            for ox in SPOTS:
                up_spike(b, c + ox, self.r + oz, UP_H * k)
        b.draw()