"""게임 전체가 같이 쓰는 객체와 값, 그리고 게임 규칙(공격, 피해, 처치)을 모아 두는 곳
여러 파일이 서로 찾아야 하는 객체(주인공, 적 등)와 게임 상태(빛의 양 등)를 여기에 두고 꺼내 씀"""
import math
import random

import game_settings
import game_world
import level
import effects
import items
import floors
import cards
import sounds
import shot
import juice

player = None
enemies = []
orbs = []
pickups = []
dead_t = 0.0                               # 쓰러진 뒤 게임 오버까지 남은 시간
play_time = 0.0                            # 이번 판 플레이 시간
floor = 0                                  # 지금 층 (0부터, 화면에는 +1)
kills = 0                                  # 이번 층에서 처치한 적 수
need = 0                                   # 열쇠에 필요한 처치 수
has_key = False                            # 열쇠를 들고 있는지
key = None                                 # 바닥에 떨어진 열쇠
cleared = False                            # 열쇠를 들고 출구에 들어갔는지 (다음 층으로)
locked_t = 0.0                             # '잠김' 표시를 다시 띄우기까지 남은 시간
ascend_t = 0.0                             # 출구 계단을 걸어 올라가는 중 남은 시간 (0이면 아님)
dark_t = 0.0                               # 보스 어둠: 시야가 줄어든 남은 시간
out_t = 0.0                                # 정전층: 불이 꺼져 있는 남은 시간
out_cd = 0.0                               # 정전층: 다음에 불이 꺼질 때까지 남은 시간
shots = []                                 # 보스가 쏜 어둠 탄
summons = []                               # 보스가 불러내는 중인 그림자: [나타나기까지 남은 시간, x, y, 적 클래스]
spawn_t = 0.0                              # 다음 적 증원까지 남은 시간
spawn_cap = 0                              # 살아 있는 적이 이 수보다 적을 때만 증원 (층 시작 때 적 수)
up = {}                                    # 강화 카드 단계 {카드 id: 단계}
spare_used = False                         # 비상등을 이번 층에 썼는지
light_t = game_settings.START_LIGHT        # 지금 빛의 양 (2주차부터 시간이 지나면 줄어듦)
ST = dict(game_settings.BASE_STATS)        # 주인공 능력치 (3주차에 강화 카드로 오름)


def apply_upgrades():
    """강화 단계(up)에 맞춰 능력치를 기본값에서 다시 계산"""
    ST.clear()
    ST.update(game_settings.BASE_STATS)
    ST['kill_light'] = game_settings.KILL_LIGHT
    ST['start_light'] = game_settings.START_LIGHT
    for c in cards.ALL:
        lv = up.get(c['id'], 0)
        if lv:
            cards.apply(ST, c, lv)


def new_run():
    """새 판 시작: 시작 층(START_FLOOR, 보통 1층)부터, 강화 없음, 플레이 시간 0, 빛은 처음 빛으로"""
    global floor, play_time, light_t
    floors.new_run()
    floor, play_time = game_settings.START_FLOOR, 0.0
    up.clear()
    apply_upgrades()
    light_t = ST['start_light']


def light_radius():
    """빛이 많을수록 넓게 보임: 빛 0이면 LIGHT_BASE, 빛 4 이상이면 시야 최대.
    보스 어둠(dark_t) 동안은 BOSS_DARK_SIGHT 로 줄어듦 (처음과 끝 0.3초는 부드럽게)"""
    k = min(1.0, light_t / 4.0)
    r = game_settings.LIGHT_BASE + (ST['sight'] - game_settings.LIGHT_BASE) * k
    if floors.kind(floor) == 'dark':                 # 정전층: 시야가 조금 더 좁음
        r *= game_settings.DARK_SIGHT
        r += (min(r, game_settings.BLACKOUT_SIGHT) - r) * blackout_k()   # 불이 꺼지면 시야가 거의 없어짐
    if dark_t > 0:
        f = max(0.0, min(1.0, (game_settings.BOSS_DARK_TIME - dark_t) / 0.3, dark_t / 0.3))
        r += (min(r, game_settings.BOSS_DARK_SIGHT) - r) * f
    return r


