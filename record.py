"""최고 기록: 도달한 최고 층을 파일(best_floor.txt)에 저장 (게임을 껐다 켜도 남음)"""
import game_settings

best = 0                         # 지금까지 도달한 최고 층 (1층부터)


def load():
    """파일에서 최고 기록을 읽음 (없으면 0)"""
    global best
    try:
        with open(game_settings.RECORD_FILE) as f:
            best = int(f.read().strip() or 0)
    except FileNotFoundError:
        best = 0


def reach(floor):
    """floor층에 도착: 최고 기록보다 높으면 저장 (START_FLOOR 로 시험할 때는 저장 안 함)"""
    global best
    if game_settings.START_FLOOR or floor <= best:
        return
    best = floor
    with open(game_settings.RECORD_FILE, 'w') as f:
        f.write(str(best))


load()
