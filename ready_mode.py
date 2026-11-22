"""층 시작 화면: 'n층 - 사냥', 열쇠 조건, 3초 카운트다운, 새로운 적이 처음 나오는 층이면 소개.
게임 위에 push 해서 띄우고, 카운트다운 동안 게임은 멈춤"""
import math

from pico2d import get_events, clear_canvas, update_canvas, SDL_QUIT, SDL_KEYDOWN, SDL_KEYUP

import game_settings
from game_settings import W, HUD_Y
import game_framework
import server
import floors
import enemy
from draw_util import box, say, img_draw
import play_mode

INTRO = {                        # 이 층(0부터)에서 처음 나오는 적: (enemies.png 줄, 설명 두 줄)
    2: (2, ['닿으면 빛을 훔쳐 달아나요', '처치하면 돌려받아요']),
    3: (3, ['빛으로 맞혀야 공격할 수 있어요', '세 번 베면 작아져요']),
}
clock = 0.0


def init():
    global clock
    clock = 0.0


def finish():
    pass


def pause():
    pass


def resume():
    pass


def handle_events():
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYUP or (e.type == SDL_KEYDOWN and e.key in game_settings.KEY_MOVE):
            server.player.handle_event(e)       # 카운트다운 중에도 이동키를 누르고 뗀 것은 기억


def update():
    global clock
    clock += game_framework.frame_time
    if clock >= game_settings.READY_TIME:
        game_framework.pop_mode()


def draw():
    """화면 가운데: 'n층 - 사냥', 목표, 카운트다운 (뒤에 어두운 띠). 새로운 적 소개는 맨 아래"""
    clear_canvas()
    play_mode.draw_world()
    box('shade', 0, 0, W, HUD_Y, 0.5)
    cy = HUD_Y / 2
    box('shade', 0, cy - 115, W, cy + 105, 0.6)                  # 글자 뒤 어두운 띠
    f = server.floor
    say('%d층 - %s' % (f + 1, floors.KIND_NAME[floors.kind(f)]), W / 2, cy + 66, 36, 'l', 'center', 'pixel')
    say('적 %d마리 처치 -> 탈출' % server.need, W / 2, cy + 12, 20, 'w', 'center', 'pixel')
    say(str(math.ceil(game_settings.READY_TIME - clock)), W / 2, cy - 62, 56, 'y', 'center', 'pixel')
    intro = INTRO.get(f)
    if intro:
        draw_intro(intro)
    update_canvas()


def draw_intro(intro):
    """새로운 적 소개 (화면 아래 가운데, 무대처럼): 아래쪽을 어둡게 깔아 맵과 나누고, 빛 원 위에 적 그림을 크게 세우고,
    오른쪽에 금색 선 + '새로운 적' + 설명. 처음 0.4초 동안 아래에서 떠오름 (맵의 진짜 적과는 상관없는 그림)"""
    row, lines = intro
    k = 1.0
    k = k * k * (3 - 2 * k)                                      # 부드럽게 떠오름 (0 → 1)
    rise = (1 - k) * 30
    box('shade', 0, 0, W, 150, 0.8)                              # 아래쪽 무대 (맵과 분리)
    x, y = W / 2 - 130, 52 - rise                                # 적 발 위치
    img_draw('glow_l', x, y, 190, 50, 0.35 * k)                  # 발밑 빛 원
    img_draw('glow_l', x, y, 110, 28, 0.5 * k)
    img = enemy.Enemy.image
    if img:
        h = min(enemy.ENEMY_PX[row] * 4, 96)                     # 게임 속 크기의 2배 (큰 그림자는 조금 작게)
        img.draw(int(clock * 6) % 4, row, x, y, h, alpha=k)
    tx = x + 90
    box('px_gold', tx, 40, tx + 2, 118, 0.7 * k)                 # 금색 세로선
    say('새로운 적', tx + 16, 102, 22, 'y', 'left', 'pixel')
    for j, line in enumerate(lines):
        say(line, tx + 16, 72 - j * 24, 16, 'p', 'left', 'pixel')