def update_blackout(dt):
    """정전층: 가끔 불이 잠깐 꺼짐 (꺼져 있는 동안은 빛이 줄지 않음)"""
    global out_t, out_cd
    if floors.kind(floor) != 'dark' or ascend_t > 0 or cleared or player.hearts <= 0:
        return
    if out_t > 0:
        out_t = max(0.0, out_t - dt)
        return
    out_cd -= dt
    if out_cd <= 0:
        out_t = game_settings.BLACKOUT_TIME
        out_cd = random.uniform(*game_settings.BLACKOUT_GAP)
        sounds.play('steal', 0.7)


def reset_blackout():
    """층을 시작할 때: 불이 켜진 채로, 첫 정전까지 시간을 새로 정함"""
    global out_t, out_cd
    out_t = 0.0
    out_cd = random.uniform(*game_settings.BLACKOUT_GAP)


def blackout_k():
    """불이 꺼진 정도 0~1: 처음 0.4초는 탁탁 깜빡이다 꺼지고, 끝날 때 0.25초 동안 다시 켜짐"""
    if out_t <= 0:
        return 0.0
    e = game_settings.BLACKOUT_TIME - out_t
    if e < 0.4:
        return 1.0 if int(e / 0.1) % 2 == 0 else 0.0
    return min(1.0, out_t / 0.25)


def update_dark(dt):
    """보스 어둠이 남은 시간을 줄임"""
    global dark_t
    dark_t = max(0.0, dark_t - dt)


def update_light(dt):
    """시간이 지나면 빛이 조금씩 줄어듦 (층이 올라갈수록 빨리)"""
    global light_t, spare_used
    if out_t <= 0:                                   # 정전층에서 불이 꺼져 있는 동안은 빛이 안 줄어듦
        light_t = max(0.0, light_t - floors.light_decay(floor) * dt)
    if light_t <= 0 and boss_st('spare') and not spare_used:     # 비상등: 빛이 다 떨어지면 한 번 채워 줌
        spare_used = True
        add_light(game_settings.SPARE_LIGHT)
        effects.flash2(player.x, player.y + 30, 3, 130)
        sounds.play('gold')
        effects.text(player.x, player.y + 70, '+%d' % game_settings.SPARE_LIGHT, 'y', icon='i_light')


def boss_st(key):
    """특별 강화 능력치: 보스층에서만 켜짐"""
    return ST[key] if floors.is_boss(floor) else 0


def add_light(v):
    """빛을 채움 (최대 빛을 넘지 않게)"""
    global light_t
    light_t = min(ST['light_cap'], light_t + v)


def reset_floor():
    """층을 새로 시작할 때: 빛을 채우고, 목록과 처치 수, 열쇠, 증원 시간을 비움"""
    global light_t, dead_t, enemies, orbs, pickups, kills, need, has_key, key, cleared, locked_t, ascend_t
    global spawn_t, spawn_cap, dark_t, shots, summons, spare_used
    spare_used = False
    light_t = min(ST['light_cap'], light_t + ST['start_light'] - game_settings.START_LIGHT)   # 빛은 층을 넘어가도 이어짐 (층마다 빛 카드만큼 더)
    dead_t = 0.0
    enemies, orbs, pickups = [], [], []
    kills = need = 0
    has_key, key, cleared, locked_t, ascend_t = False, None, False, 0.0, 0.0
    spawn_t, spawn_cap = floors.spawn_every(floor), 0
    dark_t, shots, summons = 0.0, [], []
    reset_blackout()


