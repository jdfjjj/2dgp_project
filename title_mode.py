import math
import random

from pico2d import (get_events, clear_canvas, update_canvas, SDL_QUIT, SDL_KEYDOWN,
                    SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDLK_ESCAPE, SDLK_SPACE, SDLK_RETURN, SDLK_F11)

import game_settings
from game_settings import W, H
import game_framework
import draw_util
from draw_util import img_draw, box, say, draw_str, COLORS
import sheet
import play_mode
import record
import help_mode
import sounds
import screen

FADE_IN = 0.6                                # 게임을 처음 켤 때 타이틀이 검은 화면에서 밝아지는 시간 (초)

MENU = ['게임 시작', '게임 방법', '게임 종료']
BTN_W, BTN_H, BTN_Y, BTN_GAP = 280, 44, 330, 62

OX = (W - 960) / 2                           # 화면이 960보다 넓으면 주인공·적·빈 구역을 가운데로 옮기는 만큼
_rng = random.Random(7)
ICONS = []                                   # 배경에 떠다니는 빛 조각과 그림자
while len(ICONS) < 24:
    ix, iy = _rng.uniform(30, W - 30), _rng.uniform(30, H - 30)
    if (110 < ix - OX < 850 and 420 < iy < 580) or (300 < ix - OX < 660 and 120 < iy < 380):
        continue
    if (100 < ix - OX < 290 and 110 < iy < 330) or (670 < ix - OX < 860 and 110 < iy < 330):
        continue
    ICONS.append((ix, iy, _rng.choice(('shard', 'shadow')), _rng.uniform(0, 6.28)))

clock = 0.0
sel = 0
hero = None
foes = None
icons = None
fade = 0.0                                   # 남은 페이드 인 시간 (처음 켤 때만)
first = True                                 # 게임을 켜고 처음 들어온 타이틀인지


def init():
    global clock, sel, hero, foes, icons, fade, first
    clock = 0.0
    sel = 0
    fade = FADE_IN if first else 0.0             # 처음 켤 때만 (게임하다 돌아올 때는 바로 보임)
    first = False
    sounds.music('title')
    hero = sheet.load('player.png', 4, 8, pixel=58, groups=((0, 1, 2, 3), (4, 5), (6, 7)))
    foes = sheet.load('enemies_front.png', 4, 5, per_row=True, pixel=52,
                      groups=((3,), (0, 1, 2, 4)))   # 타이틀 전용 앞모습 (4번째 줄 큰 그림자)
    icons = sheet.load('enemies.png', 4, 5, per_row=True, pixel=22)


def finish():
    pass


def pause():
    pass


def resume():
    pass


def go():
    sounds.play('ok')
    if sel == 0:
        game_framework.change_mode(play_mode)
    elif sel == 1:
        game_framework.push_mode(help_mode)      # 게임 방법 화면 (닫으면 타이틀로)
    elif sel == 2:
        game_framework.quit()


def handle_events():
    global sel
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYDOWN:
            if e.key in game_settings.KEY_UP:
                sel = (sel - 1) % len(MENU)
                sounds.play('ui')
            elif e.key in game_settings.KEY_DOWN:
                sel = (sel + 1) % len(MENU)
                sounds.play('ui')
            elif e.key == SDLK_F11:
                screen.toggle()                       # 창 ↔ 풀스크린
            elif e.key in (SDLK_SPACE, SDLK_RETURN):
                go()
            elif e.key == SDLK_ESCAPE:
                game_framework.quit()
        elif e.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            mx, my = e.x, H - 1 - e.y
            for i in range(len(MENU)):
                if abs(mx - W / 2) < BTN_W / 2 and abs(my - (BTN_Y - i * BTN_GAP)) < BTN_H / 2:
                    if sel != i:
                        sounds.play('ui')                # 다른 버튼으로 옮길 때만
                    sel = i
                    if e.type == SDL_MOUSEBUTTONDOWN:
                        go()


def update():
    global clock, fade
    clock += game_framework.frame_time
    fade = max(0.0, fade - game_framework.frame_time)


