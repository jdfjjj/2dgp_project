"""강화 화면: 층을 통과하면 카드 3장 중 하나를 고름 (보스층 직전에는 특별 카드).
게임 위에 push 해서 띄우고, 고르면 pop → play_mode.resume 에서 다음 층으로"""
import math

from pico2d import (get_events, clear_canvas, update_canvas, SDL_QUIT, SDL_KEYDOWN,
                    SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN, SDLK_SPACE, SDLK_RETURN, SDLK_1, SDLK_3)

import game_settings
from game_settings import W, H, HUD_Y
import game_framework
import server
import floors
import cards
import player
import art
from draw_util import img_draw, box, say, IMG
import play_mode
import sounds

CARD_W, CARD_H, CARD_GAP = 230, 320, 262      # 카드 크기, 카드 가운데 사이 간격 (px)
picks = []                                    # 이번에 보여 주는 카드
sel = 0                                       # 고르고 있는 카드
clock = 0.0
special = False                               # 보스층 직전의 특별 카드인지
left = 1                                      # 이번에 고를 수 있는 남은 횟수 (보스층 직전엔 일반 1장 + 특별 1장)


def init():
    global special, left
    special = False
    left = 2 if floors.is_boss(server.floor + 1) else 1   # 다음 층이 보스층(5, 10, 15층)이면 일반 카드 다음에 특별 카드도 고름
    deal()
    sounds.play('card')                             # 카드가 펼쳐짐: 쓰윽
    if not picks:                                   # 고를 카드가 없으면 바로 다음 층
        game_framework.pop_mode()


def deal():
    """카드 3장을 새로 펼침"""
    global picks, sel, clock
    picks = cards.pick(server.up, special)
    sel = min(1, len(picks) - 1)
    clock = 0.0


def finish():
    pass


def pause():
    pass


def resume():
    pass


def card_pos(i):
    return W / 2 + (i - (len(picks) - 1) / 2) * CARD_GAP, 280


def choose(i):
    """i번째 카드를 고름: 단계를 올리고 능력치를 다시 계산하고 다음 층으로. 골랐으면 True"""
    global left, special
    if clock < 0.4 or not (0 <= i < len(picks)):      # 출구에 닿을 때 누르던 키로 바로 고르지 않게
        return False
    sounds.play('ok')
    c = picks[i]
    server.up[c['id']] = server.up.get(c['id'], 0) + 1
    server.apply_upgrades()
    left -= 1
    if left > 0:                                      # 보스층 직전: 이어서 특별 카드
        special = True
        deal()
        sounds.play('card')
        if picks:
            return True
    game_framework.pop_mode()
    return True


def handle_events():
    global sel
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYDOWN:
            if e.key in game_settings.KEY_LEFT:
                sel = (sel - 1) % len(picks)
                sounds.play('ui')
            elif e.key in game_settings.KEY_RIGHT:
                sel = (sel + 1) % len(picks)
                sounds.play('ui')
            elif e.key in (SDLK_SPACE, SDLK_RETURN):
                if choose(sel):
                    return                              # 고르면 남은 입력은 버림 (두 번 고르지 않게)
            elif SDLK_1 <= e.key <= SDLK_3:
                if choose(e.key - SDLK_1):
                    return
        elif e.type in (SDL_MOUSEMOTION, SDL_MOUSEBUTTONDOWN):
            mx, my = e.x, H - 1 - e.y
            for i in range(len(picks)):
                cx, cy = card_pos(i)
                if abs(mx - cx) < CARD_W / 2 and abs(my - cy) < CARD_H / 2:
                    if sel != i:
                        sounds.play('ui')                # 다른 카드로 옮길 때만
                    sel = i
                    if e.type == SDL_MOUSEBUTTONDOWN and choose(i):
                        return


def update():
    global clock
    clock += game_framework.frame_time


def draw():
    clear_canvas()
    play_mode.draw_world()
    box('shade', 0, 0, W, H, 0.7)
    say('%d층 클리어' % (server.floor + 1), W / 2, HUD_Y - 58, 28, 'l', 'center', 'pixel')
    title = '특별 강화 선택' if special else '강화 선택'
    if floors.is_boss(server.floor + 1):                       # 보스층 직전: 일반 1장 + 특별 1장
        title += ' (%d/2)' % (2 if special else 1)
    say(title, W / 2, HUD_Y - 96, 20,
        'y' if special else 'p', 'center', 'pixel')
    for i, c in enumerate(picks):
        if i != sel:
            draw_card(c, i, False)
    if picks:
        draw_card(picks[sel], sel, True)                         # 고른 카드는 맨 위에
    say('A/D 선택  ·  스페이스 결정 · 클릭', W / 2, 28, 16, 'g', 'center', 'pixel')
    update_canvas()


