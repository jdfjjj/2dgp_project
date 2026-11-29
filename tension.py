"""긴장감: 쫓아오는 적이 가까울수록 게임 화면 테두리가 붉게 빨리 두근거림.
play_mode.update 에서 update, hud.draw 맨 앞(정보창보다 먼저)에서 draw"""
import math
import struct
import ctypes

import sdl2

try:
    from pico2d import pico2d as _pc               # pico2d 패키지 안의 실제 모듈 (renderer 가 여기 있음)
except ImportError:
    import pico2d as _pc

import game_settings
import server
from game_settings import W, H, HUD_Y

VTX = struct.Struct('<ffBBBBff')                   # SDL_Vertex 하나 (위치 x, y, 색 r, g, b, a, 그림 좌표 u, v)
RED = (230, 25, 35)                                # 테두리 색 (선명한 빨강)
GRID_X, GRID_Y = 24, 14                            # 붉은 테두리를 그리는 격자 칸 수 (가로, 세로)
_idx = None                                        # 격자 삼각형 번호 (한 번만 만듦)
level = 0.0                                        # 지금 긴장도 0~1 (가장 가까운 쫓아오는 적까지 거리로)
beat_t = 0.0                                       # 다음 심장 소리까지 남은 시간
pulse = 0.0                                        # 심장이 막 뛴 정도 1 → 0 (테두리가 붉게 진해졌다가 빠짐)


def danger():
    """쫓아오는 적이 TENSE_RANGE 안에 하나라도 있으면 1, 없으면 0 (거리와 상관없이 똑같이 빨개짐). 쓰러졌거나 계단을 오르면 0"""
    p = server.player
    if p is None or p.hearts <= 0 or server.ascend_t > 0 or server.cleared:
        return 0.0
    for e in server.enemies:
        if e.state == 'chase' and e.stun_t <= 0 and math.hypot(e.x - p.x, e.y - p.y) < game_settings.TENSE_RANGE:
            return 1.0
    return 0.0


def update(dt):
    """긴장도를 부드럽게 따라가고, 테두리가 두근거림 (가까울수록 빨리: 1초 → 0.45초 간격)"""
    global level, beat_t, pulse
    level += (danger() - level) * min(1.0, dt * 4)
    pulse = max(0.0, pulse - dt * 3)
    if level < 0.05:
        beat_t = 0.0
        return
    beat_t -= dt
    if beat_t <= 0:
        beat_t = 1.0 - 0.55 * level
        pulse = 1.0


def draw():
    """게임 화면(정보창 아래)을 둥글게 붉힘: 주인공이 보이는 자리(화면 가운데 아래쪽)에서 멀수록 붉고, 가운데는 투명.
    작은 격자의 꼭짓점마다 투명도를 정해서 SDL_RenderGeometry 한 번으로 그림 (부드럽게 이어짐)"""
    global _idx
    a = 255 * game_settings.TENSE_ALPHA * level
    if a <= 2:
        return
    nx, ny = GRID_X + 1, GRID_Y + 1
    if _idx is None:                                              # 격자 삼각형 번호는 한 번만 만들어 둠
        idx = []
        for j in range(GRID_Y):
            for i in range(GRID_X):
                k = j * nx + i
                idx += (k, k + 1, k + nx + 1, k, k + nx + 1, k + nx)
        _idx = ((ctypes.c_int * len(idx))(*idx), len(idx))
    top = H - HUD_Y                                               # SDL 은 위에서 아래로 y 증가: 게임 화면 위쪽 끝
    cx, cy = W / 2, top + HUD_Y / 2                               # 게임 화면 한가운데 (위아래 테두리 두께가 같게)
    rx, ry = W / 2, HUD_Y / 2
    lo, hi = game_settings.TENSE_INNER, game_settings.TENSE_OUTER
    out = []
    for j in range(ny):
        y = top + HUD_Y * j / GRID_Y
        for i in range(nx):
            x = W * i / GRID_X
            t = max(0.0, min(1.0, (math.hypot((x - cx) / rx, (y - cy) / ry) - lo) / (hi - lo)))
            out.append(VTX.pack(x, y, RED[0], RED[1], RED[2], int(a * t * t * (3 - 2 * t)), 0.0, 0.0))
    verts = (sdl2.SDL_Vertex * (nx * ny)).from_buffer_copy(b''.join(out))
    sdl2.SDL_SetRenderDrawBlendMode(_pc.renderer, sdl2.SDL_BLENDMODE_BLEND)
    sdl2.SDL_RenderGeometry(_pc.renderer, None, verts, nx * ny, _idx[0], _idx[1])