def draw_button(label, x, y, selected):
    w, h = BTN_W, BTN_H
    x1, x2, y1, y2 = x - w / 2, x + w / 2, y - h / 2, y + h / 2
    if selected:
        img_draw('glow_y', x, y, w * 1.25, h * 2.2, 0.10 + 0.05 * math.sin(clock * 4))
        box('px_gold', x1 - 2, y1 - 2, x2 + 2, y2 + 2)              # 금색 테두리
        box('panel', x1, y1, x2, y2)
        box('px_gold', x1, y1, x2, y2, 0.08)                        # 안쪽에 아주 옅은 금빛
        draw_str(label, x, y, 22, 'center', [(2, -2, (0, 0, 0)), (0, 0, COLORS['y'])], 'pixel')
    else:
        box('px_white', x1 - 1, y1 - 1, x2 + 1, y2 + 1, 0.12)
        box('panel', x1, y1, x2, y2)
        draw_str(label, x, y, 22, 'center', [(0, 0, COLORS['g'])], 'pixel')


def draw():
    clear_canvas()
    t = clock
    box('dark', 0, 0, W, H)
    for ix, iy, kind, ph in ICONS:
        bob = math.sin(t * 1.5 + ph) * 4
        a = 0.35 + 0.2 * math.sin(t * 2 + ph)
        if kind == 'shard':
            img_draw('glow_y', ix, iy + bob, 34, 34, a * 0.5)
            img_draw('i_light', ix, iy + bob, 18, 18, a + 0.3)
        elif icons:
            icons.draw(int(t * 4 + ph) % 4, 0, ix, iy + bob - 10, 22, alpha=a + 0.1)
    draw_util.say_logo(game_settings.TITLE, W / 2, H - 140, 60)
    for i in range(4):                                   # 바닥 안개
        fx = (i * 300 + t * 12) % (W + 400) - 200
        img_draw('glow_l', fx, 150, 520, 90, 0.06)

    hx, hy = 190 + OX, 160                              # 주인공 + 손의 빛
    bob = math.sin(t * 1.5) * 1.5                        # 아주 천천히 숨쉬듯
    lx, ly = hx + 34, hy + 28 + bob                      # 손의 빛 위치 (앞모습 기준)
    flick = 0.7 + 0.15 * math.sin(t * 11)                # 빛이 살짝 일렁임
    img_draw('glow_y', hx + 16, hy + 50, 210, 210, 0.2)  # 주인공을 감싸는 따뜻한 빛
    img_draw('shadow', hx, hy + 2, 66, 12, 0.9)
    if hero:
        hero.draw(0, 6, hx, hy + bob, 116, alpha=0.82)   # 앞모습, 한 장으로 고정
    img_draw('glow_y', lx, ly, 56, 56, flick)            # 손의 빛 (넓게 번짐)
    img_draw('glow_y', lx, ly, 22, 22, 0.9)              # 밝은 중심
    img_draw('glow_w', lx, ly, 10, 10, 0.85 + 0.1 * math.sin(t * 11))   # 하얀 심지

    ex, ey = 770 + OX, 160                              # 적 (어둠 쪽)
    img_draw('shadow', ex, ey + 2, 80, 12, 0.9)
    if foes:
        foes.draw(0, 3, ex, ey + math.sin(t * 3) * 3, 104, alpha=0.55)
    eb = math.sin(t * 3) * 3
    for dx in (-15, 15):                                 # 눈빛
        img_draw('glow_y', ex + dx, ey + 53 + eb, 24, 24, 0.45 + 0.2 * math.sin(t * 5))

    for i, label in enumerate(MENU):
        draw_button(label, W / 2, BTN_Y - i * BTN_GAP, i == sel)
    if record.best > 0:
        say('최고 기록  %d층' % record.best, W / 2, H - 200, 18, 'y', 'center', 'pixel')
    say('2DGP TERM PROJECT', W / 2, 26, 12, 'g', 'center', 'clean')
    update_canvas()