"""화면: 풀스크린(모니터 해상도 그대로)으로 띄우고, 게임은 늘 1138×640 (16:9) 논리 크기로 그려서 SDL 이 화면에 맞게 키움
(비율이 달라 남는 곳은 검은 띠). 마우스 좌표도 SDL 이 1138×640 (16:9) 기준으로 바꿔 줘서 메뉴·카드 클릭은 그대로.
F11 로 창 ↔ 풀스크린 (타이틀, 게임 중)"""
import sdl2

try:
    from pico2d import pico2d as _pc               # pico2d 패키지 안의 실제 모듈 (window, renderer 가 여기 있음)
except ImportError:
    import pico2d as _pc

import game_settings

full = False                                       # 지금 풀스크린인지


def _clear_black():
    """pico2d.clear_canvas 대신 쓰는 내용: 밝은 회색 대신 검은색으로 지움 (풀스크린 양옆 띠가 검게)"""
    SDL_SetRenderDrawColor(renderer, 0, 0, 0, 255)
    SDL_RenderClear(renderer)


def prepare():
    """캔버스를 열기 전에 한 번: 창을 처음부터 풀스크린으로 만들게 함 (작은 창이 잠깐 떴다가 커지지 않게).
    pico2d.open_canvas 가 쓰는 SDL_CreateWindow 를 잠깐 감싸서 풀스크린 옵션을 붙임"""
    global full
    if not game_settings.FULLSCREEN:
        return
    create = _pc.SDL_CreateWindow

    def create_full(title, x, y, w, h, flags):
        return create(title, x, y, w, h, flags | sdl2.SDL_WINDOW_FULLSCREEN_DESKTOP)
    _pc.SDL_CreateWindow = create_full
    full = True


def setup():
    """캔버스를 연 뒤에 한 번: 논리 크기를 1138×640 (16:9) 으로 정하고, 화면 지우기를 검은색으로, 설정이 켜져 있으면 풀스크린"""
    sdl2.SDL_RenderSetLogicalSize(_pc.renderer, game_settings.W, game_settings.H)
    _pc.clear_canvas.__code__ = _clear_black.__code__      # 모든 화면이 부르는 clear_canvas 를 검게 지우도록 바꿔 끼움
    set_full(game_settings.FULLSCREEN)


def set_full(on):
    """on 이면 풀스크린(모니터 해상도 그대로), 아니면 1138×640 (16:9) 창"""
    global full
    full = on
    sdl2.SDL_SetWindowFullscreen(_pc.window, sdl2.SDL_WINDOW_FULLSCREEN_DESKTOP if on else 0)


def toggle():
    """F11: 창 ↔ 풀스크린"""
    set_full(not full)
