import math
import random

import game_framework
import game_world
from draw_util import img_draw, IMG, say, get_font, text_width, dashed_ring
import art
import draw_util

SIGN_GAP = 3                     # 떠오르는 숫자에서 부호(+, -)와 숫자 사이 간격 (px)
FX_ROT = 0.0                     # 베기 궤적 그림 방향 보정 (라디안): 바라보는 방향과 어긋나면 조절

class Particle:
    """작은 네모 조각 (도트 느낌): 사방으로 튀었다가 사라짐"""

    def __init__(self, x, y, img, speed):
        a = random.uniform(0, math.tau)
        s = random.uniform(0.3, 1.0) * speed
        self.x, self.y = x, y
        self.vx, self.vy = math.cos(a) * s, math.sin(a) * s
        self.img = img
        self.life = self.max_life = random.uniform(0.25, 0.5)
        self.size = random.choice((2, 4))

    def update(self):
        dt = game_framework.frame_time
        self.x += self.vx * dt
        self.y += self.vy * dt
        decay = math.exp(-6 * dt)
        self.vx *= decay
        self.vy *= decay
        self.life -= dt
        if self.life <= 0:
            game_world.remove_object(self)

    def draw(self):
        img_draw(self.img, self.x, self.y, self.size, self.size, self.life / self.max_life)


class Slash:
    """공격 이펙트: 부채꼴이 번쩍 빛났다가 사라짐"""
    TIME = 0.15

    def __init__(self, x, y, ang, reach, arc):
        self.x, self.y = x, y
        self.ang, self.reach = ang, reach
        self.name = 'fan%d' % int(round(arc))
        if self.name not in IMG:
            self.name = 'fan110'
        self.t = Slash.TIME

    def update(self):
        self.t -= game_framework.frame_time
        if self.t <= 0:
            game_world.remove_object(self)

    def draw(self):
        k = self.t / Slash.TIME
        s = self.reach * 2 * (1.05 - 0.1 * k)                   # 살짝 퍼지면서 사라짐
        img_draw(self.name, self.x, self.y, s, s, 0.9 * k, self.ang)


class FloatText:
    """위로 떠오르다가 사라지는 글자. icon을 주면 글자 왼쪽에 작은 그림을 붙임 (예: 하트 -1, 빛 -3)"""
    TIME = 0.8

    def __init__(self, x, y, s, color, size, icon=None):
        self.x, self.y = x, y
        self.s, self.color, self.size = s, color, size
        self.icon = icon
        self.t = FloatText.TIME

    def update(self):
        dt = game_framework.frame_time
        self.t -= dt
        self.y += 30 * dt
        if self.t <= 0:
            game_world.remove_object(self)

    def draw(self):
        if not self.icon:
            say(self.s, self.x, self.y, self.size, self.color, 'center', 'pixel')
            return
        img_draw(self.icon, self.x - 10, self.y, 18, 18 if self.icon == 'i_light' else 16)
        x, s = self.x + 2, self.s
        if s and s[0] in '+-':                   # 부호와 숫자 사이를 조금 띄움
            say(s[0], x, self.y, self.size, self.color, 'left', 'pixel')
            x += text_width(get_font(self.size, 'pixel'), s[0], self.size) + SIGN_GAP
            s = s[1:]
        say(s, x, self.y, self.size, self.color, 'left', 'pixel')


class Dying:
    """적이 죽는 모습: 잠깐 동안 납작해지며 사라짐 (적 객체의 draw_dying 으로 그림)"""
    TIME = 0.35

    def __init__(self, e):
        self.e = e
        self.y = e.y                             # 캐릭터 레이어에서 앞뒤 정렬용
        self.t = Dying.TIME

    def update(self):
        self.t -= game_framework.frame_time
        if self.t <= 0:
            game_world.remove_object(self)

    def draw(self):
        self.e.draw_dying(max(0.05, self.t / Dying.TIME))

