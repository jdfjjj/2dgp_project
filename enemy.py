import heapq
import math
import random

import floors
import game_framework
import game_settings
import level
import server
import sheet
import sounds
import effects
from draw_util import img_draw, say, box

ENEMY_PX = {0: 16, 1: 16, 2: 20, 3: 30, 4: 44}   # 적 종류(줄)마다 도트 키. 화면에는 2배로 그림
WANDER_TIME = (1.0, 2.5)                         # 한 방향으로 어슬렁거리는 시간 (초)
SEEK_CHANCE = 0.65                               # 어슬렁거릴 때 주인공 쪽으로 방향을 잡을 확률
WARN_FIT = 128 / 124                             # 경고 그림 테두리(반지름 124px/128px)가 범위에 딱 맞게 키우는 배율
MARK_TIME = 0.9                                  # 머리 위 !, ? 가 떠 있는 시간 (초)
KNOCK_SPEED = 260                                # 맞았을 때 밀려나는 속도 (px/s)
HOP_WALL = '#SEU'                                # 튀는 그림자가 뛰어넘지 못하는 칸 (벽, 가시벽, 출구)
HOP_BLOCK = '#SEUB'                              # 내려앉을 때 몸이 겹치면 안 되는 칸 (벽, 가시벽, 출구, 나무통)
HOP_MIN = 48                                     # 이보다 가까우면 뛰지 않고 그냥 걸어서 부딪힘 (px)


_safe = (None, {})                               # 달아나는 적의 길잡이: (주인공 칸, 칸 → 값). 주인공이 다른 칸으로 가면 다시 계산


def safety_map():
    """달아나는 적의 길잡이 (칸 → 값, 작을수록 안전): 주인공까지 걸음 수(level.flow)에 -1.2 를 곱한 뒤
    이웃 칸끼리 +1 씩 퍼뜨림. 값이 작아지는 쪽으로 가면 주인공에게서 멀어지되, 막다른 모서리에 갇히지 않고
    주인공 옆을 돌아 넓은 쪽으로 빠져나감 (주인공이 다른 칸으로 옮겼을 때만 다시 계산)"""
    global _safe
    key = (level.flow_from, id(level.grid))
    if _safe[0] == key:
        return _safe[1]
    m = {k: -1.2 * v for k, v in level.flow.items()}
    heap = [(v, k) for k, v in m.items()]
    heapq.heapify(heap)
    while heap:
        v, (c, r) = heapq.heappop(heap)
        if v > m[(c, r)]:
            continue
        for n in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
            if n in m and v + 1 < m[n]:
                m[n] = v + 1
                heapq.heappush(heap, (v + 1, n))
    _safe = (key, m)
    return m


