import math
import struct
import ctypes

import sdl2

try:
    from pico2d import pico2d as _pc               # pico2d 패키지 안의 실제 모듈 (renderer 가 여기 있음)
except ImportError:
    import pico2d as _pc

VTX = struct.Struct('<ffBBBBff')                   # SDL_Vertex 하나 (위치 x, y, 색 r, g, b, a, 그림 좌표 u, v)
_grid = None                                       # 어둠 격자 삼각형 번호 (한 번만 만듦)
ASC_LIGHT_END = 0.6                                # 출구 계단을 이만큼(0~1) 올라가면 주인공 빛이 다 꺼짐
ASC_BLACK = (0.35, 0.85)                           # 출구 계단에서 화면이 검게 덮이기 시작하는 곳, 완전히 검어지는 곳 (0~1)
SHADOW_UP = 1                                      # 벽 그림자: 빛을 받은 벽의 위쪽(먼 쪽) 이만큼 칸도 밝게 (벽 앞면·윗면이 화면에서 그 칸 자리에 그려짐)
_lit = (None, set())                               # 벽 그림자: (주인공 칸·빛 반경·맵, 주인공 빛이 닿는 칸들). 주인공이 다른 칸으로 가면 다시 계산

import game_framework
import game_settings
import server
import level
import draw_util
import camera
from game_settings import W, H, HUD_Y, CELL, LIGHT_CORE
from draw_util import box, img_draw, OFF


def lit_cells(p, rad):
    """주인공 빛이 닿는 칸들 (벽에 막히지 않은 바닥 + 그 바닥에 붙은 벽 + 그 벽 바로 위쪽 칸).
    주인공 칸이나 빛 반경(칸 수)이 바뀔 때만 다시 계산 (빠르게)"""
    global _lit
    pc, pr = level.cell_of(p.x, p.y)
    n = int(rad / game_settings.TILE) + 1
    key = (pc, pr, n, id(level.grid))
    if _lit[0] == key:
        return _lit[1]
    out = set()
    for r in range(max(0, pr - n), min(game_settings.ROWS, pr + n + 1)):
        for c in range(max(0, pc - n), min(game_settings.COLS, pc + n + 1)):
            if level.grid[r][c] in '#S':
                continue
            x, y = level.tile_center(c, r)
            if level.can_see(p.x, p.y, x, y):
                out.add((c, r))
    for c, r in list(out):                                       # 빛을 받은 바닥에 붙은 벽도 밝게 (벽 면이 보이게)
        for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            wc, wr = c + dc, r + dr
            if 0 <= wc < game_settings.COLS and 0 <= wr < game_settings.ROWS and level.grid[wr][wc] in '#S':
                for k in range(SHADOW_UP + 1):
                    out.add((wc, wr - k))
    _lit = (key, out)
    return out


def shade_fn(p, rad):
    """어둠 칸 꼭짓점(화면 점)이 주인공 빛을 받는지 알려 주는 함수: 그 점에 보이는 바닥 칸이 빛이 닿는 칸이면 True"""
    cells = lit_cells(p, rad)

    def lit(sx, sy):
        t = camera.screen_to_tile(sx, sy)
        return t is not None and (math.floor(t[0]), math.floor(t[1])) in cells
    return lit


def draw_dust(p, rad, t, cells):
    """빛 속 먼지 (어둠 위에 그림): 주인공 빛 안의 바닥 칸 몇 개에 하나씩 작은 먼지가 천천히 떠다니며 반짝임.
    빛 가운데일수록 밝고 가장자리로 갈수록 사라짐. 벽 그림자가 켜져 있으면 빛이 닿는 칸에만"""
    tile = game_settings.TILE
    pc, pr = level.cell_of(p.x, p.y)
    n = int(rad / tile) + 1
    for r in range(pr - n, pr + n + 1):
        for c in range(pc - n, pc + n + 1):
            h = (c * 73 + r * 151) % 97
            if h % game_settings.DUST_N or (cells is not None and (c, r) not in cells):
                continue
            x = (c + 0.5) * tile + math.sin(t * 0.4 + h) * tile * 0.6
            y = game_settings.HUD_Y - (r + 0.5) * tile + math.sin(t * 0.3 + h * 1.7) * tile * 0.6 + 20
            d = math.hypot(x - p.x, y - p.y - 20) / rad
            if d >= 1.0:
                continue
            a = game_settings.DUST_A * (1 - d) * (0.5 + 0.5 * math.sin(t * 2.0 + h))   # 가운데일수록 밝고, 천천히 반짝임
            img_draw('glow_y', x, y, 6, 6, a)
            img_draw('px_white', x, y, 2, 2, a)


