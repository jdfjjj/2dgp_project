import os
from pico2d import SDLK_w, SDLK_a, SDLK_s, SDLK_d, SDLK_SPACE

# ─────────── 화면 / 경로 ───────────
def _screen_width():
    """게임 화면 너비: 세로 640 은 그대로 두고 가로를 모니터 비율에 맞춤 (풀스크린에서 검은 띠가 안 생기게).
    16:9 → 1138, 16:10 → 1024, 3:2 → 960. 너무 좁거나 넓으면 960~1280 안으로. 모니터를 못 읽으면 1138"""
    try:
        import ctypes
        import sdl2
    except ImportError as exc:
        print('[game_settings] 모니터 해상도를 읽지 못했습니다: %s' % exc)
        return 1138
    if sdl2.SDL_Init(sdl2.SDL_INIT_VIDEO) != 0:
        print('[game_settings] SDL 비디오 초기화에 실패했습니다; 기본 너비 1138을 사용합니다')
        return 1138
    m = sdl2.SDL_DisplayMode()
    if sdl2.SDL_GetDesktopDisplayMode(0, ctypes.byref(m)) == 0 and m.h > 0:
        return max(960, min(1280, round(640 * m.w / m.h)))
    print('[game_settings] 모니터 해상도를 읽지 못했습니다; 기본 너비 1138을 사용합니다')
    return 1138


W, H = _screen_width(), 640      # 세로 640, 가로는 모니터 비율대로
TILE = 32
COLS, ROWS = 30, 18
HUD_Y = ROWS * TILE
IW, IH = COLS - 2, ROWS - 2
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GEN_DIR = os.path.join(BASE_DIR, 'escape_assets')
RECORD_FILE = os.path.join(BASE_DIR, 'best_floor.txt')   # 최고 층 기록 파일 (각자 기록이라 저장소에는 안 올림)
TITLE = 'IN THE DARK'
FULLSCREEN = True                # True면 풀스크린으로 시작 (F11 로 창 ↔ 풀스크린), 작업할 때는 False 로 바꿔도 됨
START_FLOOR = 0                  # 시작 층 (0 = 1층). 확인할 때만 올려서 그 층부터 바로 시작

# ─────────── 키 ───────────
KEY_UP = (SDLK_w,)
KEY_DOWN = (SDLK_s,)
KEY_LEFT = (SDLK_a,)
KEY_RIGHT = (SDLK_d,)
KEY_MOVE = KEY_UP + KEY_DOWN + KEY_LEFT + KEY_RIGHT
MOUSE_LEFT = 1                   # 마우스 왼쪽 버튼: 공격
ATTACK_TIME = 0.16               # 공격 자세를 보여 주는 시간 (초)
KEY_THROW = (SDLK_SPACE,)        # 빛 던지기
THROW_TIME = 0.15                # 던지는 자세를 보여 주는 시간 (초)
ORB_SPEED = 420                  # 빛 구슬이 날아가는 속도 (px/s)
ORB_RANGE = 300                  # 빛 구슬이 날아가는 최대 거리 (px)
ORB_LIGHT = 70                   # 떨어진 빛 구슬이 밝히는 반경 (px)
STUN_TIME = 0.9                  # 빛 구슬에 맞은 적이 기절하는 시간 (초)
MAX_HEARTS = 3                   # 하트 개수
INVULN_TIME = 1.3                # 맞은 뒤 무적 시간 (초)
HURT_TIME = 0.35                 # 피격 그림을 보여 주는 시간 (초)
PLAYER_KNOCK = 520               # 맞았을 때 밀려나는 속도 (px/s). 약 65px 밀려서 적이 부채꼴 끝에 걸림
DEATH_DELAY = 1.0                # 쓰러진 뒤 게임 오버 화면까지 (초)

# ─────────── 물리 단위 (16강) : 타일 한 칸(32px) = 0.5m ───────────
PIXEL_PER_METER = 32.0 / 0.5


def kmph_to_pps(kmph):
    return kmph * 1000.0 / 3600.0 * PIXEL_PER_METER


PLAYER_SPEED_KMPH = 10.7         # 가볍게 뛰는 속도 (약 190 px/s)
STRIDE_LENGTH_M = 1.2            # 한 걸음 주기의 길이
WALK_FRAMES_PER_STRIDE = 4       # 한 걸음 주기에 들어가는 애니메이션 장 수

