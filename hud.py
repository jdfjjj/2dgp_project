import math
import draw_util
import server
import enemy
import floors
import game_settings
from game_settings import W, H, HUD_Y
from draw_util import img_draw, box, say
import tension
import juice

BAR_W, BAR_H = 300, 14                   # 빛 게이지 크기 (화면 가운데, 맵 맨 위에 작게)
BAR_TICKS = 10                           # 게이지를 나누는 칸 수
LOW_LIGHT = 3.0                          # 빛이 이보다 적으면 게이지가 빨갛게 깜빡임 (빛 던지기 두 번쯤)
BTN = 44                                 # 오른쪽 아래 공격·던지기 버튼 크기 (px)
BOSS_CELLS = 9                           # 보스층 목표 칸 수 (보스 5 + 큰 그림자 3 + 그림자 1)
HUD_LINE = HUD_Y                          # 정보창 아래 경계선


def draw():
    """화면 위쪽 정보창 (HUD_LINE 위): 왼쪽 하트, 가운데 목표(적 얼굴)와 그 아래 빛 게이지, 오른쪽 층.
    오른쪽 아래에는 공격·던지기 버튼 (대기시간이 차오름). 보스층은 정보창 바로 아래에 보스 게이지"""
    draw_util.CAM = None                                             # 정보창은 화면 기준으로 (원근 투영 끄기)
    juice.reset()                                                    # 정보창은 흔들리지 않게
    tension.draw()                                                   # 긴장감: 게임 화면 테두리가 붉게 (정보창보다 먼저)
    box('dark', 0, HUD_LINE, W, H)                                   # 정보창 배경 (바닥이 비치지 않게)
    box('px_lav', 0, HUD_LINE, W, HUD_LINE + 1, 0.25)                # 정보창 아래 경계선
    draw_hearts((HUD_LINE + H) / 2)
    draw_goal(H - 18)                                                # 적 얼굴 (게임 화면 맨 위에 붙게)
    draw_floor((HUD_LINE + H) / 2)
    draw_light_bar(HUD_LINE + 15)                                    # 빛 게이지 (적 얼굴과 8px, 경계선과 8px)
    draw_buttons()
    if floors.is_boss(server.floor):
        draw_boss_bar(W / 2, HUD_LINE - 30)                          # 보스층: 정보창 바로 아래 게임 화면에 보스 게이지


def draw_hearts(y):
    """하트: 남은 하트는 빨갛게, 잃은 하트는 비어 있게 (도트 3배). 남은 방어막은 하트 뒤에 보랏빛 방패로"""
    p = server.player
    n = p.max_hearts
    for i in range(n):
        name = 'i_heart' if i < p.hearts else 'i_heart_e'
        img_draw(name, 32 + i * 36, y, 27, 24)
    for i in range(p.shield):
        img_draw('i_shield', 38 + (n + i) * 36, y, 27, 27)


def draw_goal(y):
    """목표 (정보창 가운데): 처치해야 할 수만큼 적 얼굴 (도트 2배, 뒤에 은은한 후광), 처치한 칸은 흐리게 긋고, 열쇠를 들면 열쇠 그림"""
    x = W / 2
    if server.has_key:
        img_draw('glow_y', x, y, 56, 56, 0.5)
        img_draw('i_key', x, y, 44, 20)
        return
    if server.key:                                   # 열쇠가 떨어졌는데 아직 안 주움: 열쇠 그림이 깜빡임
        a = 0.5 + 0.5 * math.sin(server.play_time * 6)
        img_draw('glow_y', x, y, 64, 64, 0.3 + 0.4 * a)
        img_draw('i_key', x, y, 44, 20, 0.5 + 0.5 * a)
        return
    if floors.is_boss(server.floor):                 # 보스층: 목표는 게임 화면 위쪽 보스 게이지로 (draw_boss_bar)
        return
    if floors.kind(server.floor) == 'chase':         # 추적층: 열쇠 + 큰 그림자 얼굴 (열쇠를 가진 큰 그림자를 찾기)
        img_draw('glow_y', x - 26, y, 44, 44, 0.4)
        img_draw('i_key', x - 26, y, 30, 14)
        img_draw('glow_l', x + 18, y, 48, 48, 0.45)
        if enemy.Enemy.image:
            enemy.Enemy.image.draw(0, 3, x + 18, y - 15, 30)
        return
    img = enemy.Enemy.image
    n = server.need
    x0 = x - (n - 1) * 18
    for i in range(n):
        done = i < server.kills
        xi = x0 + i * 36
        img_draw('glow_l', xi, y, 52, 52, 0.12 if done else 0.45)    # 얼굴 뒤 후광 (처치하면 흐려짐)
        if img:
            img.draw(0, 0, xi, y - 16, 32, alpha=0.3 if done else 1.0)   # 도트 2배
        if done:
            img_draw('px_lav', xi, y, 3, 34, 1.0, -0.7)


