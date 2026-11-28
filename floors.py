"""층마다 달라지는 값 (PRD 8.3). f = 0부터 시작하는 층 번호 (화면에는 f + 1층)
적 수, 열쇠 조건, 빛 조각 수, 적 속도·감지 거리, 빛이 줄어드는 속도, 적 증원 주기, 배경 테마"""
import game_settings

BOSS_EVERY = 5                   # 이 층마다 보스층 (5, 10, 15층). 보스는 4주차, 지금은 배경 테마만
KIND_NAME = {'hunt': '사냥', 'boss': '보스'}     # 층 종류 이름 (4주차에 정전·추적·보스 추가)


def is_boss(f):
    """보스층인지 (5층마다)"""
    return (f + 1) % BOSS_EVERY == 0


def kind(f):
    """층 종류: 5층마다 보스, 나머지는 사냥 (7번: 3층부터 사냥/사냥/정전, 6층부터 사냥/추적/정전)"""
    return 'boss' if is_boss(f) else 'hunt'


def theme(f):
    """배경 테마 번호: 보스층은 THE ABYSS(4), 나머지는 다섯 층마다 0 → 3 순서로"""
    if is_boss(f):
        return 4
    return f % BOSS_EVERY


def enemy_kinds(f):
    """층 시작 때 놓을 적 목록.
    그림자 min(3 + f, 8) 중에서 2층부터 min(1 + f / 2, 4) 마리는 튀는 그림자,
    빛 도둑 3층부터 min(1 + (f - 2) / 2, 4), 큰 그림자 4층부터 min(1 + (f - 3) / 3, 3)"""
    if is_boss(f):                                   # 보스층: 보스 + 그림자 둘 (증원 없음, 보스가 불러냄)
        return ['boss'] + ['blob'] * 2
    shadows = min(3 + f, 8)
    hoppers = min(1 + f // 2, 4) if f >= 1 else 0
    thieves = min(1 + (f - 2) // 2, 4) if f >= 2 else 0
    brutes = min(1 + (f - 3) // 3, 3) if f >= 3 else 0
    return ['blob'] * (shadows - hoppers) + ['hopper'] * hoppers + ['thief'] * thieves + ['brute'] * brutes


def need(total):
    """열쇠에 필요한 처치 수: min(max(3, 전체 적 - 2), 14)"""
    return min(max(3, total - 2), 14)


def shards(f):
    """빛 조각 수: max(4, 8 - f / 2)"""
    return max(4, 8 - f // 2)


def enemy_speed(f):
    """적 속도 배율: min(1 + 0.05f, 1.5)"""
    return min(1 + 0.05 * f, 1.5)


def detect_bonus(f):
    """적이 알아채는 거리에 더하는 값 (px): 층마다 8, 최대 80"""
    return min(8 * f, 80)


def light_decay(f):
    """1초에 줄어드는 빛: 0.25 + 층마다 0.03, 최대 0.6"""
    return min(game_settings.LIGHT_DECAY + 0.03 * f, 0.6)


def spawn_every(f):
    """적 증원 주기 (초): max(4, 11 - 0.7f)"""
    return max(4.0, 11 - 0.7 * f)
