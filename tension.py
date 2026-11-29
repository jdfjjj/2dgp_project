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
RED = (170, 10, 20)                                # 테두리 색
IDX = (0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7)   # 바깥 네모와 안쪽 네모 사이 네 띠
level = 0.0                                        # 지금 긴장도 0~1 (가장 가까운 쫓아오는 적까지 거리로)
beat_t = 0.0                                       # 다음 심장 소리까지 남은 시간
pulse = 0.0                                        # 심장이 막 뛴 정도 1 → 0 (테두리가 붉게 진해졌다가 빠짐)


def danger():
    """가장 가까운 쫓아오는 적까지 거리로 긴장도 0~1 (TENSE_RANGE 밖이면 0). 쓰러졌거나 계단을 오르면 0"""
    p = server.player
    if p is None or p.hearts <= 0 or server.ascend_t > 0 or server.cleared:
        return 0.0
    best = 0.0
    for e in server.enemies:
        if e.state != 'chase' or e.stun_t > 0:
            continue
        best = max(best, 1 - math.hypot(e.x - p.x, e.y - p.y) / game_settings.TENSE_RANGE)
    return best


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
    """게임 화면(정보창 아래) 테두리를 붉게: 바깥은 진하고 안쪽 TENSE_EDGE 까지 투명해짐. 심장이 뛸 때 진해짐"""
    a = int(255 * min(1.0, level * (0.25 + 0.45 * pulse)))
    if a <= 2:
        return
    e = game_settings.TENSE_EDGE
    y0, y1 = H - HUD_Y, H                                          # SDL 은 위에서 아래로 y 증가: 게임 화면 위·아래 끝
    pts = [(0, y0, a), (W, y0, a), (W, y1, a), (0, y1, a),         # 바깥 네모 (진함)
           (e, y0 + e, 0), (W - e, y0 + e, 0), (W - e, y1 - e, 0), (e, y1 - e, 0)]   # 안쪽 네모 (투명)
    data = b''.join([VTX.pack(x, y, RED[0], RED[1], RED[2], al, 0.0, 0.0) for x, y, al in pts])
    verts = (sdl2.SDL_Vertex * 8).from_buffer_copy(data)
    idx = (ctypes.c_int * len(IDX))(*IDX)
    sdl2.SDL_SetRenderDrawBlendMode(_pc.renderer, sdl2.SDL_BLENDMODE_BLEND)
    sdl2.SDL_RenderGeometry(_pc.renderer, None, verts, 8, idx, len(IDX))