class Enemy:
    image = None                 # 12강: 적 그림은 클래스 변수로 한 번만 불러와서 모든 적이 같이 씀

    def __init__(self, kind, x, y):
        if Enemy.image is None:
            Enemy.image = sheet.load('enemies.png', 4, 5, per_row=True,
                                     pixel=ENEMY_PX[0], heights=ENEMY_PX, eyes=True)
        d = game_settings.ENEMY_DEF[kind]
        self.kind = kind
        self.row = d['row']
        self.hp = d['hp']
        self.max_hp = d['hp']
        self.armor = d.get('armor', False)       # 큰 그림자: 빛을 맞아야 공격이 통함
        k = floors.enemy_speed(server.floor)     # 층이 올라갈수록 빨라짐
        self.walk_speed = game_settings.kmph_to_pps(d['walk']) * k
        self.chase_speed = game_settings.kmph_to_pps(d['chase']) * k
        self.x, self.y = x, y
        self.r = d['r']                          # 충돌 반지름
        self.face = 1
        self.frame = random.random() * 4         # 적마다 움직임이 어긋나 보이게
        self.clock = 0.0
        self.state = 'wander'                    # wander: 어슬렁, chase: 쫓아옴, flee: 빛을 들고 달아남
        self.dir = (0.0, 0.0)
        self.timer = 0.0
        self.last_seen = None                    # 마지막으로 주인공을 본 위치
        self.lost_t = 0.0
        self.mark, self.mark_t = '', 0.0
        self.kx = self.ky = 0.0                  # 밀려나는 속도
        self.hit_t = 0.0                         # 맞고 밀려나는 남은 시간
        self.stun_t = 0.0                        # 기절 남은 시간
        self.expose_t = 0.0                      # 갑옷이 벗겨진 남은 시간
        self.carry = 0.0                         # 빛 도둑이 훔쳐서 들고 있는 빛
        self.slam_t = 0.0                        # 내려찍기 준비 남은 시간
        self.recover_t = 0.0                     # 내려찍은 뒤 멈춰 있는 남은 시간
        self.slam_cd = 0.0                       # 다음 내려찍기까지 남은 시간
        self.seek = False                        # 어슬렁거리며 주인공 쪽으로 가는 중인지
        self.step_t = random.random() * 0.4      # 다음 발소리까지 남은 시간 (적마다 어긋나게)
        self.hop = d.get('hop', False)           # 튀는 그림자: 웅크렸다가 뛰어오름
        self.crouch_t = 0.0                      # 웅크린 남은 시간
        self.hop_t = 0.0                         # 공중에 떠 있는 남은 시간 (0보다 크면 공중: 닿아도 안 다치고 맞지도 않음)
        self.hop_cd = 0.0                        # 다음 뛰기까지 남은 시간
        self.hop_from = self.hop_to = (x, y)     # 뛰어오른 곳, 내려앉을 곳
        self.z = 0.0                             # 바닥에서 떠 있는 높이 (px)
        self.boss = d.get('boss', False)         # 보스: 내려찍기가 넓고, 그림자를 불러내고, 다 베이면 큰 그림자로
        self.keyed = False                       # 추적층: 열쇠를 가진 큰 그림자 (머리 위에 열쇠, 쓰러뜨리면 열쇠가 나옴)
        self.scared = False                      # 열쇠를 가진 큰 그림자가 주인공 공격에 한 번 맞았는지 (맞은 뒤부터 달아남)
        self.boss_line = self.boss               # 보스에서 이어진 적인지 (보스 → 큰 그림자 → 그림자, 마지막을 처치하면 열쇠)
        self.summon_t = game_settings.BOSS_SUMMON_CD * 0.5   # 다음 그림자 불러내기까지 남은 시간
        self.dark_cd = game_settings.BOSS_DARK_CD * 0.6   # 보스: 다음 어둠 공격까지 남은 시간
        self.dark_wind = 0.0                     # 보스: 어둠을 모으는 남은 시간 (멈춰 있음)
        self.shot2_t = 0.0                       # 보스: 두 번째 어둠 탄까지 남은 시간
        self.pick_wander()

    def feet(self):
        return self.y - self.r

    def scale(self):
        """큰 그림자는 벨 때마다 조금씩 작아짐 (나머지 적은 그대로)"""
        if not self.armor:
            return 1.0
        return 1.0 - self.stat('BRUTE_SHRINK') * (self.max_hp - self.hp)

    def body(self):
        """맞는 범위: 그림 몸통 가운데와 반지름 (큰 그림자처럼 키가 큰 적도 몸에 맞으면 맞은 걸로)"""
        h = ENEMY_PX[self.row] * 2 * self.scale()
        return self.x, self.feet() + h * 0.45, max(self.r, h * 0.4)

    # ── 어슬렁거리기 ──
    def pick_wander(self):
        """어슬렁거릴 방향 고르기: 잠깐 멈추거나, 대부분은 주인공 쪽으로(벽은 돌아서), 나머지는 아무 쪽으로"""
        r = random.random()
        self.seek = False
        if r < 0.1:
            self.dir = (0.0, 0.0)                # 잠깐 멈춰 있기
        elif r < 0.1 + SEEK_CHANCE and server.player and not self.keyed:   # 열쇠를 가진 큰 그림자는 다가오지 않음
            self.seek = True                     # 방향은 wander 에서 매번 길 찾기로 정함
        else:
            a = random.uniform(0, math.tau)
            self.dir = (math.cos(a), math.sin(a))
        self.timer = random.uniform(*WANDER_TIME)

    def wander(self, dt):
        self.timer -= dt
        if self.timer <= 0:
            self.pick_wander()
        if self.seek:                            # 주인공 쪽으로 갈 땐 벽을 돌아서
            p = server.player
            self.dir = self.toward(p.x, p.y)
        self.step(self.dir[0] * self.walk_speed * dt, self.dir[1] * self.walk_speed * dt)

    def toward(self, tx, ty):
        """(tx, ty) 쪽으로 가는 방향 (길이 1). 똑바로 못 가면 길 찾기로 다음 칸을 향함"""
        if not level.clear_path(self.x, self.y, tx, ty):
            nxt = level.next_step(self.x, self.y)
            if nxt:
                tx, ty = nxt
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        if d < 1:
            return 0.0, 0.0
        return dx / d, dy / d

    def avoid_pit(self, dx, dy):
        """구덩이로 들어가는 쪽 움직임은 빼서, 구덩이 가장자리를 따라 걷게 함"""
        if level.ch_at(self.x + dx, self.y + dy) != 'O':
            return dx, dy
        if level.ch_at(self.x + dx, self.y) != 'O':
            return dx, 0.0
        if level.ch_at(self.x, self.y + dy) != 'O':
            return 0.0, dy
        return 0.0, 0.0

    def step(self, dx, dy):
        ox, oy = self.x, self.y
        want = abs(dx) + abs(dy) > 0
        dx, dy = self.avoid_pit(dx, dy)
        level.move(self, dx, dy)
        if abs(dx) > 0.01:
            self.face = 1 if dx > 0 else -1
        moved = abs(self.x - ox) + abs(self.y - oy)
        if self.state == 'wander' and want and moved < 0.01:
            self.pick_wander()                   # 벽이나 구덩이에 막히면 다른 방향으로

    # ── 맞았을 때 ──
    def alert(self):
        """어슬렁거리던 중이면 주인공을 쫓기 시작"""
        if self.state == 'wander':
            p = server.player
            if self.keyed and not self.scared:           # 열쇠를 가진 큰 그림자: 공격에 맞기 전엔 달아나지 않음
                return
            self.state = 'flee' if self.keyed else 'chase'   # 열쇠를 가진 큰 그림자는 맞으면 달아남
            self.last_seen, self.lost_t = (p.x, p.y), 0.0
            self.show_mark('!')

    def knock(self, nx, ny):
        """공격에 맞음: 맞은 방향 반대로 밀려남 (큰 그림자는 밀려나지 않고 깜빡이기만)"""
        self.crouch_t = 0.0                      # 웅크리다 맞으면 뛰지 못함
        if self.armor:
            self.hit_t = 0.15
        else:
            self.kx, self.ky = nx * KNOCK_SPEED, ny * KNOCK_SPEED
            self.hit_t = 0.25
        self.alert()

    def stun(self, t):
        """빛 구슬에 맞음: 큰 그림자는 갑옷이 벗겨지고, 나머지는 잠깐 기절"""
        if self.hop_t > 0:                       # 공중에 뜬 튀는 그림자는 그대로
            return
        if self.armor:
            self.expose_t = self.stat('EXPOSE_TIME')
        else:
            self.stun_t = t
        self.alert()

    def steal(self, amount):
        """빛 도둑: 빛을 훔쳐서 달아나기 시작"""
        self.carry = amount
        self.state = 'flee'

    # ── 발견하고 쫓아오기 ──
    def show_mark(self, mark):
        self.mark, self.mark_t = mark, MARK_TIME
        if mark == '!':
            sounds.play_at('alert', self.x, self.y, 400)   # 알아챔 (가까울수록 크게)

    def sees(self, p):
        d = math.hypot(p.x - self.x, p.y - self.y)
        if d < game_settings.CLOSE_DETECT:
            return True
        reach = game_settings.DETECT_BASE + server.light_radius() * 0.5   # 빛이 밝을수록 멀리서 알아챔
        reach += floors.detect_bonus(server.floor)                         # 층이 올라갈수록 멀리서 알아챔
        return d < reach and level.can_see(self.x, self.y, p.x, p.y)

    def chase(self, dt, p):
        if self.sees(p):
            self.last_seen = (p.x, p.y)
            self.lost_t = 0.0
        else:
            self.lost_t += dt
        tx, ty = self.last_seen
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        if self.lost_t > game_settings.LOSE_TIME or (self.lost_t > 0 and d < 6):
            self.state = 'wander'                # 놓쳤으면 포기
            self.show_mark('?')
            self.pick_wander()
            return
        if d > 1:
            ux, uy = self.toward(tx, ty)         # 벽이 막고 있으면 길 찾기로 돌아감
            s = self.chase_speed * dt
            self.step(ux * s, uy * s)

    def flee(self, dt, p):
        """빛을 든 빛 도둑, 열쇠를 가진 적: 주인공에게서 달아남. 길잡이(safety_map)에서 값이 가장 작은 이웃 칸으로 가서
        모서리에 갇히지 않고 넓은 쪽으로 빠져나감 (빛 도둑만 느려짐)"""
        if self.keyed:                                   # 열쇠를 가진 큰 그림자: 나를 놓치고 LOSE_TIME 이 지나면 다시 어슬렁
            self.lost_t = 0.0 if self.sees(p) else self.lost_t + dt
            if self.lost_t > game_settings.LOSE_TIME:
                self.state = 'wander'
                self.pick_wander()
                return
        s = self.chase_speed * (game_settings.THIEF_SLOW if self.kind == 'thief' else 1.0) * dt   # 빛 도둑만 느려짐
        tx, ty = self.flee_target(p)
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        if d < 1:
            return
        self.step(dx / d * s, dy / d * s)

    def flee_target(self, p):
        """달아날 곳 (월드 x, y): 길잡이 값이 지금 칸보다 작은 이웃 칸 중 가장 작은 칸의 가운데
        (대각선은 양옆 칸이 둘 다 열려 있을 때만). 그런 칸이 없으면 주인공 반대쪽"""
        m = safety_map()
        c, r = level.cell_of(self.x, self.y)
        here = m.get((c, r))
        best = None
        if here is not None:
            for dc, dr in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                v = m.get((c + dc, r + dr))
                if v is None or v >= here or (best and v >= best[0]):
                    continue
                if dc and dr and ((c + dc, r) not in m or (c, r + dr) not in m):
                    continue
                best = (v, c + dc, r + dr)
        if best:
            return level.tile_center(best[1], best[2])
        return self.x + (self.x - p.x), self.y + (self.y - p.y)

    def update_dark(self, dt):
        """보스 어둠 공격: 쫓아오는 동안 BOSS_DARK_CD 마다 BOSS_DARK_WINDUP 동안 멈춰서 어둠을 모으고,
        시야를 BOSS_DARK_TIME 동안 줄인 뒤 사방으로 어둠 탄을 두 번 쏨 (두 번째는 BOSS_SHOT_GAP 뒤, 사이사이로).
        어둠을 모으는 중이면 True (다른 행동 안 함)"""
        if self.shot2_t > 0:
            self.shot2_t -= dt
            if self.shot2_t <= 0:
                server.boss_shots(self, 0.5)
        if self.dark_wind > 0:
            self.dark_wind -= dt
            if self.dark_wind <= 0:
                server.boss_dark(self)
                server.boss_shots(self)
                self.shot2_t = game_settings.BOSS_SHOT_GAP
            return True
        if self.state != 'chase':
            return False
        self.dark_cd -= dt
        if self.dark_cd <= 0 and self.slam_t <= 0 and self.recover_t <= 0:   # 내려찍는 중이면 끝난 뒤에
            self.dark_cd = game_settings.BOSS_DARK_CD * (0.7 if self.hp <= self.max_hp / 2 else 1.0)
            self.dark_wind = game_settings.BOSS_DARK_WINDUP
            return True
        return False

    def stat(self, name):
        """설정값: 보스면 BOSS_ 가 붙은 값 (예: SLAM_RADIUS → BOSS_SLAM_RADIUS), 아니면 그대로"""
        return getattr(game_settings, ('BOSS_' if self.boss else '') + name)

    def update_summon(self, dt):
        """보스: 쫓아오는 동안 BOSS_SUMMON_CD 마다 둘레에 그림자를 2~3마리 불러냄 (체력이 절반 이하면 더 자주)"""
        if self.state != 'chase':
            return
        self.summon_t -= dt
        if self.summon_t > 0:
            return
        self.summon_t = game_settings.BOSS_SUMMON_CD * (0.6 if self.hp <= self.max_hp / 2 else 1.0)
        server.summon(self, random.randint(*game_settings.BOSS_SUMMON))

    def update_slam(self, dt, p):
        """큰 그림자의 내려찍기: 가까우면 멈춰서 빨간 원을 보여 주고, 잠시 뒤 원 안을 내려찍음.
        준비 중이거나 내려찍은 뒤 쉬는 중이면 True (다른 행동 안 함)"""
        self.slam_cd = max(0.0, self.slam_cd - dt)
        if self.slam_t > 0:
            self.slam_t -= dt
            if self.slam_t <= 0:
                server.slam(self)
                self.recover_t = self.stat('SLAM_RECOVER')
                self.slam_cd = self.stat('SLAM_CD') * (0.6 if self.boss and self.hp <= self.max_hp / 2 else 1.0)
            return True
        if self.recover_t > 0:
            self.recover_t -= dt
            return True
        if (self.state == 'chase' and self.slam_cd <= 0 and
                math.hypot(p.x - self.x, p.y - self.y) < self.stat('SLAM_RANGE')):
            self.slam_t = self.stat('SLAM_WINDUP')
            return True
        return False

    def update_hop(self, dt, p):
        """튀는 그림자: 걷지 않고 계속 뛰어다님. 잠깐 웅크렸다가(HOP_WINDUP) 뛰어오르고, 내려앉으면 HOP_CD 만큼 멈췄다가 또 웅크림.
        쫓을 때는 주인공 쪽(벽에 막히면 길 찾기 다음 칸)으로, 어슬렁거릴 때는 아무 쪽으로. 주인공이 HOP_MIN 보다 가까우면 걸어서 부딪힘.
        공중(HOP_TIME)에서는 구덩이·나무통을 넘고, 부딪혀도 다치지 않고, 맞지도 않음. 이 함수가 움직였으면 True"""
        self.hop_cd = max(0.0, self.hop_cd - dt)
        if self.state == 'wander' and self.sees(p):            # 뛰어다니다가도 주인공을 알아챔
            self.state = 'chase'
            self.last_seen, self.lost_t = (p.x, p.y), 0.0
            self.show_mark('!')
        if self.hop_t > 0:                                   # 공중: 뛰어오른 곳에서 내려앉을 곳까지 포물선
            self.hop_t = max(0.0, self.hop_t - dt)
            k = 1 - self.hop_t / game_settings.HOP_TIME
            (fx, fy), (tx, ty) = self.hop_from, self.hop_to
            self.x, self.y = fx + (tx - fx) * k, fy + (ty - fy) * k
            self.z = 4 * game_settings.HOP_H * k * (1 - k)
            if self.hop_t <= 0:                              # 내려앉음
                self.z = 0.0
                self.hop_cd = game_settings.HOP_CD
                sounds.play_at('hland', self.x, self.y, 300)
            return True
        if self.crouch_t > 0:                                # 웅크린 중: 끝나면 뛰어오름 (쫓을 때는 그때 주인공 쪽으로 다시 겨눔)
            self.crouch_t -= dt
            if self.crouch_t <= 0:
                self.crouch_t = 0.0
                to = self.hop_target(*self.hop_aim(p)) if self.state == 'chase' else None
                to = to or self.hop_to
                self.hop_from, self.hop_to = (self.x, self.y), to
                self.hop_t = game_settings.HOP_TIME
                if abs(to[0] - self.x) > 1:
                    self.face = 1 if to[0] > self.x else -1
                sounds.play_at('hop', self.x, self.y, 300)
            return True
        if self.state == 'chase' and math.hypot(p.x - self.x, p.y - self.y) < HOP_MIN:
            return False                                     # 아주 가까우면 걸어서 부딪힘
        if self.hop_cd > 0:
            return True                                      # 내려앉은 뒤 잠깐 멈춤
        to = self.hop_target(*self.hop_aim(p))
        if not to:
            return False                                     # 뛸 곳이 없으면 이번엔 걸어감
        self.hop_to = to
        self.crouch_t = game_settings.HOP_WINDUP
        return True

    def hop_aim(self, p):
        """뛰어갈 쪽 (월드 x, y): 쫓을 때는 주인공 (벽에 막히면 길 찾기 다음 칸), 어슬렁거릴 때는 아무 쪽으로"""
        if self.state == 'chase':
            if not level.clear_path(self.x, self.y, p.x, p.y):
                nxt = level.next_step(self.x, self.y)
                if nxt:
                    return nxt
            return p.x, p.y
        a = random.uniform(0, math.tau)
        return self.x + math.cos(a) * game_settings.HOP_DIST, self.y + math.sin(a) * game_settings.HOP_DIST

    def hop_target(self, ax, ay):
        """내려앉을 곳: (ax, ay) 쪽으로 HOP_DIST 까지. 가는 길에 벽이 있거나 내려앉을 곳이 바닥이 아니면 8px씩 줄임
        (16px보다 짧아지면 None)"""
        dx, dy = ax - self.x, ay - self.y
        d = math.hypot(dx, dy)
        if d < 1:
            return None
        ux, uy = dx / d, dy / d
        dist = min(d, game_settings.HOP_DIST)
        while dist >= 16:
            tx, ty = self.x + ux * dist, self.y + uy * dist
            if self.can_land(tx, ty) and self.clear_hop(ux, uy, dist):
                return tx, ty
            dist -= 8
        return None

    def clear_hop(self, ux, uy, dist):
        """뛰는 길에 벽이 없는지 (구덩이·나무통은 넘어감)"""
        s = 8
        while s < dist:
            if level.ch_at(self.x + ux * s, self.y + uy * s) in HOP_WALL:
                return False
            s += 8
        return True

    def can_land(self, x, y):
        """내려앉을 수 있는 곳인지: 가운데가 구덩이가 아니고, 몸 네 귀퉁이가 벽·나무통에 겹치지 않음"""
        if level.ch_at(x, y) in HOP_BLOCK + 'O':
            return False
        r = self.r
        return all(level.ch_at(x + ox, y + oy) not in HOP_BLOCK for ox, oy in ((-r, -r), (r, -r), (-r, r), (r, r)))

    def pose(self):
        """몸 모양: (가로 배율, 세로 배율, 떠 있는 높이 px). 튀는 그림자는 웅크리면 납작하게, 공중에선 길쭉하게"""
        if self.crouch_t > 0:
            k = 1 - self.crouch_t / game_settings.HOP_WINDUP
            return 1 + 0.2 * k, 1 - 0.3 * k, 0.0
        if self.hop_t > 0:
            return 0.9, 1.15, self.z
        return 1.0, 1.0, 0.0

    def update(self):
        dt = game_framework.frame_time
        self.clock += dt
        self.mark_t = max(0.0, self.mark_t - dt)
        self.expose_t = max(0.0, self.expose_t - dt)
        if self.hit_t > 0:                       # 맞고 밀려나는 중엔 다른 행동 안 함
            self.hit_t -= dt
            level.move(self, self.kx * dt, self.ky * dt)
            decay = math.exp(-8 * dt)
            self.kx *= decay
            self.ky *= decay
            return
        if self.stun_t > 0:                      # 기절 중엔 움직이지 않음
            self.stun_t -= dt
            return
        p = server.player
        if self.boss:
            self.update_summon(dt)
        if self.boss and self.update_dark(dt):
            return
        if self.armor and self.update_slam(dt, p):
            return
        if self.hop and self.update_hop(dt, p):
            return
        self.frame = (self.frame + 6 * dt) % 4
        self.footstep(dt)
        if self.state == 'wander':
            self.wander(dt)
            if self.sees(p) and (self.scared or not self.keyed):   # 열쇠를 가진 큰 그림자는 공격에 맞은 뒤부터 나를 보면 달아남
                self.state = 'flee' if self.keyed else 'chase'
                self.last_seen, self.lost_t = (p.x, p.y), 0.0
                self.show_mark('!')
        elif self.state == 'flee':
            self.flee(dt, p)
        else:
            self.chase(dt, p)

    def footstep(self, dt):
        """쫓아오거나 달아나는 적의 발소리: 주인공에게 가까울수록 크게.
        그림자는 물컹한 뿍뿍, 빛 도둑은 가볍고 빠른 톡톡, 큰 그림자는 무겁고 느린 쿵쿵"""
        if self.state not in ('chase', 'flee'):
            return
        self.step_t -= dt
        if self.step_t > 0:
            return
        if self.armor:
            self.step_t, name = 0.55, 'heavy'
        elif self.kind == 'thief':
            self.step_t, name = 0.2, 'tstep'
        else:
            self.step_t, name = 0.32, 'estep'
        sounds.play_at(name, self.x, self.y, 320)

    # ── 그리기 ──
    def draw(self):
        s = self.scale()
        h = ENEMY_PX[self.row] * 2 * s
        px, py, z = self.pose()                  # 튀는 그림자: 웅크림·공중 모양
        cy = self.feet() + z + h * 0.5
        g = max(0.4, 1 - z / 80)                 # 높이 뜰수록 바닥 그림자가 작아짐
        img_draw('shadow', self.x, self.feet() + 2, h * 0.9 * g, h * 0.25 * g, 0.8)
        if self.carry > 0:                       # 훔친 빛을 들고 있으면 빛남
            img_draw('glow_y', self.x, cy, h * 2, h * 2, 0.35 + 0.1 * math.sin(self.clock * 6))
        if self.expose_t > 0:                    # 빛을 맞아 벨 수 있는 동안 금빛이 감돔
            img_draw('glow_y', self.x, cy, h * 1.8, h * 1.8, 0.3 + 0.15 * math.sin(self.clock * 8))
        a = 0.35 if self.hit_t > 0 and int(self.hit_t * 30) % 2 == 0 else 1.0   # 맞으면 깜빡임
        if self.stun_t > 0:
            a = 0.55                                                         # 기절하면 흐려짐
        Enemy.image.draw(int(self.frame), self.row, self.x, self.feet() + z, ENEMY_PX[self.row] * 2,
                         '' if self.face > 0 else 'h', sx=s * px, sy=s * py, alpha=a)
        if self.armor and self.hit_t > 0:        # 베이거나 튕겨 낼 때 하얗게 번쩍
            img_draw('glow_w', self.x, cy, h * 1.3, h * 1.3, 0.5)
        if self.max_hp > 1:                      # 머리 위 게이지 (빛이 닿는 곳에서만 보임)
            self.draw_gauge(h)

    def draw_dying(self, k):
        """죽는 모습 (k: 1 → 0): 하얗게 번쩍하고, 옆으로 퍼지며 납작해지고, 흐려짐"""
        s = self.scale()
        h = ENEMY_PX[self.row] * 2
        img_draw('shadow', self.x, self.feet() + 2, h * s * 0.9, h * s * 0.25, 0.8 * k)
        Enemy.image.draw(int(self.frame), self.row, self.x, self.feet(), h,
                         '' if self.face > 0 else 'h', sx=s * (1.0 + 0.5 * (1 - k)), sy=s * k, alpha=k)
        img_draw('glow_w', self.x, self.feet() + h * s * k * 0.5, h * s * 1.4, h * s * 1.4, 0.6 * k)

    def draw_gauge(self, h):
        """머리 위 게이지: 칸 수 = 남은 벨 횟수. 금색 칸은 지금 벨 수 있음, 보라 칸은 아직 못 벰
        (큰 그림자는 빛을 맞아야 금색이 되고 위의 가는 줄이 남은 시간, 빛 도둑은 늘 금색)"""
        n, w, gap = self.max_hp, 10, 2               # 칸 수, 한 칸 너비, 칸 사이
        total = n * w + (n - 1) * gap
        x0 = self.x - total / 2
        y = self.feet() + h + 8
        gold = self.expose_t > 0 or not self.armor
        for i in range(n):
            x1 = x0 + i * (w + gap)
            box('panel', x1 - 1, y - 3, x1 + w + 1, y + 3)
            if i < self.hp:
                box('px_gold' if gold else 'px_lav', x1, y - 2, x1 + w, y + 2)
        if self.armor and self.expose_t > 0:
            k = self.expose_t / self.stat('EXPOSE_TIME')
            box('px_gold', x0, y + 5, x0 + total * k, y + 6, 0.8)

    def draw_warn(self):
        """내려찍기 범위 (빨간 원, 어둠 위에 그림): 내려찍을 때가 가까울수록 진해짐"""
        if self.dark_wind > 0:                   # 보스가 어둠을 모으는 중: 둘레의 보랏빛이 짙어지며 보스 쪽으로 빨려 들어감
            k = 1 - self.dark_wind / game_settings.BOSS_DARK_WINDUP
            s = 240 * (1 - 0.6 * k)
            img_draw('glow_l', self.x, self.y + 30, s, s, 0.25 + 0.5 * k)
        if self.slam_t > 0:                      # 내려찍기 경고: 이펙트 그림 2 의 불꽃 고리로 (찍을 때 나오는 충격파와 같은 그림)
            k = 1 - self.slam_t / self.stat('SLAM_WINDUP')
            r = self.stat('SLAM_RADIUS')
            y, size = self.y + r * 0.32, r * 2.3                              # 고리가 범위 끝에 오게 (충격파와 같은 자리·크기)
            flick = 0.85 + 0.15 * math.sin(self.clock * 25)                   # 불꽃처럼 일렁임
            if effects.fx2_frame(self.x, y, 0, 3, size, (0.35 + 0.45 * k) * flick):   # 범위: 넓게 퍼진 얇은 불꽃 고리
                effects.fx2_frame(self.x, y, 0, 1, size * k * 1.18, 0.4 + 0.5 * k)   # 가운데부터 커져서 범위 고리에 닿으면 찍음
            else:                                                             # 이펙트 그림이 없으면 빨간 원
                img_draw('warn', self.x, self.y, r * 2, r * 2, 0.3 + 0.5 * k)

    def draw_mark(self):
        """어둠 위에 그리는 표시: 쫓아올 때 빛나는 눈, 머리 위 !, ? (어두운 곳에서도 보임)"""
        s = self.scale()
        h = ENEMY_PX[self.row] * 2 * s
        px, py, z = self.pose()                                      # 튀는 그림자는 몸 모양·높이를 따라감
        if self.state == 'chase' and self.stun_t <= 0:              # 쫓아올 때 그림의 눈이 어둠 속에서 빛남
            base = ENEMY_PX[self.row] * 2
            flip = '' if self.face > 0 else 'h'
            glow = 0.35 + 0.15 * math.sin(self.clock * 8)
            for ox, oy in ((-2, 0), (2, 0), (0, -2), (0, 2)):        # 둘레에 흐리게 한 겹 더: 번지는 느낌
                Enemy.image.draw(int(self.frame), self.row, self.x + ox, self.feet() + z + oy, base,
                                 flip, sx=s * px, sy=s * py, alpha=glow, eyes=True)
            Enemy.image.draw(int(self.frame), self.row, self.x, self.feet() + z, base,
                             flip, sx=s * px, sy=s * py, eyes=True)
        if self.mark_t > 0:                                         # 게이지가 있으면 그 위에
            say(self.mark, self.x, self.feet() + z + h + (26 if self.max_hp > 1 else 14), 22,
                'r' if self.mark == '!' else 'g', 'center', 'pixel')
        if self.keyed:                                              # 추적층: 열쇠를 가진 적의 머리 위 열쇠
            p = server.player
            near = p and math.hypot(p.x - self.x, p.y - self.y) < server.light_radius()   # 내 빛 안이면 계속 보임
            beat = (self.clock % 3.0) / 0.6                         # 3초마다 0.6초 동안 번쩍 (어둠 속 어디쯤인지 알려 줌)
            a = 1.0 if near else (math.sin(beat * math.pi) if beat < 1 else 0.0)
            if a > 0.01:
                ky = self.feet() + z + h + 46 + math.sin(self.clock * 4) * 3
                img_draw('glow_y', self.x, ky, 44 + 30 * (1 - a), 44 + 30 * (1 - a), 0.45 * a + 0.15 * a * math.sin(self.clock * 6))
                img_draw('i_key', self.x, ky, 22, 10, a)