class Flash:
    """AI 이펙트 그림(4 × 4)의 한 줄을 time 초 동안 4장 넘기며, 빛을 더하는 방식으로 그림.
    effects.png  row 0: 베기 궤적, 1: 타격 불꽃, 2: 빛 구슬 착지 고리, 3: 처치 빛 알갱이
    effects2.png row 0: 내려찍기 충격파, 1: 빛 조각 반짝임, 2: 적 나타남, 3: 금빛 노출"""
    TIME = 0.3

    def __init__(self, x, y, row, size, rad=0.0, sheet=1, time=TIME):
        self.x, self.y = x, y
        self.row, self.size, self.rad = row, size, rad
        self.sheet, self.time = sheet, time
        self.t = 0.0

    def update(self):
        self.t += game_framework.frame_time
        if self.t >= self.time:
            game_world.remove_object(self)

    def draw(self):
        img = art.fx2 if self.sheet == 2 else art.fx
        if img is None:
            return
        fw, fh = img.w // 4, img.h // 4
        col = min(3, int(self.t / self.time * 4))
        x, y, s = self.x, self.y, self.size
        if draw_util.CAM:
            x, y, k = draw_util.CAM.project(x, y)
            s *= k
        img.clip_composite_draw(col * fw, (3 - self.row) * fh, fw, fh, self.rad, '',
                                x + draw_util.OFF[0], y + draw_util.OFF[1], s, s)


class Shock:
    """내려찍기 충격파: 경고 점선 고리가 바깥으로 튕겨 나가며 옅어짐 (경고와 같은 색·모양)"""
    TIME = 0.35

    def __init__(self, x, y, r, spin):
        self.x, self.y, self.r, self.spin = x, y, r, spin
        self.t = 0.0

    def update(self):
        self.t += game_framework.frame_time
        if self.t >= Shock.TIME:
            game_world.remove_object(self)

    def draw(self):
        k = self.t / Shock.TIME
        e = 1 - (1 - k) ** 2                                       # 처음에 빠르게 퍼지고 끝에 느려짐
        dashed_ring(self.x, self.y, self.r * (1 + 0.35 * e), 6 * (1 - k) + 2, (255, 150, 150), 0.95 * (1 - k),
                    self.spin + k * 0.6)
        dashed_ring(self.x, self.y, self.r * (1 + 0.2 * e), 3, (235, 70, 80), 0.7 * (1 - k), self.spin + k * 0.6)


def shock(x, y, r, spin=0.0):
    """내려찍기 충격파 (경고 고리 반지름 r, 점선이 돌아가 있던 각도 spin)"""
    game_world.add_object(Shock(x, y, r, spin), game_world.LAYER_FX)


def flash(x, y, row, size, rad=0.0):
    """AI 이펙트 한 번 (그림이 없으면 아무것도 안 함)"""
    if art.ok:
        game_world.add_object(Flash(x, y, row, size, rad), game_world.LAYER_FX)


def flash2(x, y, row, size, time=Flash.TIME):
    """이펙트 그림 2 (effects2.png) 한 번: 0 내려찍기 충격파, 1 빛 조각 반짝임, 2 적 나타남, 3 금빛 노출 (그림이 없으면 아무것도 안 함)"""
    if art.ok and art.fx2:
        game_world.add_object(Flash(x, y, row, size, 0.0, 2, time), game_world.LAYER_FX)


def burst(x, y, img, n, speed=110):
    """조각 n개를 한꺼번에 흩뿌림"""
    game_world.add_objects([Particle(x, y, img, speed) for _ in range(n)], game_world.LAYER_FX)


def slash(x, y, ang, reach, arc):
    """공격 이펙트: AI 그림이 있으면 베기 궤적만, 없으면 예전 금빛 부채꼴 번쩍임"""
    if art.ok:
        flash(x + math.cos(ang) * reach * 0.45, y + math.sin(ang) * reach * 0.45, 0, reach * 1.9, ang + FX_ROT)
        return
    game_world.add_object(Slash(x, y, ang, reach, arc), game_world.LAYER_FX)

def text(x, y, s, color='w', size=22, icon=None):
    game_world.add_object(FloatText(x, y, s, color, size, icon), game_world.LAYER_FX)


def dying(e):
    """죽은 적 자리에 죽는 모습을 남김 (어둠 아래 캐릭터 레이어: 빛이 닿아야 보임)"""
    game_world.add_object(Dying(e), game_world.LAYER_CHAR)
    flash(e.x, e.y + 16, 3, 90)                  # 보랏빛 처치 빛 알갱이