# ─────────── 빛 / 시야 ───────────
LIGHT_BASE = 46                  # 빛이 없을 때 시야 (px)
START_LIGHT = 8.0                # 층 시작할 때 빛
LIGHT_DECAY = 0.25               # 1층에서 1초에 줄어드는 빛 (층마다 빨라짐: floors.light_decay)
SHARD_LIGHT = 7                  # 빛 조각 하나로 채워지는 빛
DARK_DECAY = 2.2                 # 정전층: 빛이 줄어드는 속도 배율
DARK_SHARDS = 1.6                # 정전층: 빛 조각 수 배율
DARK_SIGHT = 0.85                # 정전층: 시야 배율 (1 이면 다른 층과 같음)
BLACKOUT_GAP = (9.0, 15.0)       # 정전층: 불이 꺼지는 간격 (초, 이 사이에서 랜덤)
BLACKOUT_TIME = 2.0              # 정전층: 불이 꺼져 있는 시간 (초, 처음 깜빡임 포함)
BLACKOUT_SIGHT = 16              # 정전층: 불이 꺼졌을 때 시야 (px)
EXIT_MIN_DIST = 380              # 출구는 시작 위치에서 이만큼 이상 떨어진 곳에 (px)
READY_TIME = 3.0                 # 층 시작 카운트다운 (초)
ASCEND_TIME = 1.2                # 출구 계단을 걸어 올라가는 시간 (초)
EXIT_STAIR_H = 1.8               # 출구 계단 꼭대기 높이 (타일)
EXIT_STAIR_LEN = 2.4             # 위쪽 출구: 담 틈 가운데에서 계단 꼭대기까지 걸어가는 거리 (타일)
CELL = 16                        # 어둠 칸 크기 (버벅이면 24로)
LIGHT_CORE = 0.2                 # 빛 반경 중 완전히 밝은 가운데 비율 (바깥으로 갈수록 빠르게 어두워짐)
LIGHT_FLICKER = 0.025             # 주인공 빛이 횃불처럼 커졌다 작아지는 정도 (0.02 = 거의 안 보임)
LIGHT_SWAY = 1                   # 주인공 빛 가운데가 흔들리는 정도 (px)
DUST_N = 3                       # 빛 속 먼지: 칸 몇 개에 하나꼴로 먼지 알갱이 (클수록 적음)
DUST_A = 0.5                     # 빛 속 먼지 밝기
ABYSS_HIGH = (120, 66, 190)      # 탑 바깥 심연: 높이 올라갈수록 일렁임이 이 색(밝은 보라)에 가까워짐
ABYSS_TOP_FLOOR = 15             # 이 층에서 심연이 가장 밝아짐
BASE_STATS = dict(speed=kmph_to_pps(PLAYER_SPEED_KMPH), light_cap=20.0, sight=150.0,
                  reach=72.0, arc=110.0, slash_cd=0.42, dmg=1,       # 공격 사거리, 각도, 대기시간, 피해
                  throw_cost=1.5, throw_cd=0.35, orb_life=5.0,     # 던지기 비용, 대기시간, 빛 구슬 지속시간
                  max_hearts=MAX_HEARTS, shield=0,                 # 최대 하트, 방어막 수 (특별 강화)
                  combo=0, burst=0, spare=0, nodark=0)             # 연속 공격, 빛 폭발, 비상등, 어둠 막기 (특별 강화)

# ─────────── 특별 강화 (보스층에서만) ───────────
COMBO_DELAY = 0.15               # 연속 공격: 두 번째 공격까지 시간 (초)
BURST_R = 120                    # 빛 폭발: 떨어진 빛 구슬 주변 기절 반경 (px)
SPARE_LIGHT = 20                 # 비상등: 빛이 다 떨어지면 채워 주는 빛

