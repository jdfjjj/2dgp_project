"""타격감: 화면 흔들림과 히트스톱.
- shake(세기, 시간): 화면이 잠깐 흔들리다 점점 잦아듦. play_mode.draw 에서 apply 로 draw_util.OFF 에 넣고,
  hud.draw 맨 앞에서 reset 으로 0 (정보창은 안 흔들림)
- hitstop(시간): 그 시간 동안 게임이 멈춤 (베는 순간 칼이 걸리는 느낌). play_mode.update 맨 앞에서 frozen 으로 확인"""
import random

import game_settings
import draw_util

power = 0.0                                        # 흔들림 세기 (px)
left = 0.0                                         # 흔들림 남은 시간 (초)
total = 1.0                                        # 이번 흔들림 전체 시간 (점점 약해지게)
stop = 0.0                                         # 히트스톱 남은 시간 (초)
flash_t = 0.0                                      # 화면이 하얗게 번쩍하는 남은 시간 (초)


def shake(p, t):
    """화면 흔들림 (세기 p px, t 초). 지금 흔들림보다 세면 바꿈"""
    global power, left, total
    if left <= 0 or p >= power * left / total:
        power, left, total = p, t, t


def hitstop(t):
    """t 초 동안 게임을 멈춤 (이미 멈춰 있으면 더 긴 쪽으로)"""
    global stop
    stop = max(stop, t)


def frozen(dt):
    """매 프레임 부름: 흔들림·번쩍임 시간을 줄이고, 히트스톱 중이면 True (그 프레임은 게임을 멈춤)"""
    global stop, left, flash_t
    left = max(0.0, left - dt)
    flash_t = max(0.0, flash_t - dt)
    if stop > 0:
        stop -= dt
        return True
    return False


def apply():
    """흔들림을 화면 오프셋(draw_util.OFF)에 넣음 (남은 시간에 따라 점점 약해짐)"""
    k = power * left / total if left > 0 else 0.0
    draw_util.OFF[0] = random.uniform(-k, k)
    draw_util.OFF[1] = random.uniform(-k, k)


def reset():
    """화면 오프셋을 0으로 (정보창처럼 흔들리면 안 되는 것을 그리기 전에)"""
    draw_util.OFF[0] = draw_util.OFF[1] = 0


def flash():
    """화면이 하얗게 번쩍했다가 빠짐 (FLASH_TIME 동안)"""
    global flash_t
    flash_t = game_settings.FLASH_TIME


def draw_flash():
    """하얀 번쩍임을 화면 전체에 덮어 그림 (처음이 가장 진하고 점점 빠짐)"""
    if flash_t > 0:
        draw_util.box('px_white', 0, 0, game_settings.W, game_settings.H, 0.7 * flash_t / game_settings.FLASH_TIME)