def player_attack():
    """부채꼴 공격: 사거리 안, 각도 안, 벽에 가리지 않은 적에게 피해"""
    p = player
    ang = math.atan2(p.fy, p.fx)
    half = math.radians(ST['arc']) / 2
    effects.slash(p.x, p.y, ang, ST['reach'], ST['arc'])
    sounds.play('atk')
    for s in shots[:]:                              # 보스 어둠 탄: 부채꼴 안이면 지움
        dx, dy = s.x - p.x, s.y - p.y
        d = math.hypot(dx, dy)
        diff = abs((math.atan2(dy, dx) - ang + math.pi) % math.tau - math.pi)
        if d <= ST['reach'] + game_settings.BOSS_SHOT_R and (d < 16 or diff <= half):
            remove_shot(s)
            effects.burst(s.x, s.y + 16, 'px_lav', 8, 100)
            sounds.play('block')
    for e in enemies[:]:
        if e.hop_t > 0:                                  # 공중에 뜬 튀는 그림자는 안 맞음
            continue
        dx, dy = e.x - p.x, e.y - p.y
        d = math.hypot(dx, dy)
        if d > ST['reach'] + e.r:
            continue
        diff = abs((math.atan2(dy, dx) - ang + math.pi) % math.tau - math.pi)   # 바라보는 방향과의 각도 차이
        if d > e.r and diff > half:
            continue
        if not level.can_see(p.x, p.y, e.x, e.y):
            continue
        hit_enemy(e, ST['dmg'], dx / max(d, 1), dy / max(d, 1))


def hit_enemy(e, dmg, nx, ny):
    """적에게 피해. 큰 그림자는 빛을 맞아 금빛일 때만 베이고, 다 베이면 기본 그림자로 변함"""
    if e.keyed and not e.scared:                     # 열쇠를 가진 큰 그림자: 한 번 맞으면 그때부터 달아남
        e.scared = True
        e.state = 'flee'
        e.last_seen, e.lost_t = (player.x, player.y), 0.0
        e.show_mark('!')
    if e.armor and e.expose_t <= 0:
        effects.burst(e.x, e.y + 16, 'px_white', 6, 80)     # 튕겨 냄
        sounds.play('block')
        e.knock(nx, ny)
        return
    e.hp -= dmg
    effects.flash(e.x, e.y + 18, 1, 64)                  # 타격 불꽃    
    sounds.play('hit')
    effects.burst(e.x, e.y + 8, 'px_gold' if e.armor else 'px_lav', 8)
    if e.hp <= 0:
        if e.armor:
            shrink(e)
        else:
            kill(e)
    else:
        e.knock(nx, ny)


def shrink(e):
    """세 번 베인 큰 그림자: 크게 터지면서 그 자리에 기본 그림자가 생겨 바로 쫓아옴 (처치로는 안 셈)"""
    if e in enemies:
        enemies.remove(e)
        game_world.remove_object(e)
        effects.dying(e)                           # 큰 몸이 찌그러지며 사라짐
        sounds.play('kill')
        if e.boss:
            juice.hitstop(game_settings.STOP_BIG)  # 보스가 큰 그림자로 바뀌는 순간만 잠깐 멈춤
            juice.shake(game_settings.SHAKE_BOSS, 0.5)
            juice.flash()
        juice.shake(game_settings.SHAKE_BIG if e.boss else game_settings.SHAKE_SLAM, 0.35)
        effects.burst(e.x, e.y + 16, 'px_lav', 20, 200)
        effects.burst(e.x, e.y + 16, 'px_gold', 10, 140)
        small = e.__class__('brute' if e.boss else 'blob', e.x, e.y)   # 같은 Enemy 클래스로: 보스는 큰 그림자로, 큰 그림자는 그림자로
        small.alert()
        small.boss_line = e.boss_line             # 보스에서 이어진 적이면 그대로 (마지막 그림자를 처치하면 열쇠)
        if e.keyed and key is None and not has_key:   # 추적층: 열쇠를 가진 큰 그림자를 쓰러뜨리면 열쇠가 나옴
            drop_key(e.x, e.y)
        enemies.append(small)
        game_world.add_object(small, game_world.LAYER_CHAR)


def earns_key(e):
    """이 적을 처치하면 열쇠가 나오는지: 보스층은 보스에서 이어진 마지막 그림자, 추적층은 열쇠를 가진 적, 나머지는 처치 수"""
    k = floors.kind(floor)
    if k == 'boss':
        return e.boss_line
    if k == 'chase':
        return e.keyed
    return kills >= need


