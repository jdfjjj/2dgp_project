import math
import random
from collections import deque

import game_settings
import game_framework
import game_world
import draw_util
import camera
from game_settings import TILE, COLS, ROWS
from draw_util import img_draw

grid = []                                # grid[줄][칸] = 글자
theme = 0                                # 층 배경 테마 번호
clock = 0.0                              # 바닥 가시가 오르내리는 시간
start = (0, 0)                           # 시작 위치 (화면 좌표)
flow = {}                                # 칸 → 주인공까지 걸음 수 (길 찾기)
flow_from = None                         # 마지막으로 길 찾기를 계산한 주인공 칸
exit_pos = (0, 0)                        # 출구 위치 (화면 좌표)
exit_dir = 'top'                         # 출구 계단이 올라가는 쪽: 'top'(위쪽 가장자리), 'left', 'right'


def tile_center(c, r):
    return c * TILE + TILE / 2, game_settings.HUD_Y - r * TILE - TILE / 2


def cell_of(x, y):
    return int(x // TILE), int((game_settings.HUD_Y - y) // TILE)


def ch_at(x, y):
    c, r = cell_of(x, y)
    if 0 <= c < COLS and 0 <= r < ROWS:
        return grid[r][c]
    return '#'


SOLID = '#BSU'                           # 지나갈 수 없는 칸: 벽, 나무통, 가시벽, 출구 계단 위쪽


def random_spots(n, avoid, min_d):
    """바닥 칸 중에서 avoid 위치와 min_d 이상 떨어진 곳을 겹치지 않게 n개 고름"""
    cells = []
    for r in range(ROWS):
        for c in range(COLS):
            x, y = tile_center(c, r)
            if grid[r][c] == '.' and math.hypot(x - avoid[0], y - avoid[1]) >= min_d:
                cells.append((x, y))
    return random.sample(cells, min(n, len(cells)))


def place_exit(min_d):
    """출구(바깥 계단). 시작 위치에서 min_d 이상 떨어진 곳 중에서 고름
    - 위쪽 가장자리: 담 한 칸을 뚫어서 E (그 너머로 계단, 잠기면 그림 속 쇠창살)
    - 왼쪽·오른쪽 가장자리: 담은 그대로 두고, 담 바로 안쪽 바닥 칸이 E (담 바깥에서 계단이 시작, 가시벽 구간은 피함)"""
    global exit_pos, exit_dir
    cand = []
    for c in range(2, COLS - 2):                                  # 위쪽 가장자리
        if grid[0][c] == '#' and grid[1][c] == '.':
            cand.append((c, 0, 'top'))
    for r in range(2, ROWS - 2):                                  # 왼쪽, 오른쪽 가장자리
        for edge, inner, d in ((0, 1, 'left'), (COLS - 1, COLS - 2, 'right')):
            if (grid[r][edge] == '#' and grid[r][inner] == '.'
                    and grid[r - 1][edge] != 'S' and grid[r + 1][edge] != 'S'):
                cand.append((inner, r, d))

    def dist(t):
        x, y = tile_center(t[0], t[1])
        return math.hypot(x - start[0], y - start[1])
    far = [t for t in cand if dist(t) >= min_d]
    c, r, exit_dir = random.choice(far or sorted(cand, key=lambda t: -dist(t))[:5])
    grid[r][c] = 'E'
    exit_pos = tile_center(c, r)


def near_floor(x, y):
    """(x, y)에서 가장 가까운 빈 바닥 칸의 가운데 (열쇠·빛 조각을 구덩이나 가시 위에 떨어뜨리지 않게)"""
    c0, r0 = cell_of(x, y)
    for rad in range(6):
        for dr in range(-rad, rad + 1):
            for dc in range(-rad, rad + 1):
                if max(abs(dc), abs(dr)) != rad:
                    continue
                c, r = c0 + dc, r0 + dr
                if 0 < c < COLS - 1 and 0 < r < ROWS - 1 and grid[r][c] == '.':
                    return tile_center(c, r)
    return start


def can_see(x1, y1, x2, y2):
    """두 점 사이에 벽이 없으면 True (8px 간격으로 검사, 나무통은 시야를 가리지 않음)"""
    n = max(1, int(math.hypot(x2 - x1, y2 - y1) / 8))
    for i in range(1, n):
        t = i / n
        if ch_at(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t) in '#S':
            return False
    return True


def clear_path(x1, y1, x2, y2):
    """두 점 사이를 똑바로 걸어갈 수 있는지 (벽, 나무통, 가시벽, 구덩이가 없으면 True)"""
    n = max(1, int(math.hypot(x2 - x1, y2 - y1) / 8))
    for i in range(1, n):
        t = i / n
        ch = ch_at(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
        if ch in SOLID or ch == 'O':
            return False
    return True


def touching(x, y, r, chars):
    """(x, y)가 중심이고 반지름 r인 몸의 네 모서리 중 chars 칸에 닿은 곳이 있으면 그 칸의 가운데, 없으면 None"""
    for px, py in ((x - r, y - r), (x + r, y - r), (x - r, y + r), (x + r, y + r)):
        if ch_at(px, py) in chars:
            return tile_center(*cell_of(px, py))
    return None


def blocked(x, y, r):
    """(x, y)가 중심이고 반지름 r인 몸이 지나갈 수 없는 칸에 닿는지"""
    return touching(x, y, r, SOLID) is not None


def move(o, dx, dy):
    """가로, 세로를 따로 움직여서, 벽에 막혀도 벽을 따라 미끄러지듯 이동"""
    if not blocked(o.x + dx, o.y, o.r):
        o.x += dx
    if not blocked(o.x, o.y + dy, o.r):
        o.y += dy


def update_flow(x, y):
    """주인공이 있는 칸에서 BFS로 모든 칸까지 걸음 수를 계산 (주인공이 다른 칸으로 옮겼을 때만)"""
    global flow, flow_from
    here = cell_of(x, y)
    if here == flow_from:
        return
    flow_from = here
    flow = {here: 0}
    q = deque([here])
    while q:
        c, r = q.popleft()
        for nc, nr in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
            if (0 <= nc < COLS and 0 <= nr < ROWS and (nc, nr) not in flow
                    and grid[nr][nc] not in SOLID and grid[nr][nc] != 'O'):
                flow[(nc, nr)] = flow[(c, r)] + 1
                q.append((nc, nr))


def next_step(x, y):
    """(x, y)에서 주인공 쪽으로 한 칸 다가가는 이웃 칸의 가운데 (길이 없거나 이미 같은 칸이면 None)"""
    c, r = cell_of(x, y)
    d = flow.get((c, r))
    if d is None:
        return None
    best = None
    for nc, nr in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
        nd = flow.get((nc, nr))
        if nd is not None and nd < d:
            d, best = nd, (nc, nr)
    return tile_center(*best) if best else None


def spikes_up(c, r):
    """바닥 가시가 올라와 있는지: SPIKE_TIME마다 오르내리고, 이웃 칸은 번갈아 움직임"""
    t = game_settings.SPIKE_TIME
    return (clock + ((c + r) % 2) * t) % (t * 2) < t


def spike_at(x, y):
    """(x, y)에 올라온 바닥 가시가 있는지"""
    return ch_at(x, y) == '^' and spikes_up(*cell_of(x, y))


def build(rows):
    """맵 글자 목록으로 grid를 만들고 시작 위치를 찾음 ('#' 벽, '.' 바닥, 'B' 나무통, 'P' 시작 위치)"""
    global grid, start, flow_from
    grid = [list(row) for row in rows]
    flow_from = None                             # 새 맵이면 길 찾기를 다시 계산
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch == 'P':
                start = tile_center(c, r)
                grid[r][c] = '.'


def draw_tile(c, r):
    x, y = tile_center(c, r)
    ch = grid[r][c]
    if ch == '#':
        img_draw('t_wall%d' % theme, x, y, TILE, TILE)
        return
    if ch == 'S':
        img_draw('t_spike', x, y, TILE, TILE)
        return
    if ch == 'O':
        img_draw('t_pit', x, y, TILE, TILE)
        if r > 0 and grid[r - 1][c] != 'O':                  # 위쪽 가장자리: 구덩이 안쪽 벽이 보임
            img_draw('pit_edge', x, y + 10, TILE, 12)
        if r < ROWS - 1 and grid[r + 1][c] != 'O':           # 아래쪽 가장자리: 얇은 턱
            img_draw('pit_lip', x, y - 14, TILE, 4)
        return
    if ch == '^':
        name = 't_fspike%d' if spikes_up(c, r) else 't_fdown%d'
        img_draw(name % theme, x, y, TILE, TILE)
        return
    variant = 'b' if (c * 7 + r * 13) % 11 == 0 else 'a'     # 가끔 금 간 바닥
    img_draw('t_floor%d%s' % (theme, variant), x, y, TILE, TILE)
    if ch == 'B':
        s = 0.8 + ((c * 31 + r * 17) % 4) * 0.1          # 통마다 크기가 조금씩 다름 (0.8 ~ 1.1배)
        img_draw('shadow', x, y - 11, 28 * s, 8 * s, 0.8)
        img_draw('barrel', x, y - 11 + 13 * s, 28 * s, 26 * s)
    if ch == 'E':                                            # 출구 아치문 (바닥 위에)
        img_draw('door', x, y + 4, 32, 40)


class LevelView:
    """맵 전체를 그리는 객체 (게임 월드의 바닥 레이어에 넣음).
    원근 시점이면 바닥만 그리고, 벽·나무통·출구는 줄마다 camera.WallRow 가 캐릭터 레이어에서 그림"""

    def __init__(self):
        if game_settings.PERSPECTIVE:
            camera.look_at(*start)                                   # 새 층: 카메라를 시작 위치로
            game_world.add_objects([camera.WallRow(r) for r in range(-camera.PAD, ROWS + camera.PAD)],
                                   game_world.LAYER_CHAR)

    def update(self):
        global clock
        clock += game_framework.frame_time

    def draw(self):
        if game_settings.PERSPECTIVE:
            draw_util.CAM = camera                                   # 여기부터 그리는 월드는 원근 투영 (정보창에서 끔)
            camera.draw_floor()
            return
        for r in range(ROWS):
            for c in range(COLS):
                draw_tile(c, r)
