import math
import random

import game_framework
import game_settings
import level
import server
import effects
import sounds
from draw_util import img_draw


class Orb:
    """던진 빛 구슬: 날아가다가 적이나 벽에 닿거나 최대 거리에 가면 떨어져서 잠시 주변을 밝힘
    (어둠 위의 이펙트 레이어에 넣어서 어두운 곳에서도 보임)"""

    def __init__(self, x, y, fx, fy):
        self.x, self.y = x, y
        self.vx, self.vy = fx * game_settings.ORB_SPEED, fy * game_settings.ORB_SPEED
        self.r = 5
        self.dist = 0.0
        self.flying = True
        self.life = server.ST['orb_life']
        self.clock = 0.0

    def update(self):
        dt = game_framework.frame_time
        self.clock += dt
        if self.flying:
            self.fly(dt)
        else:
            self.life -= dt
            if self.life <= 0:
                server.remove_orb(self)

    def fly(self, dt):
        dx, dy = self.vx * dt, self.vy * dt
        if level.ch_at(self.x + dx, self.y + dy) in '#S':   # 벽에 닿으면 그 앞에 떨어짐
            self.land()
            return
        self.x += dx
        self.y += dy
        self.dist += math.hypot(dx, dy)
        for e in server.enemies:
            bx, by, br = e.body()
            if math.hypot(bx - self.x, by - self.y) < br + self.r:
                server.orb_hit(e)
                self.land(e.armor)
                return
        if self.dist >= game_settings.ORB_RANGE:
            self.land()

    def land(self, quiet=False):
        """떨어져서 자리를 밝히기 시작. quiet 이면 고리·알갱이·소리 없이 (큰 그림자·보스에 맞으면 금빛 노출 이펙트만 보이게)"""
        self.flying = False
        if quiet:
            return
        effects.burst(self.x, self.y, 'px_gold', 10, 90)
        effects.flash(self.x, self.y, 2, 110)            # 바닥에 빛 고리가 퍼짐
        sounds.play('land')
        if server.boss_st('burst'):                      # 빛 폭발 (특별 강화)
            server.orb_burst(self.x, self.y)

    def light(self):
        """이 구슬이 밝히는 빛 (x, y, 반경). 꺼지기 전 1초 동안 점점 작아짐"""
        if self.flying:
            return self.x, self.y, 44
        k = min(1.0, self.life)
        return self.x, self.y, game_settings.ORB_LIGHT * (0.3 + 0.7 * k)

    def draw(self):
        k = 1.0 if self.flying else min(1.0, self.life)
        flick = 0.8 + 0.2 * math.sin(self.clock * 12)
        img_draw('glow_y', self.x, self.y, 48 * k, 48 * k, 0.8 * flick)
        img_draw('i_light', self.x, self.y, 18, 18, k)


class Pickup:
    """바닥에 놓인 빛 조각: 주인공이 닿으면 빛이 참.
    어둠 아래 아이템 레이어에 넣어서, 빛이 닿는 곳에서만 보임"""

    def __init__(self, x, y, value=None):
        self.x, self.y = x, y
        self.r = 10
        self.value = value or game_settings.SHARD_LIGHT     # 주우면 차는 빛
        self.clock = random.random() * 6

    def update(self):
        self.clock += game_framework.frame_time
        p = server.player
        if math.hypot(p.x - self.x, p.y - self.y) < p.r + self.r:
            server.pick_light(self)

    def draw(self):
        bob = math.sin(self.clock * 3) * 2
        img_draw('glow_y', self.x, self.y + bob, 36, 36, 0.5)
        img_draw('i_light', self.x, self.y + bob, 18, 18)


class Key:
    """열쇠: 처치 수를 채우면 마지막으로 쓰러진 적 자리에 떨어짐. 주인공이 닿으면 주움
    (어둠 아래 아이템 레이어. 금빛으로 반짝여서 빛이 닿으면 눈에 띔)"""

    def __init__(self, x, y):
        self.x, self.y = x, y
        self.r = 10
        self.clock = 0.0

    def update(self):
        self.clock += game_framework.frame_time
        p = server.player
        if math.hypot(p.x - self.x, p.y - self.y) < p.r + self.r:
            server.pick_key()

    def draw(self):
        bob = math.sin(self.clock * 3) * 2
        img_draw('glow_y', self.x, self.y + bob, 44, 44, 0.45 + 0.2 * math.sin(self.clock * 5))
        img_draw('i_key', self.x, self.y + bob, 22, 10)