# ─────────── 층 배경 테마 ───────────
THEMES = [
    dict(name='VIOLET CRYPT', floor=(44, 38, 62), line=(28, 24, 42), wall=(74, 64, 102), wdark=(36, 30, 54)),
    dict(name='MOSSY HALLS', floor=(36, 46, 44), line=(22, 30, 28), wall=(60, 80, 72), wdark=(28, 40, 36)),
    dict(name='EMBER VAULT', floor=(56, 36, 36), line=(34, 20, 22), wall=(94, 56, 52), wdark=(46, 26, 26)),
    dict(name='FROST CELLAR', floor=(36, 46, 64), line=(22, 28, 42), wall=(68, 86, 116), wdark=(32, 40, 58)),
    dict(name='THE ABYSS', floor=(30, 22, 40), line=(16, 10, 24), wall=(58, 40, 80), wdark=(24, 16, 36)),
]

# ─────────── 함정 ───────────
SPIKE_TIME = 1.2                 # 바닥 가시가 올라와 있는(내려가 있는) 시간 (초)

# ─────────── 원근 시점 ───────────
PERSPECTIVE = True               # True면 비스듬히 내려다보는 원근 시점, False면 바로 위에서 보는 평면 화면
VIEW_TILT = 60                   # 내려다보는 각도 (도). 90이면 바로 위에서
VIEW_DIST = 12.0                 # 카메라와 주인공 사이 거리 (타일). 작을수록 가까이 확대
VIEW_FOV = 540.0                 # 화면 확대 정도 (주인공 근처 타일 한 칸 ≈ VIEW_FOV / VIEW_DIST px)
VIEW_WALL_H = 2.0                # 맵 안쪽 벽 높이 (타일). 가장자리 담은 camera.PARAPET


