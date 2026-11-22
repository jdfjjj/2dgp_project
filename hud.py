import draw_util
import server
import enemy
import floors
import game_settings
from game_settings import W, H, HUD_Y
from draw_util import img_draw, box, say, get_font, text_width

BAR_W, BAR_H = 200, 12                   # 빛 게이지 크기 (화면 가운데, 맵 맨 위에 작게)
BAR_TICKS = 10                           # 게이지를 나누는 칸 수


def draw():
    """화면 위쪽 정보창: 하트, 그 아래 가운데에 빛 게이지"""
    draw_util.CAM = None                                             # 정보창은 화면 기준으로 (원근 투영 끄기)
    box('dark', 0, HUD_Y, W, H)                                      # 정보창 배경 (바닥이 비치지 않게)
    box('px_lav', 0, HUD_Y, W, HUD_Y + 1, 0.25)                      # 정보창 아래 경계선
    draw_hearts((HUD_Y + H) / 2)
    draw_goal((HUD_Y + H) / 2)
    draw_floor((HUD_Y + H) / 2)
    draw_light_bar(HUD_Y - 18)


def draw_hearts(y):
    """하트: 남은 하트는 빨갛게, 잃은 하트는 비어 있게 (도트 3배)"""
    p = server.player
    for i in range(game_settings.MAX_HEARTS):
        name = 'i_heart' if i < p.hearts else 'i_heart_e'
        img_draw(name, 32 + i * 36, y, 27, 24)


def draw_goal(y):
    """목표 (정보창 가운데): 처치해야 할 수만큼 적 얼굴, 처치한 칸은 흐리게 긋고, 열쇠를 들면 열쇠 그림"""
    x = W / 2
    if server.has_key:
        img_draw('glow_y', x, y, 44, 44, 0.5)
        img_draw('i_key', x, y, 33, 15)
        return
    img = enemy.Enemy.image
    n = server.need
    x0 = x - (n - 1) * 11
    for i in range(n):
        done = i < server.kills
        xi = x0 + i * 22
        if img:
            img.draw(0, 0, xi, y - 9, 18, alpha=0.3 if done else 1.0)
        if done:
            img_draw('px_lav', xi, y, 3, 22, 1.0, -0.7)


def draw_floor(y):
    """오른쪽 위: 지금 층과 층 종류 (예: 3층 사냥)"""
    f = server.floor
    name = floors.KIND_NAME[floors.kind(f)]
    x = W - 26
    say(name, x, y, 16, 'g', 'right', 'pixel')
    x -= text_width(get_font(16, 'pixel'), name, 16) + 10
    say('%d층' % (f + 1), x, y, 24, 'p', 'right', 'pixel')


def draw_light_bar(y):
    """빛 게이지: 화면 가운데에 칸으로 나뉜 금빛 막대. 차 있는 끝에 빛 번짐"""
    cap = server.ST['light_cap']
    k = max(0.0, min(1.0, server.light_t / cap))
    x1, x2 = W / 2 - BAR_W / 2 + 10, W / 2 + BAR_W / 2 + 10
    box('shade', x1 - 34, y - 14, x2 + 8, y + 14, 0.6)               # 뒤 배경
    img_draw('glow_y', x1 - 18, y, 30 + 16 * k, 30 + 16 * k, 0.25 + 0.55 * k)
    img_draw('i_light', x1 - 18, y, 18, 18)
    box('px_white', x1 - 2, y - BAR_H / 2 - 2, x2 + 2, y + BAR_H / 2 + 2, 0.25)
    box('panel', x1, y - BAR_H / 2, x2, y + BAR_H / 2)
    if k > 0:
        fx = x1 + (x2 - x1) * k
        box('bar_gold', x1, y - BAR_H / 2, fx, y + BAR_H / 2)
        box('px_white', x1, y + 2, fx, y + 5, 0.35)                  # 윗부분 반짝임
        img_draw('glow_y', fx, y, 30, 30, 0.7)
    for i in range(1, BAR_TICKS):                                    # 칸 나눔 선
        tx = x1 + (x2 - x1) * i / BAR_TICKS
        box('panel', tx - 1, y - BAR_H / 2, tx + 1, y + BAR_H / 2, 0.9)
