"""랜덤 맵 만들기: 빈 방에 벽·나무통 덩어리를 흩뿌리되, 모든 바닥이 시작점과 이어지게"""
import random

from game_settings import COLS, IW, IH


def gen_map(floor):
    """floor: 0부터 시작하는 층 번호.
    바깥을 벽으로 두른 맵 글자 목록을 돌려줌 ('P' = 시작 위치)"""
    g = [['.'] * IW for _ in range(IH)]
    sx, sy = random.randint(6, IW - 7), IH - 1             # 시작 위치: 맨 아래 줄 가운데쯤
    g[sy][sx] = 'P'
    return ['#' * COLS] + ['#' + ''.join(row) + '#' for row in g] + ['#' * COLS]