# ─────────── 적 ───────────
ENEMY_DEF = {                    # row: enemies.png 줄, walk/chase: 배회/추격 속도(km/h), r: 충돌 반지름
    'blob': dict(row=0, hp=1, walk=3.1, chase=5.3, r=10),
    'thief': dict(row=2, hp=2, walk=3.8, chase=6.6, r=11),
    'brute': dict(row=3, hp=3, walk=2.0, chase=3.5, r=14, armor=True),
    'hopper': dict(row=1, hp=1, walk=2.8, chase=4.2, r=10, hop=True),
    'boss': dict(row=4, hp=5, walk=1.6, chase=3.0, r=15, armor=True, boss=True),
}
ENEMY_SPACE = 1.6                # 적끼리 이만큼(몸 반지름 합의 배수) 떨어져 있으려 함 (크면 더 넓게 퍼짐)
DETECT_BASE = 95                 # 적이 알아채는 기본 거리 (px). 여기에 내 빛 반경의 절반을 더함
CLOSE_DETECT = 52                # 이 거리 안이면 벽과 상관없이 무조건 알아챔
LOSE_TIME = 2.5                  # 놓친 뒤 이 시간이 지나면 포기 (초)
KILL_LIGHT = 1                   # 적을 처치하면 차는 빛
THIEF_STEAL = 3                  # 빛 도둑이 훔치는 빛
THIEF_SLOW = 0.65                # 빛을 들고 달아날 때 속도 배율
THIEF_LIGHT = 40                 # 훔친 빛을 든 빛 도둑 주변이 밝은 반경 (px)
EXPOSE_TIME = 5.0                # 빛 구슬에 맞은 큰 그림자의 갑옷이 벗겨지는 시간 (초)
SLAM_RANGE = 70                  # 이 거리 안이면 내려찍기 준비 (px)
SLAM_RADIUS = 88                 # 내려찍기 범위 (px)
SLAM_WINDUP = 0.75               # 빨간 원을 보여 주는 시간 (초)
SLAM_RECOVER = 0.9               # 내려찍은 뒤 멈춰 있는 시간 (초)
SLAM_CD = 2.2                    # 다음 내려찍기까지 (초)
SLAM_DMG = 2                     # 내려찍기 피해 (하트)
BRUTE_SHRINK = 0.12              # 큰 그림자가 한 번 베일 때마다 작아지는 비율
SPAWN_DIST = 260                 # 증원된 적이 나타나는 곳: 주인공에게서 이만큼 이상 떨어진 바닥 (px, 시야 밖)
HOP_DIST = 100                   # 튀는 그림자: 한 번에 뛰는 최대 거리 (px)
HOP_WINDUP = 0.18                # 웅크리는 시간 (초)
HOP_TIME = 0.42                  # 공중에 떠 있는 시간 (초)
HOP_H = 30                       # 가장 높이 떴을 때 높이 (px)
HOP_CD = 0.3                     # 내려앉은 뒤 멈춰 있는 시간 (초): 웅크림과 이때가 벨 기회
BOSS_EXPOSE_TIME = 3.0           # 보스: 빛 구슬에 맞으면 벨 수 있는 시간 (초)
BOSS_BRUTE_SHRINK = 0.08         # 보스가 한 번 베일 때마다 작아지는 비율 (다 베이면 큰 그림자 크기쯤)
BOSS_SLAM_RANGE = 100            # 보스: 이 거리 안이면 내려찍기 준비 (px)
BOSS_SLAM_RADIUS = 120           # 보스 내려찍기 범위 (px)
BOSS_SLAM_WINDUP = 0.9           # 보스: 빨간 원을 보여 주는 시간 (초)
BOSS_SLAM_RECOVER = 1.0          # 보스: 내려찍은 뒤 멈춰 있는 시간 (초)
BOSS_SLAM_CD = 2.6               # 보스: 다음 내려찍기까지 (초, 체력 절반 이하면 0.6배)
BOSS_SLAM_DMG = 2                # 보스 내려찍기 피해 (하트)
BOSS_SUMMON_CD = 9.0             # 보스: 그림자를 불러내는 주기 (초, 체력 절반 이하면 0.6배)
BOSS_SUMMON = (2, 3)             # 한 번에 불러내는 그림자 수 (최소, 최대)
BOSS_SUMMON_DELAY = 0.9          # 보스: 불러내는 소리가 난 뒤 그림자가 나타나기까지 (초). 그동안 나타날 자리에 보랏빛 기운
BOSS_CAP = 8                     # 보스층에 살아 있는 적이 이만큼이면 더 불러내지 않음
BOSS_DARK_CD = 14.0              # 보스 어둠 공격 주기 (초, 체력 절반 이하면 0.7배)
BOSS_DARK_WINDUP = 0.8           # 보스가 멈춰서 어둠을 모으는 시간 (초): 이때 피하거나 멀어질 기회
BOSS_DARK_TIME = 4.0             # 어둠이 퍼진 뒤 시야가 줄어드는 시간 (초)
BOSS_DARK_SIGHT = 40             # 어둠 속 시야 (px)
BOSS_SHOT_N = 8                  # 어둠 탄: 한 번에 사방으로 쏘는 수
BOSS_SHOT_GAP = 1.2              # 어둠 탄: 첫 번째와 두 번째 사이 (초, 두 번째는 사이사이로)
BOSS_SHOT_SPEED = 150            # 어둠 탄 속도 (px/s)
BOSS_SHOT_R = 8                  # 어둠 탄 크기 (px, 맞는 판정)
BOSS_SHOT_LIFE = 3.0             # 어둠 탄이 사라지기까지 (초)
TENSE_RANGE = 200                # 긴장감: 쫓아오는 적이 이 거리 안이면 화면 테두리가 붉어짐 (px)
TENSE_ALPHA = 0.4                # 긴장감: 붉은 테두리 진하기 (0~1)
TENSE_INNER = 0.7                # 긴장감: 화면 가운데에서 이만큼(타원 비율)까지는 투명
TENSE_OUTER = 1.25               # 긴장감: 이만큼부터는 가장 진하게
TENSE_BLINK = 2.0                # 긴장감: 1초에 깜빡이는 횟수
TENSE_LOW = 0.3                  # 긴장감: 깜빡일 때 가장 흐린 진하기 (0~1, 1 이면 안 깜빡임)
STOP_BIG = 0.2                   # 히트스톱: 보스가 큰 그림자로 바뀔 때 (초)
SHAKE_HURT = 4                   # 화면 흔들림 세기 (px): 내가 맞을 때
SHAKE_SLAM = 7                   # 화면 흔들림 세기: 큰 그림자 내려찍기, 큰 그림자가 작아질 때
SHAKE_BIG = 10                   # 화면 흔들림 세기: 보스 내려찍기, 보스 어둠, 보스가 바뀔 때
SHAKE_BOSS = 16                  # 화면 흔들림 세기: 보스가 큰 그림자로 바뀌는 순간
FLASH_TIME = 0.3                 # 보스가 바뀔 때 화면이 하얗게 번쩍하는 시간 (초)