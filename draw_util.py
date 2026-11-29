import os
import math
import struct
import ctypes
import sdl2

from pico2d import load_font, Image
from sdl2 import SDL_Color, SDL_CreateTextureFromSurface, SDL_FreeSurface
from sdl2.sdlttf import TTF_RenderUTF8_Blended

try:
    from pico2d import pico2d as _pc               # pico2d 패키지 안의 실제 모듈 (renderer 가 여기 있음)
except ImportError:
    import pico2d as _pc

import game_settings

IMG = {}                 # 이름 → 이미지
OFF = [0, 0]             # 화면 흔들림 오프셋
CAM = None               # 원근 시점 카메라 (켜져 있으면 월드 좌표를 화면 좌표로 바꿔서 그림)
LIFT = 0.0               # 원근 시점에서 바닥보다 이만큼(px) 위에 그림 (계단을 올라가는 주인공)

COLORS = {'w': (240, 236, 250), 'y': (255, 215, 110), 'r': (255, 90, 110), 'g': (150, 142, 175),
          'o': (255, 160, 80), 'p': (220, 205, 245), 'l': (200, 170, 255), 'k': (24, 14, 40),
          'd': (90, 60, 150)}


def set_smooth(on):
    try:
        from sdl2 import SDL_SetHint, SDL_HINT_RENDER_SCALE_QUALITY
        SDL_SetHint(SDL_HINT_RENDER_SCALE_QUALITY, b'1' if on else b'0')
    except Exception:
        pass


def img_draw(img, x, y, w, h, alpha=1.0, rad=0.0, flip=''):
    if isinstance(img, str):
        img = IMG[img]
    if CAM:                                       # 원근 시점: 월드 좌표 → 화면 좌표, 멀수록 작게
        x, y, k = CAM.project(x, y, LIFT)
        w, h = w * k, h * k
    if alpha < 0.999:
        if alpha <= 0.01:
            return
        img.opacify(alpha)
    if rad or flip:
        img.composite_draw(rad, flip, x + OFF[0], y + OFF[1], w, h)
    else:
        img.draw(x + OFF[0], y + OFF[1], w, h)
    if alpha < 0.999:
        img.opacify(1.0)


_VTX = struct.Struct('<ffBBBBff')                # SDL_Vertex 하나 (위치 x, y, 색 r, g, b, a, 그림 좌표 u, v)


def ground_ring(x, y, r_in, r_out, col, alpha, a0=0.0, a1=math.tau, edge_alpha=None):
    """바닥에 눕힌 원 (월드 x, y 가운데, 반지름 r_in ~ r_out px, 각도 a0 ~ a1). r_in 이 0이면 꽉 찬 원
    (edge_alpha 를 주면 가운데 alpha 에서 가장자리 edge_alpha 로 옅어짐).
    원근 시점이면 꼭짓점마다 투영해서 바닥에 맞게 납작하게, 아니면 화면에 그대로. 색 col (r, g, b)"""
    if alpha <= 0.01 or r_out <= 0.5:
        return
    H = game_settings.H
    full = a1 - a0 >= math.tau - 1e-6
    seg = max(4, int(48 * (a1 - a0) / math.tau))

    def vtx(r, t, al):
        wx, wy = x + math.cos(t) * r, y + math.sin(t) * r
        sx, sy = (CAM.project(wx, wy)[:2] if CAM else (wx, wy))
        return _VTX.pack(sx + OFF[0], H - sy - OFF[1], col[0], col[1], col[2],
                         int(255 * max(0.0, min(1.0, al))), 0.0, 0.0)   # SDL 은 위에서 아래로 y 증가
    data, idx = [], []
    if r_in <= 0:                                 # 꽉 찬 원: 가운데 점 하나 + 둘레 점들 (부채꼴 삼각형)
        data.append(vtx(0.0, 0.0, alpha))
        ea = alpha if edge_alpha is None else edge_alpha
        for i in range(seg):
            data.append(vtx(r_out, a0 + (a1 - a0) * i / seg, ea))
            idx += (0, 1 + i, 1 + (i + 1) % seg)
    else:                                         # 띠: 안쪽 점과 바깥 점을 번갈아 (사각형 두 삼각형)
        n = seg if full else seg + 1
        for i in range(n):
            t = a0 + (a1 - a0) * i / seg
            data += (vtx(r_in, t, alpha), vtx(r_out, t, alpha))
        for i in range(seg):
            j = (i + 1) % n
            idx += (2 * i, 2 * i + 1, 2 * j + 1, 2 * i, 2 * j + 1, 2 * j)
    verts = (sdl2.SDL_Vertex * len(data)).from_buffer_copy(b''.join(data))
    ind = (ctypes.c_int * len(idx))(*idx)
    sdl2.SDL_SetRenderDrawBlendMode(_pc.renderer, sdl2.SDL_BLENDMODE_BLEND)
    sdl2.SDL_RenderGeometry(_pc.renderer, None, verts, len(data), ind, len(idx))


