"""보스의 어둠 탄: 보스 둘레에서 사방으로 퍼져 나감. 주인공에 닿으면 하트 1개, 벽에 닿거나 시간이 지나면 사라짐.
공격(부채꼴)으로 지울 수 있음 (server.player_attack). 이펙트 레이어(어둠 위)에 그려서 어둠 속에서도 보임"""
import math

import game_framework
import game_settings
import level
import server
from draw_util import img_draw


class Shot:
    def __init__(self, x, y, ux, uy):
        self.x, self.y = x, y
        self.vx = ux * game_settings.BOSS_SHOT_SPEED
        self.vy = uy * game_settings.BOSS_SHOT_SPEED
        self.life = game_settings.BOSS_SHOT_LIFE
        self.clock = 0.0

    def update(self):
        dt = game_framework.frame_time
        self.clock += dt
        self.life -= dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.life <= 0 or level.ch_at(self.x, self.y) in '#S':     # 벽에 닿거나 시간이 지나면 사라짐
            server.remove_shot(self)
            return
        p = server.player
        if (p.hearts > 0 and server.ascend_t <= 0 and
                math.hypot(p.x - self.x, p.y - self.y) < game_settings.BOSS_SHOT_R + p.r):
            server.hurt_player(self.x, self.y)
            server.remove_shot(self)

    def draw(self):
        """어둠 탄: 크게 번지는 보랏빛 + 보라 알 + 하얀 심지, 날아온 쪽으로 점점 옅어지는 꼬리 (어둠 속에서도 잘 보이게)"""
        k = 1 + 0.15 * math.sin(self.clock * 12)                          # 살짝 일렁임
        for i in (3, 2, 1):                                               # 꼬리 (먼 것부터)
            t = i * 0.035
            tx, ty = self.x - self.vx * t, self.y - self.vy * t
            img_draw('glow_l', tx, ty + 16, 40 - i * 6, 40 - i * 6, 0.5 - i * 0.12)
        img_draw('glow_l', self.x, self.y + 16, 64 * k, 64 * k, 0.9)
        img_draw('px_lav', self.x, self.y + 16, 14, 14)
        img_draw('px_white', self.x, self.y + 16, 6, 6, 0.95)
