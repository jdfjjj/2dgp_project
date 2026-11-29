"""층마다 달라지는 값 (PRD 8.3). f = 0부터 시작하는 층 번호 (화면에는 f + 1층)
적 수, 열쇠 조건, 빛 조각 수, 적 속도·감지 거리, 빛이 줄어드는 속도, 적 증원 주기, 배경 테마"""
import game_settings

BOSS_EVERY = 5                   # 이 층마다 보스층 (5, 10, 15층). 보스는 4주차, 지금은 배경 테마만
KIND_NAME = {'hunt': '사냥', 'boss': '보스', 'dark': '정전', 'chase': '추적'}


def is_boss(f):
    """보스층인지 (5층마다)"""
    return (f + 1) % BOSS_EVERY == 0


def kind(f):
    """층 종류: 1~2층 사냥, 5층마다 보스. 3층부터는 (사냥, 사냥, 정전)이 돌아가고 6층부터는 가운데가 추적
    (3 사냥, 4 정전, 6 추적, 7 정전, 8 사냥, 9 추적, 11 사냥, 12 추적, 13 정전 …)"""
    if is_boss(f):
        return 'boss'
    if f < 2:
        return 'hunt'
    return ('hunt', 'chase' if f >= 5 else 'hunt', 'dark')[(f - 1) % 3]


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