def draw_boss_bar(x, y):
    """보스층: 게임 화면 맨 위 가운데(정보창 바로 아래)에 보스 얼굴 + 남은 칸 (보스 5 + 큰 그림자 3 + 그림자 1 = 9칸).
    지금 벨 수 있으면(빛을 맞았거나 마지막 그림자) 금색, 아니면 보라. 마지막 그림자까지 처치하면 안 그림"""
    e = next((o for o in server.enemies if o.boss_line), None)
    if not e:
        return
    left = e.hp + {'boss': 4, 'brute': 1}.get(e.kind, 0)
    gold = e.expose_t > 0 or not e.armor
    w, gap = 20, 3
    total = BOSS_CELLS * (w + gap) - gap
    x0 = x - total / 2 + 24                                          # 왼쪽 보스 얼굴 자리만큼 오른쪽으로
    box('shade', x0 - 52, y - 24, x0 + total + 10, y + 24, 0.5)      # 뒤 바탕 (게임 화면 위에서도 잘 보이게)
    img_draw('glow_l', x0 - 26, y, 56, 56, 0.45)
    if enemy.Enemy.image:
        enemy.Enemy.image.draw(0, 4, x0 - 26, y - 20, 40)             # 보스 얼굴 (도트 1배)
    for i in range(BOSS_CELLS):
        x1 = x0 + i * (w + gap)
        box('panel', x1 - 1, y - 7, x1 + w + 1, y + 7)
        if i < left:
            box('px_gold' if gold else 'px_lav', x1, y - 6, x1 + w, y + 6)


def draw_floor(y):
    """오른쪽 위: 층 시작 화면 제목과 같은 글자를 작게 (예: 3층 - 사냥)"""
    f = server.floor
    say('%d층 - %s' % (f + 1, floors.KIND_NAME[floors.kind(f)]), W - 26, y, 22, 'l', 'right', 'pixel')


def draw_light_bar(y):
    """빛 게이지: 화면 가운데에 칸으로 나뉜 금빛 막대. 차 있는 끝에 빛 번짐.
    빛이 LOW_LIGHT 보다 적으면 게이지와 아이콘 빛이 빨갛게 깜빡임"""
    cap = server.ST['light_cap']
    k = max(0.0, min(1.0, server.light_t / cap))
    low = server.light_t < LOW_LIGHT
    blink = 0.5 + 0.5 * math.sin(server.play_time * 10) if low else 0.0
    glow = 'glow_r' if low else 'glow_y'
    x1, x2 = W / 2 - BAR_W / 2 + 10, W / 2 + BAR_W / 2 + 10
    box('shade', x1 - 34, y - 14, x2 + 8, y + 14, 0.6)               # 뒤 배경
    img_draw(glow, x1 - 18, y, 30 + 16 * k, 30 + 16 * k, 0.25 + 0.55 * k + 0.3 * blink)
    img_draw('i_light', x1 - 18, y, 18, 18)
    box('px_red' if low else 'px_white', x1 - 2, y - BAR_H / 2 - 2, x2 + 2, y + BAR_H / 2 + 2,
        0.4 + 0.5 * blink if low else 0.25)
    box('panel', x1, y - BAR_H / 2, x2, y + BAR_H / 2)
    if k > 0:
        fx = x1 + (x2 - x1) * k
        box('px_red' if low else 'bar_gold', x1, y - BAR_H / 2, fx, y + BAR_H / 2, 0.6 + 0.4 * blink if low else 1.0)
        box('px_white', x1, y + 2, fx, y + 5, 0.35)                  # 윗부분 반짝임
        img_draw('glow_y', fx, y, 30, 30, 0.7)
    for i in range(1, BAR_TICKS):                                    # 칸 나눔 선
        tx = x1 + (x2 - x1) * i / BAR_TICKS
        box('panel', tx - 1, y - BAR_H / 2, tx + 1, y + BAR_H / 2, 0.9)


def draw_buttons():
    """오른쪽 아래: 공격(클릭)·던지기(스페이스) 버튼. 쓰고 나면 어둡게 덮였다가 대기시간만큼 아래부터 차오름.
    쓸 수 있으면 금테, 빛이 모자라 던질 수 없으면 던지기 버튼은 빨간 테"""
    p = server.player
    st = server.ST
    y = 56
    draw_button(W - 118, y, 'fan', p.atk_cd / max(st['slash_cd'], 0.01), '클릭', False)
    draw_button(W - 56, y, 'light', p.throw_cd / max(st['throw_cd'], 0.01), 'SPACE',
                server.light_t < st['throw_cost'])


def draw_button(x, y, icon, k, key, blocked):
    """버튼 하나. k: 남은 대기시간 비율 (1 → 0), blocked: 지금 쓸 수 없는지 (빛 부족)"""
    s = BTN / 2
    x1, x2, y1, y2 = x - s, x + s, y - s, y + s
    ready = k <= 0 and not blocked
    border = 'px_red' if blocked else ('px_gold' if ready else 'px_white')
    box(border, x1 - 2, y1 - 2, x2 + 2, y2 + 2, 0.9 if ready or blocked else 0.25)
    box('panel', x1, y1, x2, y2)
    if icon == 'fan':                                                # 부채꼴은 그림 가운데가 꼭짓점이라 왼쪽으로 조금
        img_draw('glow_y', x, y, 40, 40, 0.3 if ready else 0.1)
        img_draw('fan110', x - 9, y, 36, 36)
    else:
        img_draw('glow_y', x, y, 40, 40, 0.4 if ready else 0.1)
        img_draw('i_light', x, y, 22, 22)
    if k > 0:                                                        # 남은 대기시간만큼 위쪽을 덮음 (아래부터 차오름)
        box('shade', x1, y2 - (y2 - y1) * min(1.0, k), x2, y2, 0.85)
    if blocked:
        box('shade', x1, y1, x2, y2, 0.6)
    say(key, x, y1 - 14, 12, 'g', 'center', 'pixel')