def draw_card(c, i, selected):
    """카드 한 장: AI 카드 테두리 위에 아이콘, 이름, 설명, 단계 칸과 Lv. 번호는 카드 밑에"""
    cx, cy = card_pos(i)
    if selected:
        cy += 10 + math.sin(clock * 3) * 2                       # 고른 카드는 살짝 떠오름
        img_draw('glow_y', cx, cy, CARD_W * 1.6, CARD_H * 1.3, 0.18 + 0.06 * math.sin(clock * 4))
    x1, x2, y1, y2 = cx - CARD_W / 2, cx + CARD_W / 2, cy - CARD_H / 2, cy + CARD_H / 2
    if art.card_ok:                                              # 테두리 그림: 0 보통, 1 고름(금테), 2 특별
        img_draw(IMG['a_cardw%d' % (2 if special else (1 if selected else 0))], cx, cy, CARD_W, CARD_H)
    else:
        box('px_gold' if selected or special else 'px_white', x1 - 3, y1 - 3, x2 + 3, y2 + 3,
            1.0 if selected else 0.3)
        box('panel', x1, y1, x2, y2)
    iy = cy + 72 + (math.sin(clock * 3 + i) * 3 if selected else 0)
    draw_icon(c, cx, iy)
    if c['name']:
        say(c['name'], cx, cy - 4, 24, 'y' if selected else 'w', 'center', 'pixel')
        for j, line in enumerate(c['desc']):
            say(line, cx, cy - 40 - j * 22, 16, 'w' if selected else 'g', 'center', 'pixel')
        if c in cards.SPECIAL:                                   # 특별 카드: 보스층에서만 효과
            say('보스층 전용', cx, cy - 40 - len(c['desc']) * 22 - 6, 14, 'l', 'center', 'pixel')
    else:                                                        # 이름 없는 카드(특별 카드): 효과를 이름 자리에 크게
        for j, line in enumerate(c['desc']):
            say(line, cx, cy - 4 - j * 30, 20, 'y' if selected else 'w', 'center', 'pixel')
    if c['max'] > 1:
        draw_level(c, cx, y1 + 58)
        lv = server.up.get(c['id'], 0)
        say('Lv.%d' % (lv + 1), cx, y1 + 42, 12, 'y' if selected else 'g', 'center', 'pixel')   # 고르면 오를 단계
    say('[%d]' % (i + 1), cx, y1 - 18, 16, 'y' if selected else 'g', 'center', 'pixel')


def draw_level(c, x, y):
    """강화 단계 칸: 금색 = 지금까지 오른 단계, 깜빡이는 칸 = 이번에 오를 단계, 빈 칸 = 남은 단계"""
    lv = server.up.get(c['id'], 0)
    n, w, gap = c['max'], 22, 6
    x0 = x - (n * w + (n - 1) * gap) / 2
    for k in range(n):
        x1 = x0 + k * (w + gap)
        box('px_white', x1 - 2, y - 6, x1 + w + 2, y + 6, 0.35)
        box('panel', x1, y - 4, x1 + w, y + 4)
        if k < lv:
            box('px_gold', x1, y - 4, x1 + w, y + 4)
        elif k == lv:
            box('px_gold', x1, y - 4, x1 + w, y + 4, 0.45 + 0.35 * math.sin(clock * 6))


def draw_icon(c, x, y):
    """카드 그림 (카드 위쪽 원 가운데): 공격 카드는 카드마다 다른 부채꼴, 빛 카드는 빛 조각, 이동 카드는 걷는 주인공.
    부채꼴 그림은 그림 가운데가 부채꼴 꼭짓점이라, 크기의 1/4 만큼 왼쪽에 두면 원 가운데에 옴"""
    cid = c['id']
    if c['icon'] == 'fan':
        img_draw('glow_y', x, y, 76, 76, 0.3)
        if cid == 'reach':                                       # 사거리: 작은 부채꼴 위로 더 멀리 뻗은 부채꼴
            img_draw('fan110', x - 20, y, 78, 78)
            img_draw('fan110', x - 20, y, 48, 48, 0.5)
        elif cid == 'arc':                                       # 공격 범위: 넓게 펼친 부채꼴
            img_draw('fan230', x - 8, y, 66, 66)
        elif cid == 'quick':                                     # 공격 속도: 잔상이 겹친 부채꼴
            for rad, a in ((0.6, 0.25), (0.3, 0.5), (0.0, 1.0)):
                img_draw('fan110', x - 16, y - 4, 64, 64, a, rad)
        elif cid == 'power':                                     # 공격력: 하얗게 빛나는 진한 부채꼴
            img_draw('glow_w', x, y, 48, 48, 0.4)
            img_draw('fan110', x - 16, y, 64, 64)
            img_draw('fan110', x - 16, y, 64, 64)
        elif cid == 'combo':                                     # 연속 공격: 겹친 부채꼴 두 개
            img_draw('fan110', x - 28, y, 64, 64, 0.5)
            img_draw('fan110', x - 10, y, 64, 64)
        else:
            img_draw('fan110', x - 16, y, 64, 64)
    elif c['icon'] == 'hero':
        img_draw('glow_l', x, y, 76, 76, 0.3)
        if player.Player.image:
            player.Player.image.draw(0, 1, x, y - 33, 66)       # 도트 2배 (주인공 키 33px)
    elif c['icon'] == 'heart':                                   # 보스층 하트: 빨간 하트 (도트 5배)
        img_draw('glow_r', x, y, 76, 76, 0.3)
        img_draw('i_heart', x, y, 45, 40)
    elif c['icon'] == 'shield':                                  # 방어막: 보랏빛 방패 (도트 5배)
        img_draw('glow_l', x, y, 76, 76, 0.4)
        img_draw('i_shield', x, y, 45, 45)
    elif c['id'] == 'burst':                                     # 빛 폭발: 크게 터지는 빛
        img_draw('glow_y', x, y, 96, 96, 0.7)
        img_draw('glow_w', x, y, 56, 56, 0.5)
        img_draw('i_light', x, y, 40, 40)
    elif c['id'] == 'spare':                                     # 비상등: 빨갛게 깜빡이는 빛
        img_draw('glow_r', x, y, 80, 80, 0.4 + 0.2 * math.sin(clock * 6))
        img_draw('i_light', x, y, 34, 34)
    elif c['id'] == 'nodark':                                    # 어둠 막기: 방패 앞의 빛
        img_draw('glow_l', x, y, 80, 80, 0.4)
        img_draw('i_shield', x, y, 50, 50, 0.6)
        img_draw('i_light', x, y, 26, 26)
    else:
        img_draw('glow_y', x, y, 64, 64, 0.4)
        img_draw('i_light', x, y, 34, 34)
