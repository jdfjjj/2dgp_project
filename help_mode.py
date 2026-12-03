"""게임 방법 화면: 층 종류, 조작, 적, 팁 네 쪽을 화살표로 넘겨 봄 (1 / 4).
타이틀 메뉴·게임 중 F1·일시정지 메뉴에서 push 해서 띄움.
← → (A D)·화살표 클릭으로 넘기고, 스페이스·엔터는 다음 쪽 (마지막 쪽이면 닫기), ESC·F1 로 닫음 (pop)"""
from pico2d import (get_events, clear_canvas, update_canvas, SDL_QUIT, SDL_KEYDOWN, SDL_KEYUP,
                    SDL_MOUSEBUTTONDOWN, SDLK_ESCAPE, SDLK_F1, SDLK_SPACE, SDLK_RETURN, SDLK_LEFT, SDLK_RIGHT)

import game_settings
from game_settings import W, H
import game_framework
import server
import sheet
import enemy
import sounds
from draw_util import box, say

PAGES = ['층 종류', '조작', '적', '규칙']
FLOORS = [                       # (이름, 이름 색, 설명 줄들)
    ('사냥', 'y', ['정해진 수만큼 적을 처치하면 열쇠가 나와요']),
    ('추적', 'o', ['머리 위에 열쇠가 있는 큰 그림자를 쓰러뜨려요', '한 번 맞으면 달아나요']),
    ('정전', 'r', ['빛이 빨리 줄고, 가끔 불이 꺼져요', '대신 빛 조각이 많이 떨어져 있어요']),
    ('보스', 'l', ['5층마다 나와요']),
]
FLOOR_NOTE = ['4층부터 층 종류가 랜덤으로 나와요 (5층마다 보스)',
              '열쇠를 들고 맵 위쪽 계단으로 가면 다음 층이에요']
ARROW_X = 70                     # 화면 가운데(쪽 번호)에서 왼쪽·오른쪽 화살표까지 (px)
ARROW_Y = 45                     # 화살표·쪽 번호 높이
FOE_GAP = 280                    # 적 카드 사이 가로 간격 (px)
FOE_FEET = (400, 220)            # 적 카드 위 줄·아래 줄의 발 높이
KEYS = [('WASD', '이동'), ('좌클릭', '부채꼴모양으로 공격'), ('SPACE', '빛 던지기 (맞은 적은 기절)'),
        ('ESC', '일시정지'), ('F1', '게임 방법')]
FOES = [                         # (enemies.png 줄, 체력, 설명 줄들). 적 이름은 쓰지 않고 그림으로 구분 (PRD 11.2)
    (0, 1, ['닿으면 피해를 입어요']),
    (1, 1, ['점프하며 움직여요', '점프 중엔 공격이 안 통해요']),
    (2, 2, ['빛을 훔쳐 도망가요', '처치하면 돌려받아요']),
    (3, 3, ['빛으로 맞혀야 공격이 가능해요', '공격할수록 작아져요']),
    (4, 5, ['5층마다 나오는 보스', '빛으로 맞혀야 공격이 가능해요', '적을 소환하고 탄을 쏴요', '어둠을 퍼뜨려 시야를 가려요']),
]
TIPS = ['빛은 계속 줄어들고, 적을수록 시야가 좁아져요',
        '빛 조각을 줍거나 적을 처치하면 빛이 점점 채워져요',
        '정해진 수만큼 적을 처치하면 열쇠가 나와요. 열쇠를 들고 출구를 찾아요',
        '층을 깰 때마다 강화 카드를 골라요. 보스층 전엔 특별 카드도 골라요',
        '큰 적들의 공격 범위는 바닥에 미리 나타나요',
        '빛을 던질 때도 빛이 줄어요',
        '시간이 지날수록 적이 더 나타나요']
img = None
clock = 0.0
page = 0                         # 지금 보는 쪽 (0부터)
OX = (W - 960) / 2               # 화면이 960보다 넓으면 배치 전체를 가운데로 옮기는 만큼


def init():
    global img, clock, page
    clock = 0.0
    page = 0
    img = sheet.load('enemies.png', 4, 5, per_row=True, pixel=enemy.ENEMY_PX[0],
                     heights=enemy.ENEMY_PX, eyes=True)       # 게임과 같은 적 그림 (한 번만 불러와서 같이 씀)


def finish():
    pass


def pause():
    pass


def resume():
    pass


def turn(d):
    """d 쪽만큼 넘김 (처음·마지막 쪽에서 더 못 넘기면 그대로)"""
    global page
    p = max(0, min(len(PAGES) - 1, page + d))
    if p != page:
        page = p
        sounds.play('ui')


