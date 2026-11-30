"""층마다 달라지는 값 (PRD 8.3). f = 0부터 시작하는 층 번호 (화면에는 f + 1층)
적 수, 열쇠 조건, 빛 조각 수, 적 속도·감지 거리, 빛이 줄어드는 속도, 적 증원 주기, 배경 테마"""
import random

import game_settings

BOSS_EVERY = 5                   # 이 층마다 보스층 (5, 10, 15층 …)
KIND_NAME = {'hunt': '사냥', 'boss': '보스', 'dark': '정전', 'chase': '추적'}

_kinds = []                      # 이번 판의 층 종류 (0층부터 차례로 뽑아 둠). 새 판마다 비움


def new_run():
    """새 판 시작: 층 종류를 다시 뽑게 비움"""
    _kinds.clear()


def is_boss(f):
    """보스층인지 (5층마다)"""
    return (f + 1) % BOSS_EVERY == 0


def _pick(f):
    """f층 종류 하나 뽑기: 보스층은 보스, 1~3층은 사냥, 나머지는 사냥·추적(6층부터)·정전 중 같은 확률.
    같은 종류는 두 번 연속까지만 (앞 두 층이 같으면 그 종류는 빼고 뽑음)"""
    if is_boss(f):
        return 'boss'
    if f < 3:
        return 'hunt'
    pool = ['hunt', 'dark'] + (['chase'] if f >= 5 else [])
    if len(_kinds) >= 2 and _kinds[-1] == _kinds[-2] and _kinds[-1] in pool:
        pool.remove(_kinds[-1])
    return random.choice(pool)


def kind(f):
    """층 종류 (이번 판에서 처음 물어볼 때 차례로 뽑아 두고, 같은 판 안에서는 그대로)"""
    while len(_kinds) <= f:
        _kinds.append(_pick(len(_kinds)))
    return _kinds[f]


def theme(f):
    """배경 테마 번호: 보스층은 THE ABYSS(4), 나머지는 다섯 층마다 0 → 3 순서로"""
    if is_boss(f):
        return 4
    return f % BOSS_EVERY


def enemy_kinds(f):
    """층 시작 때 놓을 적 목록 (끝없이 조금씩 늘어남).
    적 수: 9층까지 층마다 1마리 (3 + f), 그 뒤로는 2층마다 1마리 (11 + (f - 8) / 2)
    그중 튀는 그림자 2층부터 min(1 + (f - 1) / 4, 4), 빛 도둑 3층부터 min(1 + (f - 2) / 4, 4),
    큰 그림자 4층부터 min(1 + (f - 3) / 4, 3), 나머지는 그림자.
    보스층: 보스 + 그림자 (5층 2마리, 보스층마다 1마리씩 더)"""
    if is_boss(f):                                   # 보스층: 증원 없음, 보스가 불러냄
        return ['boss'] + ['blob'] * (1 + (f + 1) // BOSS_EVERY)
    total = 3 + f if f <= 8 else 11 + (f - 8) // 2
    hoppers = min(1 + (f - 1) // 4, 4) if f >= 1 else 0
    thieves = min(1 + (f - 2) // 4, 4) if f >= 2 else 0
    brutes = min(1 + (f - 3) // 4, 3) if f >= 3 else 0
    blobs = total - hoppers - thieves - brutes
    return ['blob'] * blobs + ['hopper'] * hoppers + ['thief'] * thieves + ['brute'] * brutes


def need(total):
    """열쇠에 필요한 처치 수: min(max(3, 전체 적 - 2), 14)"""
    return min(max(3, total - 2), 14)


def shards(f):
    """빛 조각 수: max(4, 8 - f / 2), 정전층은 DARK_SHARDS 배"""
    n = max(4, 8 - f // 2)
    return round(n * game_settings.DARK_SHARDS) if kind(f) == 'dark' else n


def enemy_speed(f):
    """적 속도 배율: 11층까지 1 + 0.05f (최대 1.5), 그 뒤로 층마다 0.01씩 더"""
    return min(1 + 0.05 * f, 1.5) + 0.01 * max(0, f - 10)


def detect_bonus(f):
    """적이 알아채는 거리에 더하는 값 (px): 층마다 8, 최대 80"""
    return min(8 * f, 80)


def light_decay(f):
    """1초에 줄어드는 빛: 11층까지 0.25 + 층마다 0.03 (최대 0.55), 그 뒤로 층마다 0.015씩 더. 정전층은 DARK_DECAY 배"""
    v = min(game_settings.LIGHT_DECAY + 0.03 * f, 0.55) + 0.015 * max(0, f - 10)
    return v * game_settings.DARK_DECAY if kind(f) == 'dark' else v


def spawn_every(f):
    """적 증원 주기 (초): 11층까지 max(4, 11 - 0.7f), 그 뒤로 층마다 0.1초씩 빨라짐 (2초보다는 안 빨라짐)"""
    return max(2.0, max(4.0, 11 - 0.7 * f) - 0.1 * max(0, f - 10))