def dashed_ring(x, y, r, w, col, alpha, spin, n=12, fill=0.55):
    """바닥에 눕힌 점선 고리: n 조각, 한 조각의 fill 만큼만 그림, spin(라디안)만큼 돌아감"""
    for i in range(n):
        a = spin + math.tau * i / n
        ground_ring(x, y, r - w, r, col, alpha, a, a + math.tau / n * fill)


def box(name, x1, y1, x2, y2, alpha=1.0):
    if x2 > x1 and y2 > y1:
        img_draw(name, (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1, alpha)


FONT_SETS = {
    'main': ['C:/Windows/Fonts/malgunbd.ttf', '/System/Library/Fonts/AppleSDGothicNeo.ttc',
             os.path.join(game_settings.BASE_DIR, 'font.ttf'), 'C:/Windows/Fonts/malgun.ttf'],
    'title': [os.path.join(game_settings.BASE_DIR, 'font_title.ttf')],
    'clean': ['C:/Windows/Fonts/malgun.ttf', '/System/Library/Fonts/AppleSDGothicNeo.ttc'],
    'bold': ['C:/Windows/Fonts/malgunbd.ttf', '/System/Library/Fonts/AppleSDGothicNeo.ttc'],
    'pixel': [os.path.join(game_settings.BASE_DIR, 'font1.ttf')],
}
_fonts = {}


def get_font(size, style='main'):
    key = (style, size)
    if key in _fonts:
        return _fonts[key]
    font = None
    for path in FONT_SETS[style]:
        if os.path.exists(path):
            try:
                font = load_font(path, size)
                break
            except Exception:
                font = None
    if font is None and style != 'main':
        font = get_font(size, 'main')
    _fonts[key] = font
    return font


def text_width(font, s, size):
    try:
        import ctypes
        from sdl2.sdlttf import TTF_SizeUTF8
        w, h = ctypes.c_int(), ctypes.c_int()
        TTF_SizeUTF8(font.font, s.encode('utf-8'), ctypes.byref(w), ctypes.byref(h))
        if w.value > 0:
            return w.value
    except Exception:
        pass
    return len(s) * size * 0.6


_texts = {}                      # (글꼴, 글자, 색) → 미리 만들어 둔 글자 그림 (매번 새로 만들고 지우지 않게: 빠르게)


def text_image(font, s, col):
    """글자 그림을 한 번만 만들어 두고 다시 씀 (pico2d 의 font.draw 는 그릴 때마다 새로 만들고 지워서 느림)"""
    key = (id(font), s, col)
    img = _texts.get(key)
    if img is None:
        if len(_texts) > 600:                       # 계속 바뀌는 글자(시간 등)로 너무 쌓이면 비움
            _texts.clear()
        surface = TTF_RenderUTF8_Blended(font.font, s.encode('utf-8'), SDL_Color(*col))
        if not surface:
            return None
        texture = SDL_CreateTextureFromSurface(_pc.renderer, surface)
        SDL_FreeSurface(surface)
        img = Image(texture)
        _texts[key] = img
    return img


def draw_str(s, x, y, size, align, layers, style):
    font = get_font(size, style)
    if font is None:
        return
    if CAM:                                       # 원근 시점: 글자 위치만 투영 (글자 크기는 그대로)
        x, y, _ = CAM.project(x, y, LIFT)
    s = str(s)
    if not s:
        return
    if align != 'left':
        tw = text_width(font, s, size)
        x -= tw / 2 if align == 'center' else tw
    for dx, dy, col in layers:
        img = text_image(font, s, col)
        if img:
            img.draw(x + dx + img.w / 2, y + dy)  # pico2d 의 font.draw 와 같은 자리에 그림


def say(s, x, y, size=20, color='w', align='left', style='main'):
    d = max(2, size // 12)
    draw_str(s, x, y, size, align, [(d, -d, (0, 0, 0)), (0, 0, COLORS[color])], style)


def say_logo(s, x, y, size, align='center'):
    d = max(2, size // 14)
    b = (0, 0, 0)
    layers = [(-d, 0, b), (d, 0, b), (0, d, b), (0, -d, b), (d * 2, -d * 2, b),
              (d, -d, (150, 105, 25)), (0, 0, (255, 215, 110))]
    draw_str(s, x, y, size, align, layers, 'title')