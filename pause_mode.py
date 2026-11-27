"""일시정지: 게임 중 ESC. 게임 위에 push 해서 띄우고, 그동안 게임은 멈춤.
계속하기(ESC) / 게임 방법(F1) / 처음부터(R) / 메인 화면(Q). W/S·스페이스·엔터·클릭으로도 고름"""
import math

from pico2d import (get_events, clear_canvas, update_canvas, SDL_QUIT, SDL_KEYDOWN, SDL_KEYUP,
                    SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDLK_ESCAPE, SDLK_SPACE, SDLK_RETURN, SDLK_r, SDLK_q,
                    SDLK_F1)

import game_settings
from game_settings import W, H, HUD_Y
import game_framework
import server
from draw_util import img_draw, box, say, draw_str, COLORS
import play_mode
import title_mode
import help_mode
import sounds

MENU = ['계속하기', '게임 방법', '처음부터', '메인 화면']
BTN_W, BTN_H, BTN_GAP = 260, 44, 60           # 버튼 크기, 버튼 사이 간격 (px)
BTN_Y = HUD_Y / 2 + 85                        # 첫 버튼 높이
sel = 0
clock = 0.0


def init():
    global sel, clock
    sel, clock = 0, 0.0


def finish():
    pass


def pause():
    pass


def resume():
    pass


def go(name):
    """메뉴 실행: 게임 방법은 일시정지 위에 띄우고, 계속하기는 그냥 닫고, 처음부터·메인 화면은 일시정지를 닫은 뒤 화면을 바꿈"""
    sounds.play('ok')
    if name == '게임 방법':
        game_framework.push_mode(help_mode)
        return
    game_framework.pop_mode()
    if name == '처음부터':
        game_framework.change_mode(play_mode)
    elif name == '메인 화면':
        game_framework.change_mode(title_mode)


def handle_events():
    global sel
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYUP:
            server.player.handle_event(e)             # 멈춘 동안 뗀 이동키도 기억 (돌아갔을 때 혼자 걷지 않게)
        elif e.type == SDL_KEYDOWN:
            if e.key == SDLK_ESCAPE:
                go('계속하기')
                return
            if e.key == SDLK_F1:
                go('게임 방법')
                return
            if e.key == SDLK_r:
                go('처음부터')
                return
            if e.key == SDLK_q:
                go('메인 화면')
                return
            if e.key in game_settings.KEY_UP:
                sel = (sel - 1) % len(MENU)
                sounds.play('ui')
            elif e.key in game_settings.KEY_DOWN:
                sel = (sel + 1) % len(MENU)
                sounds.play('ui')
            elif e.key in (SDLK_SPACE, SDLK_RETURN):
                go(MENU[sel])
                return
        elif e.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            mx, my = e.x, H - 1 - e.y
            for i in range(len(MENU)):
                if abs(mx - W / 2) < BTN_W / 2 and abs(my - (BTN_Y - i * BTN_GAP)) < BTN_H / 2:
                    if sel != i:
                        sounds.play('ui')                # 다른 버튼으로 옮길 때만
                    sel = i
                    if e.type == SDL_MOUSEBUTTONDOWN:
                        go(MENU[i])
                        return


def update():
    global clock
    clock += game_framework.frame_time


def draw():
    clear_canvas()
    play_mode.draw_world()
    box('shade', 0, 0, W, H, 0.75)
    say('일시정지', W / 2, BTN_Y + 90, 32, 'l', 'center', 'pixel')
    for i, label in enumerate(MENU):
        draw_button(label, W / 2, BTN_Y - i * BTN_GAP, i == sel)
    say('ESC 계속하기  ·  F1 게임 방법  ·  R 처음부터  ·  Q 메인 화면', W / 2, 40, 16, 'g', 'center', 'pixel')
    update_canvas()


def draw_button(label, x, y, selected):
    """메뉴 버튼 (타이틀 메뉴와 같은 모양): 고른 버튼은 금테 + 은은한 금빛"""
    w, h = BTN_W, BTN_H
    x1, x2, y1, y2 = x - w / 2, x + w / 2, y - h / 2, y + h / 2
    if selected:
        img_draw('glow_y', x, y, w * 1.25, h * 2.2, 0.10 + 0.05 * math.sin(clock * 4))
        box('px_gold', x1 - 2, y1 - 2, x2 + 2, y2 + 2)
        box('panel', x1, y1, x2, y2)
        box('px_gold', x1, y1, x2, y2, 0.08)
        draw_str(label, x, y, 22, 'center', [(2, -2, (0, 0, 0)), (0, 0, COLORS['y'])], 'pixel')
    else:
        box('px_white', x1 - 1, y1 - 1, x2 + 1, y2 + 1, 0.12)
        box('panel', x1, y1, x2, y2)
        draw_str(label, x, y, 22, 'center', [(0, 0, COLORS['g'])], 'pixel')