def kill(e):
    """적 처치: 납작해지며 사라지고, 빛 도둑이 들고 있던 빛은 떨어뜨리고, 빛이 1 참.
    처치 수가 열쇠 조건을 채우면 그 자리에 열쇠가 떨어짐"""
    global kills
    if e in enemies:
        enemies.remove(e)
        game_world.remove_object(e)
        effects.dying(e)                           # 납작해지며 사라지는 모습
        sounds.play('kill')
        effects.burst(e.x, e.y + 8, 'px_lav', 14, 160)
        effects.burst(e.x, e.y + 8, 'px_white', 6, 120)
        if e.carry > 0:
            drop_light(e.x, e.y, e.carry)
        add_light(ST['kill_light'])
        kills += 1
        if key is None and not has_key and earns_key(e):
            drop_key(e.x, e.y)


def summon(e, n):
    """보스가 그림자를 불러냄: 소리가 먼저 나고, 보스 둘레의 나타날 자리에 보랏빛 기운이 피어오르다가
    BOSS_SUMMON_DELAY 뒤에 그림자 n마리가 나타나 바로 쫓아옴 (살아 있는 적 + 나타날 적이 BOSS_CAP 이면 그만)"""
    n = min(n, game_settings.BOSS_CAP - len(enemies) - len(summons))
    if n <= 0:
        return
    sounds.play('summon')
    for i in range(n):
        a = math.tau * i / n + random.random()
        x, y = level.near_floor(e.x + math.cos(a) * 60, e.y + math.sin(a) * 60)
        summons.append([game_settings.BOSS_SUMMON_DELAY, x, y, e.__class__])
        effects.flash2(x, y + 14, 2, 110, game_settings.BOSS_SUMMON_DELAY)   # 나타날 자리에서 보랏빛 그림자가 먼저 피어오름


def update_summons(dt):
    """불러내는 중인 그림자: 시간이 다 되면 그 자리에 나타나 바로 쫓아옴 (층을 통과했거나 쓰러졌으면 안 나타남)"""
    for sm in summons[:]:
        sm[0] -= dt
        if sm[0] > 0:
            continue
        summons.remove(sm)
        if cleared or player.hearts <= 0:
            continue
        s = sm[3]('blob', sm[1], sm[2])               # 같은 Enemy 클래스로 그림자를 만듦
        s.alert()
        enemies.append(s)
        game_world.add_object(s, game_world.LAYER_CHAR)
        effects.burst(sm[1], sm[2] + 8, 'px_lav', 10, 120)


def boss_dark(e):
    """보스 어둠: 시야가 BOSS_DARK_TIME 동안 BOSS_DARK_SIGHT 로 줄어듦 (빛 뺏김 소리, 보스 둘레로 보랏빛이 터짐)"""
    global dark_t
    if boss_st('nodark'):                          # 어둠 막기 (특별 강화): 시야는 그대로
        sounds.play('block')
        effects.burst(e.x, e.y + 30, 'px_lav', 24, 220)
        return
    dark_t = game_settings.BOSS_DARK_TIME
    sounds.play('steal')
    juice.shake(game_settings.SHAKE_BIG, 0.4)      # 보스 어둠이 터지면 크게 흔들림
    effects.burst(e.x, e.y + 30, 'px_lav', 24, 220)


def boss_shots(e, turn=0.0):
    """보스가 사방으로 어둠 탄을 BOSS_SHOT_N 개 쏨 (turn 0.5 면 첫 번째 사이사이로 어긋나게)"""
    n = game_settings.BOSS_SHOT_N
    for i in range(n):
        a = math.tau * (i + turn) / n
        s = shot.Shot(e.x, e.y, math.cos(a), math.sin(a))
        shots.append(s)
        game_world.add_object(s, game_world.LAYER_FX)


def remove_shot(s):
    if s in shots:
        shots.remove(s)
        game_world.remove_object(s)


