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
import sounds

INTRO = {                        # 이 층(0부터)에서 처음 나오는 적: (enemies.png 줄, 설명 두 줄)
    1: (1, ['쉬지 않고 뛰어다녀요', '공중에선 베이지 않아요']),
    2: (2, ['빛을 훔쳐 달아나요', '처치하면 돌려받아요']),
    3: (3, ['빛으로 맞혀야 공격할 수 있어요', '3번 베면 작아져요']),
    4: (4, ['넓게 내려찍고 그림자를 불러내요', '다 베면 작아지며 다시 일어나요']),
}
clock = 0.0
last = 0
intro_wait = -1
INTRO_GAP = 24                   # 새로운 적 소개: 적 그림 오른쪽 끝과 금색 선 사이 (모든 적이 같음, px)
INTRO_FLOOR_Y = 36               # 새로운 적 소개: 적이 서는 바닥 높이 (모든 적이 같음, px)
INTRO_WAIT = 2.0                 # 새로운 적이 나오는 층: 소개를 읽는 시간 (초). 이 뒤에 3, 2, 1 시작
wait = 0.0                       # 이번 층에서 카운트다운 전에 기다리는 시간


def init():
    global clock, last, intro_wait, wait
    clock = 0.0
    intro_wait = -1
    wait = INTRO_WAIT if INTRO.get(server.floor) else 0.0
    last = 0
    sounds.stop_music()                         # 3, 2, 1 이 뜨면 배경음 바로 끊김
    if INTRO.get(server.floor):
        intro_wait = 0.35   # 적이 다 올라온 순간에 소리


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
    global clock, last, intro_wait, wait
    clock += game_framework.frame_time
    if intro_wait >= 0 and clock >= intro_wait:
        intro_wait = -1
        sounds.play('intro')
    c = clock - wait                            # 카운트다운이 흐른 시간 (새로운 적 소개가 있으면 그만큼 늦게 시작)
    n = math.ceil(game_settings.READY_TIME - c) if c >= 0 else 0
    if 0 < n != last:                           # 숫자가 바뀔 때마다 (3, 2, 1) 똑
        last = n
        sounds.play('tick')
    if c >= game_settings.READY_TIME:
        sounds.play('go')                       # 시작: 띵— 하고 게임 곡
        sounds.music('boss' if floors.is_boss(server.floor) and 'boss' in sounds.BGM else 'play', fade=800)   # 보스층은 보스 곡 (sounds/bgm_boss 가 있으면)
        game_framework.pop_mode()


def draw():
    """화면 가운데: 'n층 - 사냥', 목표, 카운트다운 (뒤에 어두운 띠). 새로운 적 소개는 맨 아래"""
    clear_canvas()
    play_mode.draw_world()
    box('shade', 0, 0, W, HUD_Y, 0.5)
    cy = HUD_Y / 2
    box('shade', 0, cy - 115, W, cy + 105, 0.6)                  # 글자 뒤 어두운 띠
    f = server.floor
    k = floors.kind(f)
    sp = 14 if k == 'dark' else 0                                # 정전층은 경고 줄이 하나 더 있어서 위아래로 벌림
    say('%d층 - %s' % (f + 1, floors.KIND_NAME[k]), W / 2, cy + 66 + sp, 36, 'l', 'center', 'pixel')
    goal = {'boss': '보스를 쓰러뜨리세요',
            'chase': '열쇠를 가진 적을 찾아 쓰러뜨리세요'}.get(k, '적 %d마리를 처치하세요' % server.need)
    say(goal, W / 2, cy + 12 + sp, 20, 'w', 'center', 'pixel')
    if k == 'dark':                                              # 정전층 경고: 목표 아래에 빛 아이콘 + 빨간 글씨, 뒤에 빨간 빛이 맥박처럼 깜빡임
        beat = 0.5 + 0.5 * math.sin(clock * 6)                   # 0 → 1 → 0 (1초에 한 번쯤)
        img_draw('glow_r', W / 2, cy - 4, 300, 40, 0.15 + 0.45 * beat)    # 글자 뒤에 넓게
        img_draw('glow_r', W / 2 - 80, cy - 4, 30, 30, 0.4 + 0.5 * beat)
        img_draw('i_light', W / 2 - 80, cy - 4, 16, 16)
        say('빛이 빨리 꺼져요', W / 2 + 10, cy - 4, 18, 'r', 'center', 'pixel')
    if clock >= wait:                                            # 새로운 적 소개를 읽는 동안은 숫자를 안 띄움
        say(str(math.ceil(game_settings.READY_TIME - (clock - wait))), W / 2, cy - 62 - sp / 2, 56, 'y', 'center', 'pixel')
    intro = INTRO.get(f)
    if intro:
        draw_intro(intro)
    update_canvas()


def draw_intro(intro):
    """새로운 적 소개 (화면 아래 가운데, 무대처럼): 아래쪽을 어둡게 깔아 맵과 나누고, 빛 원 위에 적 그림을 크게 세우고,
    오른쪽에 금색 선 + '새로운 적' + 설명 (맵의 진짜 적과는 상관없는 그림).
    처음 0.35초 동안 무대·적·글자가 함께 화면 아래에서 올라옴.
    적마다 그림 크기가 달라도 간격은 모두 같음: 실제로 그려지는 그림 오른쪽 끝이 금색 선에서 INTRO_GAP, 발은 모두 INTRO_FLOOR_Y 바닥에"""
    row, lines = intro
    k = min(1.0, clock / 0.35)
    oy = -(1 - k * k * (3 - 2 * k)) * 160                     # 아래에서 올라오는 만큼 (0이면 제자리)
    box('shade', 0, 0, W, 150 + oy, 0.8)                     # 아래쪽 무대 (맵과 분리)
    tx = W / 2 - 40                                          # 금색 선 위치
    img = enemy.Enemy.image
    h = min(enemy.ENEMY_PX[row] * 4, 96)                     # 게임 속 크기의 2배 (큰 그림자·보스는 조금 작게)
    y = INTRO_FLOOR_Y + oy                                   # 발 높이 (모든 적이 같음)
    x = mid = tx - INTRO_GAP - 40                            # 그림을 못 불러왔을 때
    if img and img.frames.get((0, row)):                     # Sheet.draw 와 같게 계산: 도트라 정수 배, 발 위치가 그림 가운데에서 벗어난 만큼
        bw, foot = img.frames[(0, row)][2], img.frames[(0, row)][4]
        kk = max(1, round(h / img.row_h[row]))
        x = tx - INTRO_GAP - (bw - foot) * kk                # 그림 오른쪽 끝이 금색 선에서 INTRO_GAP 만큼
        mid = x + (bw / 2 - foot) * kk                       # 그림 가운데 (빛 원 자리)
    img_draw('glow_l', mid, y, 190, 50, 0.35)                # 발밑 빛 원
    img_draw('glow_l', mid, y, 110, 28, 0.5)
    if img:
        img.draw(int(clock * 6) % 4, row, x, y, h)
    box('px_gold', tx, 40 + oy, tx + 2, 118 + oy, 0.7)       # 금색 세로선
    say('새로운 적', tx + 16, 102 + oy, 22, 'y', 'left', 'pixel')
    for j, line in enumerate(lines):
        say(line, tx + 16, 72 + oy - j * 24, 16, 'p', 'left', 'pixel')
