"""게임 방법 화면: 키 설명, 적 그림 + 체력 + 특징, 팁 3줄.
타이틀 메뉴·게임 중 F1·일시정지 메뉴에서 push 해서 띄우고, ESC·F1·스페이스·엔터·클릭으로 닫음 (pop)"""
from pico2d import (get_events, clear_canvas, update_canvas, SDL_QUIT, SDL_KEYDOWN, SDL_KEYUP,
                    SDL_MOUSEBUTTONDOWN, SDLK_ESCAPE, SDLK_F1, SDLK_SPACE, SDLK_RETURN)

from game_settings import W, H
import game_framework
import server
import sheet
import enemy
from draw_util import box, say

KEYS = [('WASD', '이동'), ('클릭', '바라보는 쪽으로 부채꼴 공격'), ('스페이스', '빛을 던져 앞을 밝힘'),
        ('ESC', '일시정지'), ('F1', '게임 방법')]
FOES = [                         # (enemies.png 줄, 체력, 설명 줄들). 적 이름은 쓰지 않고 그림으로 구분 (PRD 11.2)
    (0, 1, ['다가와서 부딪혀요']),
    (1, 1, ['쉬지 않고 뛰어다녀요', '공중에선 베이지 않아요']),
    (2, 2, ['닿으면 빛을 훔쳐 달아나요', '처치하면 돌려받아요']),
    (3, 3, ['빛을 맞혀야 벨 수 있어요', '가까우면 내려찍어요']),
]
TIPS = ['빛이 많을수록 멀리 보이지만, 적도 멀리서 알아채요',
        '빛은 시간이 지나면 줄어요. 빛 조각을 줍거나 적을 처치하면 다시 차요',
        '정해진 수만큼 처치하면 열쇠가 나와요. 열쇠를 들고 맵 위쪽 계단으로 가요']
img = None
clock = 0.0
OX = (W - 960) / 2               # 화면이 960보다 넓으면 배치 전체를 가운데로 옮기는 만큼


def init():
    global img, clock
    clock = 0.0
    img = sheet.load('enemies.png', 4, 5, per_row=True, pixel=enemy.ENEMY_PX[0],
                     heights=enemy.ENEMY_PX, eyes=True)       # 게임과 같은 적 그림 (한 번만 불러와서 같이 씀)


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
        elif e.type == SDL_KEYUP:
            if server.player:
                server.player.handle_event(e)                 # 게임 중에 열었으면 뗀 이동키도 기억
        elif clock > 0.2 and ((e.type == SDL_KEYDOWN and e.key in (SDLK_ESCAPE, SDLK_F1, SDLK_SPACE, SDLK_RETURN))
                              or e.type == SDL_MOUSEBUTTONDOWN):
            game_framework.pop_mode()                         # 닫으면 연 화면(타이틀, 게임, 일시정지)으로
            return


def update():
    global clock
    clock += game_framework.frame_time


def draw():
    """게임 방법 화면 (원래 960 너비에 맞춘 배치를 가운데로: 넓은 화면이면 OX 만큼 오른쪽으로)"""
    clear_canvas()
    box('dark', 0, 0, W, H)
    say('게임 방법', W / 2, H - 56, 32, 'l', 'center', 'pixel')
    say('키', OX + 90, 520, 20, 'y', 'left', 'pixel')
    for i, (key, desc) in enumerate(KEYS):                    # 키 모양 칸 + 설명
        y = 470 - i * 44
        box('px_gold', OX + 88, y - 16, OX + 192, y + 16, 0.6)
        box('panel', OX + 90, y - 14, OX + 190, y + 14)
        say(key, OX + 140, y, 16, 'y', 'center', 'pixel')
        say(desc, OX + 208, y, 16, 'w', 'left', 'pixel')
    say('적', OX + 520, 520, 20, 'y', 'left', 'pixel')
    for i, (row, hp, lines) in enumerate(FOES):               # 적 그림 + 체력 칸(벨 수 있는 횟수) + 특징
        yc = 468 - i * 74                                     # 줄 가운데: 그림과 글 묶음을 둘 다 이 높이에 맞춤
        dh = enemy.ENEMY_PX[row] * 2                          # 적마다 다른 그림 키
        if img:
            img.draw(int(clock * 6) % 4, row, OX + 556 - (16 if row == 3 else 0), yc - dh / 2, dh)   # 큰 그림자는 몸이 넓어서 왼쪽으로
        top = yc + (20 + len(lines) * 22) / 2                 # 체력 칸 + 설명 줄 묶음의 위쪽
        for k in range(hp):
            box('panel', OX + 620 + k * 14, top - 8, OX + 632 + k * 14, top)
            box('px_gold', OX + 621 + k * 14, top - 7, OX + 631 + k * 14, top - 1)
        for j, line in enumerate(lines):
            say(line, OX + 620, top - 26 - j * 22, 15, 'p', 'left', 'pixel')
    box('px_lav', OX + 80, 182, W - OX - 80, 183, 0.3)                  # 구분선
    say('팁', OX + 90, 158, 20, 'y', 'left', 'pixel')
    for j, tip in enumerate(TIPS):
        say('·  ' + tip, OX + 90, 124 - j * 30, 16, 'p', 'left', 'pixel')
    say('ESC 닫기', W / 2, 30, 16, 'g', 'center', 'pixel')
    update_canvas()