def player_throw():
    """빛 던지기: 빛을 써서, 손에서 바라보는 방향으로 빛 구슬을 날림"""
    global light_t
    p = player
    light_t -= ST['throw_cost']
    sounds.play('throw')
    hx, hy = p.hand()
    o = items.Orb(hx, hy, p.fx, p.fy)
    orbs.append(o)
    game_world.add_object(o, game_world.LAYER_FX)


def remove_orb(o):
    if o in orbs:
        orbs.remove(o)
        game_world.remove_object(o)


def orb_hit(e):
    """빛 구슬에 맞은 적은 잠깐 기절 (큰 그림자는 금빛이 됨)"""
    e.stun(game_settings.STUN_TIME)
    if e.armor:
        if e.expose_t > 0:                         # 큰 그림자·보스 갑옷이 벗겨짐: 금빛 노출 이펙트 하나만
            effects.flash2(e.x, e.feet() + 30, 3, 130)
    else:
        effects.burst(e.x, e.y + 8, 'px_gold', 8)
    sounds.play('gold' if e.armor else 'hit', 1.0 if e.armor else 0.6)


def orb_burst(x, y):
    """빛 폭발: 떨어진 빛 구슬이 터지며 주변 적을 모두 기절시킴"""
    effects.flash2(x, y, 3, game_settings.BURST_R)
    effects.burst(x, y, 'px_gold', 24, 200)
    juice.shake(4, 0.15)
    for e in enemies[:]:
        bx, by, br = e.body()
        if math.hypot(bx - x, by - y) < game_settings.BURST_R + br:
            orb_hit(e)


def drop_light(x, y, value):
    """바닥에 빛 조각을 떨어뜨림 (빛 도둑이 훔쳐 간 빛 등). 구덩이·가시 위가 아닌 가까운 빈 바닥에"""
    x, y = level.near_floor(x, y)
    pk = items.Pickup(x, y, value)
    pickups.append(pk)
    game_world.add_object(pk, game_world.LAYER_ITEM)


def drop_key(x, y):
    """열쇠를 가까운 빈 바닥에 떨어뜨림"""
    global key
    x, y = level.near_floor(x, y)
    key = items.Key(x, y)
    game_world.add_object(key, game_world.LAYER_ITEM)
    effects.burst(x, y, 'px_gold', 16, 140)
    sounds.play('keydrop')


def pick_key():
    """열쇠 줍기: 들고 출구로 가면 다음 층"""
    global key, has_key
    if key:
        game_world.remove_object(key)
        effects.burst(key.x, key.y, 'px_gold', 16, 140)
        key, has_key = None, True
        sounds.play('key')


def pick_light(pk):
    """빛 조각 줍기: 빛이 차고, 조각이 금빛으로 흩어지고, 머리 위에 빛 그림 + 숫자"""
    if pk in pickups:
        pickups.remove(pk)
        game_world.remove_object(pk)
        add_light(pk.value)
        sounds.play('pick')
        effects.burst(pk.x, pk.y, 'px_gold', 10, 100)
        effects.flash2(pk.x, pk.y, 1, 80)                 # 빛 아이콘 같은 금빛 십자가 반짝
        effects.text(player.x, player.y + 70, '+%d' % math.ceil(pk.value), 'y', icon='i_light')


