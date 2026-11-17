"""랜덤 맵 만들기: 빈 방에 벽·나무통 덩어리를 흩뿌리되, 모든 바닥이 시작점과 이어지게"""
import random
from collections import deque

from game_settings import COLS, IW, IH

PASSABLE = '.P'                  # 걸어 다닐 수 있는 칸

BLOCKS = {                       # 덩어리 크기 후보 (가로, 세로)
    '#': [(2, 2), (2, 1), (1, 2), (3, 1), (1, 3), (2, 3), (3, 2)],     # 벽
    'B': [(1, 1), (1, 1), (2, 1)],                                     # 나무통
}
TRIES = 30                       # 덩어리 하나를 놓을 자리를 찾아보는 횟수


def connected(g, sx, sy):
    """BFS: 시작점에서 갈 수 있는 칸 수가 전체 바닥 칸 수와 같으면 모두 이어진 것"""
    total = sum(1 for row in g for c in row if c in PASSABLE)
    seen = {(sx, sy)}
    q = deque([(sx, sy)])
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < IW and 0 <= ny < IH and (nx, ny) not in seen and g[ny][nx] in PASSABLE:
                seen.add((nx, ny))
                q.append((nx, ny))
    return len(seen) == total


def place(g, ch, reserved, sx, sy):
    """덩어리 하나를 빈 자리에 놓음. 길이 끊기면 되돌리고 다른 자리를 찾음"""
    w, h = random.choice(BLOCKS[ch])
    for _ in range(TRIES):
        x = random.randint(1, IW - 1 - w)        # 안쪽 맨 가장자리 한 줄은 늘 비워 둠 (통로)
        y = random.randint(1, IH - 1 - h)
        cells = [(x + i, y + j) for j in range(h) for i in range(w)]
        if any(g[cy][cx] != '.' or (cx, cy) in reserved for cx, cy in cells):
            continue
        for cx, cy in cells:
            g[cy][cx] = ch
        if connected(g, sx, sy):
            return True
        for cx, cy in cells:                     # 길이 막혔으면 취소
            g[cy][cx] = '.'
    return False


def gen_map(floor):
    """floor: 0부터 시작하는 층 번호. 높을수록 벽이 많아짐.
    바깥을 벽으로 두른 맵 글자 목록을 돌려줌 ('P' = 시작 위치)"""
    g = [['.'] * IW for _ in range(IH)]
    sx, sy = random.randint(6, IW - 7), IH - 1             # 시작 위치: 맨 아래 줄 가운데쯤
    g[sy][sx] = 'P'
    reserved = {(x, y) for y in range(IH - 4, IH) for x in range(sx - 3, sx + 4)}   # 시작 주변은 비워 둠
    plan = ['#'] * (random.randint(5, 7) + min(floor, 4)) + ['B'] * random.randint(3, 6)
    random.shuffle(plan)
    for ch in plan:
        place(g, ch, reserved, sx, sy)
    return ['#' * COLS] + ['#' + ''.join(row) + '#' for row in g] + ['#' * COLS]