def handle_events():
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYUP:
            if server.player:
                server.player.handle_event(e)                 # 게임 중에 열었으면 뗀 이동키도 기억
        elif clock <= 0.2:
            continue                                          # 연 순간 누른 키·클릭으로 바로 닫히지 않게
        elif e.type == SDL_KEYDOWN:
            if e.key in (SDLK_ESCAPE, SDLK_F1):
                game_framework.pop_mode()                     # 닫으면 연 화면(타이틀, 게임, 일시정지)으로
                return
            if e.key in (SDLK_LEFT,) + game_settings.KEY_LEFT:
                turn(-1)
            elif e.key in (SDLK_RIGHT,) + game_settings.KEY_RIGHT:
                turn(1)
            elif e.key in (SDLK_SPACE, SDLK_RETURN):
                if page == len(PAGES) - 1:
                    game_framework.pop_mode()                 # 마지막 쪽에서 스페이스·엔터: 닫기
                    return
                turn(1)
        elif e.type == SDL_MOUSEBUTTONDOWN:
            mx, my = e.x, H - 1 - e.y
            if abs(my - ARROW_Y) < 30 and abs(mx - (W / 2 - ARROW_X)) < 40:
                turn(-1)
            elif abs(my - ARROW_Y) < 30 and abs(mx - (W / 2 + ARROW_X)) < 40:
                turn(1)


def update():
    global clock
    clock += game_framework.frame_time


def draw_arrow(x, y, d, on):
    """도트 화살표 (d = -1 왼쪽, 1 오른쪽). on 이 아니면 (더 못 넘기면) 흐리게"""
    a = 1.0 if on else 0.2
    for i in range(7):                                        # 끝으로 갈수록 짧아지는 세로 막대 7개
        hx = x + d * (i * 2 - 6)
        hh = (7 - i) * 2
        box('px_gold', hx - 1, y - hh, hx + 1, y + hh, a)


def draw_tabs():
    """맨 위: 제목 + 쪽 이름 줄 (지금 쪽은 금색 + 밑줄)"""
    say('게임 방법', W / 2, H - 50, 32, 'l', 'center', 'pixel')
    gap = 150
    x0 = W / 2 - gap * (len(PAGES) - 1) / 2
    for i, name in enumerate(PAGES):
        x = x0 + i * gap
        say(name, x, H - 104, 18, 'y' if i == page else 'g', 'center', 'pixel')
        if i == page:
            box('px_gold', x - 36, H - 124, x + 36, H - 122)
    box('px_lav', OX + 80, H - 140, W - OX - 80, H - 139, 0.3)          # 구분선


def draw_floors():
    for i, (name, col, lines) in enumerate(FLOORS):          # 이름 칸 + 설명
        y = 432 - i * 70
        box('px_gold', OX + 178, y - 18, OX + 282, y + 18, 0.6)
        box('panel', OX + 180, y - 16, OX + 280, y + 16)
        say(name, OX + 230, y, 20, col, 'center', 'pixel')
        top = y + (len(lines) - 1) * 12
        for j, line in enumerate(lines):
            say(line, OX + 310, top - j * 24, 17, 'p', 'left', 'pixel')
    for j, note in enumerate(FLOOR_NOTE):
        say('·  ' + note, OX + 180, 150 - j * 30, 16, 'w', 'left', 'pixel')


def draw_keys():
    for i, (key, desc) in enumerate(KEYS):                    # 키 모양 칸 + 설명
        y = 420 - i * 60
        box('px_gold', OX + 248, y - 20, OX + 372, y + 20, 0.6)
        box('panel', OX + 250, y - 18, OX + 370, y + 18)
        say(key, OX + 310, y, 18, 'y', 'center', 'pixel')
        say(desc, OX + 396, y, 18, 'w', 'left', 'pixel')


def draw_foes():
    """적 카드: 위 줄 3개, 아래 줄 2개. 칸마다 적 그림(발이 같은 높이) + 체력 칸(벨 수 있는 횟수) + 특징"""
    for i, (row, hp, lines) in enumerate(FOES):
        line = 0 if i < 3 else 1
        n = 3 if line == 0 else len(FOES) - 3
        x = W / 2 + ((i if line == 0 else i - 3) - (n - 1) / 2) * FOE_GAP
        feet = FOE_FEET[line]
        dh = enemy.ENEMY_PX[row] * 2                          # 적마다 다른 그림 키
        if img:
            img.draw(int(clock * 6) % 4, row, x, feet, dh)
        for k in range(hp):                                   # 체력 칸: 가운데 정렬
            bx = x - hp * 7 + k * 14
            box('panel', bx, feet - 22, bx + 12, feet - 14)
            box('px_gold', bx + 1, feet - 21, bx + 11, feet - 15)
        for j, text in enumerate(lines):
            say(text, x, feet - 40 - j * 22, 16, 'p', 'center', 'pixel')


def draw_tips():
    for j, tip in enumerate(TIPS):
        say('·  ' + tip, OX + 130, 445 - j * 56, 18, 'p', 'left', 'pixel')


def draw():
    """게임 방법 화면 (원래 960 너비에 맞춘 배치를 가운데로: 넓은 화면이면 OX 만큼 오른쪽으로)"""
    clear_canvas()
    box('dark', 0, 0, W, H)
    draw_tabs()
    (draw_floors, draw_keys, draw_foes, draw_tips)[page]()
    draw_arrow(W / 2 - ARROW_X, ARROW_Y, -1, page > 0)
    draw_arrow(W / 2 + ARROW_X, ARROW_Y, 1, page < len(PAGES) - 1)
    say('%d / %d' % (page + 1, len(PAGES)), W / 2, ARROW_Y, 18, 'w', 'center', 'pixel')
    say('A·D 넘기기   ESC 닫기', W - OX - 30, ARROW_Y, 13, 'g', 'right', 'pixel')
    update_canvas()