def hurt_player(sx, sy, dmg=1):
    """주인공 피격: 하트가 줄고, 맞은 반대쪽으로 밀려나고, 잠깐 무적. 하트가 0이면 쓰러짐"""
    global dead_t
    p = player
    if p.invuln > 0 or p.hearts <= 0:
        return
    if p.shield > 0:                               # 방어막: 방어막이 공격을 한 번 막아 줌: 하트는 그대로, 잠깐 무적
        p.shield -= 1
        p.invuln = game_settings.INVULN_TIME
        sounds.play('gold', 0.8)
        juice.shake(game_settings.SHAKE_HURT * 0.5, 0.15)
        effects.burst(p.x, p.y + 30, 'px_lav', 16, 140)
        effects.text(p.x, p.y + 70, '-1', 'l', icon='i_shield')
        return
    p.hearts -= dmg
    sounds.play('hurt')
    juice.shake(game_settings.SHAKE_HURT, 0.25)   # 맞으면 화면이 흔들림
    p.invuln, p.hurt_t = game_settings.INVULN_TIME, game_settings.HURT_TIME
    dx, dy = p.x - sx, p.y - sy
    d = max(1.0, math.hypot(dx, dy))
    p.kx, p.ky = dx / d * game_settings.PLAYER_KNOCK, dy / d * game_settings.PLAYER_KNOCK
    effects.burst(p.x, p.y + 20, 'px_red', 10, 120)
    effects.text(p.x, p.y + 70, '-%d' % dmg, 'r', icon='i_heart')
    if p.hearts <= 0:
        p.hurt_t, p.view = 99.0, 'side'            # 쓰러진 모습 유지
        dead_t = game_settings.DEATH_DELAY
        sounds.stop_music()                    # 쓰러지면 배경음을 끄고 낮게 가라앉는 소리 (게임 오버 화면에서 따따따딴)
        sounds.play('die')


def player_fall():
    """구덩이에 빠짐: 하트 1개를 잃고 시작 위치로 돌아감 (무적이어도 빠짐)"""
    global dead_t
    p = player
    effects.burst(p.x, p.y, 'px_lav', 12, 100)
    p.hearts -= 1
    sounds.play('hurt')
    p.x, p.y = level.start
    p.kx = p.ky = 0.0
    p.invuln, p.hurt_t = game_settings.INVULN_TIME, game_settings.HURT_TIME
    effects.text(p.x, p.y + 70, '-1', 'r', icon='i_heart')
    if p.hearts <= 0:
        p.hurt_t, p.view = 99.0, 'side'            # 쓰러진 모습 유지
        dead_t = game_settings.DEATH_DELAY
        sounds.stop_music()                    # 쓰러지면 배경음을 끄고 낮게 가라앉는 소리 (게임 오버 화면에서 따따따딴)
        sounds.play('die')


def steal_light(e):
    """빛 도둑: 하트 대신 빛을 훔쳐서 달아남"""
    global light_t
    p = player
    amount = min(game_settings.THIEF_STEAL, light_t)
    if amount <= 0:
        return
    light_t -= amount
    e.steal(amount)
    sounds.play('steal')
    p.invuln = 0.6                                 # 연달아 뺏기지 않게 잠깐 무적
    effects.burst(p.x, p.y + 20, 'px_gold', 10, 120)
    effects.text(p.x, p.y + 70, '-%d' % math.ceil(amount), 'y', icon='i_light')


def check_contacts():
    """적과 몸이 닿으면: 빛 도둑은 빛을 훔치고, 나머지는 피격
    (맞고 밀려나거나 기절한 적, 빛을 이미 든 빛 도둑은 공격하지 않음)"""
    p = player
    for e in enemies:
        if e.hit_t > 0 or e.stun_t > 0 or e.hop_t > 0:
            continue
        if math.hypot(e.x - p.x, e.y - p.y) >= e.r + p.r:
            continue
        if e.kind == 'thief':
            if e.carry <= 0 and p.invuln <= 0:
                steal_light(e)
        else:
            hurt_player(e.x, e.y)


def slam(e):
    """큰 그림자의 내려찍기: 빨간 원 안에 있으면 하트 2개"""
    effects.burst(e.x, e.y, 'px_red', 16, 180)
    r = e.stat('SLAM_RADIUS')
    effects.flash2(e.x, e.y + r * 0.32, 0, r * 2.3, 0.45)   # 이펙트 그림 2 의 불꽃 충격파 (경고 고리와 같은 자리·크기)
    sounds.play('slam')
    juice.shake(game_settings.SHAKE_BIG if e.boss else game_settings.SHAKE_SLAM, 0.35)   # 내려찍으면 크게 흔들림
    p = player
    if math.hypot(p.x - e.x, p.y - e.y) < e.stat('SLAM_RADIUS'):
        hurt_player(e.x, e.y, e.stat('SLAM_DMG'))