def draw_darkness(lights, squash=1.0, shade=None):
    """화면을 CELL 간격 격자로 나눠서, 격자 점마다 빛들을 기준으로 어둠의 진하기를 정하고
    SDL_RenderGeometry 한 번으로 그림 (점 사이는 부드럽게 이어짐).
    lights: [(x, y, 반경), ...]  빛 가운데(LIGHT_CORE)는 완전히 밝고, 바깥으로 갈수록 빠르게 어두워짐.
    빛이 여러 개 겹치면 더 밝아짐. squash: 원근 시점에서 바닥의 빛이 세로로 눌려 보이는 비율.
    shade: 첫 번째 빛(주인공)이 그 점에 닿는지 알려 주는 함수 (벽 그림자, None 이면 벽을 뚫고 비춤)"""
    global _grid
    cols, rows = -(-W // CELL) + 1, -(-HUD_Y // CELL) + 1    # 올림: 화면 너비가 CELL 로 나눠떨어지지 않아도 끝까지 덮음 (1138 = 16 × 71 + 2)
    if _grid is None or _grid[0] != (cols, rows):     # 격자 삼각형 번호는 한 번만 만들어 둠
        idx = []
        for j in range(rows - 1):
            for i in range(cols - 1):
                k = j * cols + i
                idx += (k, k + 1, k + cols + 1, k, k + cols + 1, k + cols)
        _grid = ((cols, rows), (ctypes.c_int * len(idx))(*idx), len(idx))
    out = []
    for j in range(rows):
        py = j * CELL
        for i in range(cols):
            px = i * CELL
            a = 1.0
            for n, (lx, ly, rad) in enumerate(lights):
                d = math.hypot(px - lx, (py - ly) / squash) / rad
                if d < 1.0:
                    if n == 0 and shade and not shade(px, py):
                        continue                                   # 벽에 막혀 주인공 빛이 안 닿는 곳
                    t = max(0.0, (d - LIGHT_CORE) / (1 - LIGHT_CORE))
                    a *= t * t * (3 - 2 * t)
            out.append(VTX.pack(px + OFF[0], H - py - OFF[1], 0, 0, 0, int(255 * a), 0.0, 0.0))   # SDL 은 위에서 아래로 y 증가
    n = cols * rows
    verts = (sdl2.SDL_Vertex * n).from_buffer_copy(b''.join(out))
    sdl2.SDL_SetRenderDrawBlendMode(_pc.renderer, sdl2.SDL_BLENDMODE_BLEND)
    sdl2.SDL_RenderGeometry(_pc.renderer, None, verts, n, _grid[1], _grid[2])


def flicker(t):
    """횃불처럼 일렁임 (-1~1): 서로 박자가 안 맞는 사인 세 개를 섞어서 불규칙하게"""
    return 0.5 * math.sin(t * 7.3) + 0.3 * math.sin(t * 13.1 + 1.7) + 0.2 * math.sin(t * 23.7 + 0.6)


class Darkness:
    """맵 위를 덮는 어둠과 빛 (게임 월드의 어둠 레이어에 넣음). 원근 시점이면 카메라도 여기서 주인공을 따라감"""

    def __init__(self):
        self.clock = 0.0

    def update(self):
        self.clock += game_framework.frame_time
        if game_settings.PERSPECTIVE and server.ascend_t <= 0:            # 계단을 올라가는 동안은 카메라를 멈춤 (출구 그림이 기울어 보이지 않게)
            camera.follow(server.player)

    def draw(self):
        p = server.player
        t = self.clock
        asc = server.ascend_progress() if server.ascend_t > 0 else (1.0 if server.cleared else 0.0)   # 출구 계단을 올라간 정도 (다 올라가면 1, 아래 열쇠의 k 와 겹치지 않게 asc)
        f = flicker(t)
        rad = server.light_radius() * (1 + game_settings.LIGHT_FLICKER * f) * max(0.02, 1 - asc / ASC_LIGHT_END)   # 횃불처럼 일렁임, 계단을 오르면 점점 꺼짐
        sw = game_settings.LIGHT_SWAY
        lx, ly = p.x + sw * math.sin(t * 5.3), p.y + 20 + sw * math.sin(t * 4.1 + 1)   # 빛 가운데도 살짝 흔들림
        lights = ([(lx, ly, rad)] + [o.light() for o in server.orbs] +
                  [(e.x, e.y + 10, game_settings.THIEF_LIGHT) for e in server.enemies if e.carry > 0])
        if game_settings.PERSPECTIVE:                                     # 원근 시점: 어둠은 화면 기준으로
            lights += camera.candle_lights(t)                             # 촛대 불빛        
            draw_util.CAM = None
            shade = shade_fn(p, rad) if game_settings.WALL_SHADOW and server.ascend_t <= 0 and not server.cleared else None
            draw_darkness(camera.screen_lights(lights), camera.squash(), shade)   # 벽 그림자: 벽 뒤에는 주인공 빛이 안 닿음
            draw_util.CAM = camera
            camera.candle_glows(t)                                        # 촛불 자리의 따뜻한 빛 번짐
            camera.abyss_motes(t)                                         # 심연에서 떠오르는 보랏빛 알갱이
            if server.ascend_t <= 0 and not server.cleared:
                draw_dust(p, rad, t, lit_cells(p, rad) if shade else None)   # 빛 속 먼지
        else:
            draw_darkness(lights)
        if server.ascend_t > 0:
            p.draw_ascend()                                               # 출구 계단을 올라가는 모습
        elif not server.cleared:                                          # 다 올라가면(강화 화면 뒤) 부채꼴·손의 빛은 안 그림
            p.draw_aim()                                                  # 공격 범위 부채꼴
            img_draw('glow_y', lx, ly, rad * 2.2, rad * 2.2, 0.06 + 0.03 * f)     # 빛이 닿는 곳의 따뜻한 기운 (불빛 따라 일렁임)
            hx, hy = p.hand()
            img_draw('glow_y', hx, hy, 40, 40, 0.7 + 0.2 * f)  # 손의 빛 (불빛 따라 일렁임)
            img_draw('glow_w', hx, hy, 8, 8, 0.9)
        if server.has_key and server.ascend_t <= 0 and not server.cleared:   # 열쇠를 들면: 머리 위 열쇠, 출구가 은은히 빛남
            img_draw('i_key', p.x, p.feet() + 82 + math.sin(t * 4) * 3, 22, 10)
            ex, ey = level.exit_pos
            img_draw('glow_y', ex, ey + 8, 90, 90, 0.2 + 0.15 * math.sin(t * 3))
        if server.key:                                                    # 떨어진 열쇠: 어둠 속·벽 뒤에서도 보이게 (아이템 그림과 같은 자리에 겹쳐 그림)
            k = server.key
            bob = math.sin(k.clock * 3) * 2                               # items.Key.draw 와 같은 흔들림 (두 개로 보이지 않게)
            pulse = 0.5 + 0.5 * math.sin(t * 4)
            img_draw('glow_y', k.x, k.y + 70, 26, 170, 0.25 + 0.15 * pulse)   # 위로 솟는 빛 기둥
            img_draw('glow_y', k.x, k.y + bob, 80, 80, 0.35 + 0.15 * pulse)
            img_draw('i_key', k.x, k.y + bob, 22, 10)
        for e in server.enemies:                                          # 내려찍기 경고 원, 적 눈빛과 !, ?
            e.draw_warn()
            e.draw_mark()
        if asc > ASC_BLACK[0]:                                            # 출구 계단: 화면이 점점 검게 덮이며 주인공도 어둠 속으로 사라짐
            a = min(1.0, (asc - ASC_BLACK[0]) / (ASC_BLACK[1] - ASC_BLACK[0]))
            sdl2.SDL_SetRenderDrawBlendMode(_pc.renderer, sdl2.SDL_BLENDMODE_BLEND)
            sdl2.SDL_SetRenderDrawColor(_pc.renderer, 0, 0, 0, int(255 * a))
            sdl2.SDL_RenderFillRect(_pc.renderer, None)