def check_traps():
    """함정 검사: 구덩이에 빠지면 처음 자리로, 올라온 바닥 가시나 가시벽에 닿으면 피격.
    적은 바닥 가시에 다치지 않고, 걸을 때는 구덩이를 피해 다님. 공격에 밀려나 구덩이에 빠지면 떨어져 죽음 (처치로 셈)"""
    for e in enemies[:]:
        if level.ch_at(e.x, e.y) == 'O' and e.hop_t <= 0:
            kill(e)
    p = player
    if p.hearts <= 0:
        return
    if level.ch_at(p.x, p.y) == 'O':
        player_fall()
        return
    if level.spike_at(p.x, p.y):
        hurt_player(*level.tile_center(*level.cell_of(p.x, p.y)))
        return
    spot = level.touching(p.x, p.y, p.r + 8, 'S')
    if spot:
        hurt_player(*spot)


def ascend_progress():
    """계단을 올라간 정도 0 → 1 (마지막 15%는 꼭대기 입구에서 멈춰 흐려짐)"""
    if ascend_t <= 0:
        return 0.0
    return min(1.0, (1 - ascend_t / game_settings.ASCEND_TIME) / 0.85)


def check_exit(dt):
    """출구 검사: 열쇠를 들고 위쪽 담 틈(E) 앞에 닿으면 바깥 계단을 걸어 올라감 (ASCEND_TIME 뒤 층 통과).
    담 틈 칸은 계단이 덮고 있어서 막혀 있고, 그 앞에 닿기만 하면 됨. 열쇠가 없으면 '잠김 처치/필요' 표시 (1.2초에 한 번)"""
    global locked_t, cleared, ascend_t
    locked_t = max(0.0, locked_t - dt)
    p = player
    ex, ey = level.exit_pos
    if ascend_t > 0:                                   # 올라가는 중: 계단을 따라 위(먼 쪽)로 걸어 올라감
        ascend_t -= dt
        d = ascend_progress() * game_settings.EXIT_STAIR_LEN * game_settings.TILE
        p.x, p.y = ex, ey + d
        p.invuln = max(p.invuln, 0.2)
        if ascend_t <= 0:
            ascend_t = 0.0
            cleared = True
        return
    if p.hearts <= 0 or math.hypot(p.x - ex, p.y - ey) > 36:      # 담 틈 앞에 닿기만 해도 됨 (틈 칸은 막혀 있어서 그 앞에서 잡음)
        return
    if has_key:
        ascend_t = game_settings.ASCEND_TIME
        sounds.play('door')
        sounds.stop_music(1200)
        p.kx = p.ky = 0.0
    elif locked_t <= 0:
        locked_t = 1.2
        sounds.play('lock')
        effects.text(p.x, p.y + 70, '잠김 %d/%d' % (min(kills, need), need), 'g', 18)


def separate_enemies():
    """적끼리 겹치지 않게 서로 밀어냄: 몸 반지름 합 × ENEMY_SPACE 보다 가까우면 모자란 만큼의 반씩 벌림 (매 프레임 조금씩이라 부드러움).
    큰 적일수록 덜 밀림. 벽은 못 뚫고 구덩이로는 안 밀림. 공중에 뜬 튀는 그림자는 빼고"""
    es = [e for e in enemies if e.hop_t <= 0]
    for i, a in enumerate(es):
        for b in es[i + 1:]:
            dx, dy = b.x - a.x, b.y - a.y
            d = math.hypot(dx, dy)
            gap = (a.r + b.r) * game_settings.ENEMY_SPACE - d
            if gap <= 0:
                continue
            if d < 0.01:                                 # 완전히 겹치면 아무 쪽으로
                dx, dy, d = random.uniform(-1, 1), random.uniform(-1, 1), 1.0
            ux, uy = dx / d * gap * 0.5, dy / d * gap * 0.5
            ka, kb = b.r / (a.r + b.r), a.r / (a.r + b.r)   # 작은 쪽이 더 많이 밀림
            level.move(a, *a.avoid_pit(-ux * ka, -uy * ka))
            level.move(b, *b.avoid_pit(ux * kb, uy * kb))
