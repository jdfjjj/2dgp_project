import math

from transitions import Machine
from pico2d import SDL_KEYDOWN, SDL_KEYUP, SDL_MOUSEBUTTONDOWN

import game_settings
import game_framework
import level
import effects
import server
import floors
import sheet
import draw_util
import art
from draw_util import img_draw, IMG

Flash_TIME = 0.3                 # 베기 궤적 이펙트 시간 (effects.Flash.TIME 과 같게): 이 동안 부채꼴을 숨김
PIXEL = 44                       # 도트 그림의 주인공 키 (px)
PLAYER_HEIGHT = 66        # 화면에 보일 키 = 도트 2배
IDLE_FPS = 3                     # 대기 동작: 1초에 넘기는 장 수
ROWS = {                         # player.png 줄 번호: (바라보는 쪽, 동작)
    ('side', 'idle'): 0, ('side', 'walk'): 1, ('side', 'attack'): 2, ('side', 'hurt'): 3,
    ('back', 'idle'): 4, ('back', 'walk'): 5, ('back', 'attack'): 4,
    ('front', 'idle'): 6, ('front', 'walk'): 7, ('front', 'attack'): 6,
}


def walk_frames_per_second():
    """16강: 1초에 넘길 걷기 그림 장 수 = 속도(m/s) / 한 걸음 주기 길이(m) × 한 주기 장 수"""
    speed_mps = server.ST['speed'] / game_settings.PIXEL_PER_METER
    return speed_mps / game_settings.STRIDE_LENGTH_M * game_settings.WALK_FRAMES_PER_STRIDE


class Idle:
    """서 있기: 대기 동작, 이동키를 누르면 RUN으로"""

    def enter(self, p):
        p.frame = 0.0

    def exit(self, p):
        pass

    def do(self, p):
        p.frame = (p.frame + IDLE_FPS * game_framework.frame_time) % 4
        if p.input_dir() != (0, 0):
            p.move_start()

    def draw(self, p):
        p.draw_frame('idle', int(p.frame))


class Run:
    """걷기: 이동하면서 걷기 동작, 이동키를 다 떼면 IDLE로"""

    def enter(self, p):
        p.frame = 0.0

    def exit(self, p):
        pass

    def do(self, p):
        if p.input_dir() == (0, 0):
            p.move_stop()
            return
        p.frame = (p.frame + walk_frames_per_second() * game_framework.frame_time) % 4
        p.walk()

    def draw(self, p):
        p.draw_frame('walk', int(p.frame))


class Attack:
    """공격: 잠깐 공격 자세를 보여 주고 IDLE로 (공격하면서도 움직일 수 있음)"""

    def enter(self, p):
        p.pose_t = game_settings.ATTACK_TIME
        p.atk_cd = server.ST['slash_cd']
        server.player_attack()
        if server.boss_st('combo'):                      # 연속 공격: 조금 뒤 한 번 더 공격
            p.combo_t = game_settings.COMBO_DELAY

    def exit(self, p):
        pass

    def do(self, p):
        p.pose_t -= game_framework.frame_time
        if p.input_dir() != (0, 0):
            p.walk()
        if p.pose_t <= 0:
            p.time_out()

    def draw(self, p):
        p.draw_frame('attack', 0)


class Throw:
    """빛 던지기: 잠깐 던지는 자세를 보여 주고 IDLE로 (던지면서도 움직일 수 있음)"""

    def enter(self, p):
        p.pose_t = game_settings.THROW_TIME
        p.throw_cd = server.ST['throw_cd']
        server.player_throw()

    def exit(self, p):
        pass

    def do(self, p):
        p.pose_t -= game_framework.frame_time
        if p.input_dir() != (0, 0):
            p.walk()
        if p.pose_t <= 0:
            p.time_out()

    def draw(self, p):
        p.draw_frame('attack', 0)


class Player:
    image = None                 # 12강: 그림은 클래스 변수로 한 번만 불러와서 같이 씀

    def __init__(self, x, y):
        if Player.image is None:
            Player.image = sheet.load('player.png', 4, 8, pixel=PIXEL,
                                      groups=((0, 1, 2, 3), (4, 5), (6, 7)))   # 옆, 뒤, 앞모습 묶음
        self.x, self.y = x, y
        self.r = 12              # 충돌 반지름
        self.face = 1            # 옆모습일 때 1: 오른쪽, -1: 왼쪽
        self.view = 'side'       # side: 옆모습, back: 뒷모습(위를 봄), front: 앞모습(아래를 봄)
        self.fx, self.fy = 1.0, 0.0   # 바라보는 방향 = 공격 방향
        self.frame = 0.0
        self.clock = 0.0
        self.atk_cd = 0.0        # 다음 공격까지 남은 시간
        self.combo_t = 0.0       # 연속 공격: 두 번째 공격까지 남은 시간
        self.throw_cd = 0.0  # 다음 던지기까지 남은 시간
        self.pose_t = 0.0        # 공격 자세 남은 시간
        boss = floors.is_boss(server.floor)        # 특별 강화(하트, 방어막)는 보스층에서만 더해짐
        self.max_hearts = int(server.ST['max_hearts']) if boss else game_settings.MAX_HEARTS
        self.hearts = self.max_hearts
        self.shield = int(server.ST['shield']) if boss else 0   # 공격을 막아 줄 방어막 수
        self.invuln = 0.0        # 무적 남은 시간
        self.hurt_t = 0.0        # 피격 그림 남은 시간
        self.kx = self.ky = 0.0  # 맞고 밀려나는 속도
        self.held = set()        # 지금 누르고 있는 이동키

        # 13강 상태 머신: 언제 어떤 상태로 바뀌는지는 transitions가, 상태마다 할 일은 상태 클래스가
        self.states = {'IDLE': Idle(), 'RUN': Run(), 'ATTACK': Attack(), 'THROW': Throw()}
        self.machine = Machine(model=self, states=list(self.states), initial='IDLE',
                               auto_transitions=False, ignore_invalid_triggers=True,
                               before_state_change='_exit_state', after_state_change='_enter_state')
        self.machine.add_transition('move_start', 'IDLE', 'RUN')
        self.machine.add_transition('move_stop', 'RUN', 'IDLE')
        self.machine.add_transition('attack', ['IDLE', 'RUN'], 'ATTACK', conditions='can_attack')
        self.machine.add_transition('throw', ['IDLE', 'RUN'], 'THROW', conditions='can_throw')
        self.machine.add_transition('time_out', ['ATTACK', 'THROW'], 'IDLE')
        self.states[self.state].enter(self)

    def _exit_state(self):
        self.states[self.state].exit(self)

    def _enter_state(self):
        self.states[self.state].enter(self)

    def can_attack(self):
        return self.atk_cd <= 0

    def can_throw(self):
        if self.throw_cd > 0:
            return False
        if server.light_t < server.ST['throw_cost']:
            effects.text(self.x, self.y + 60, '빛 부족', 'g')
            return False
        return True

    def handle_event(self, e):
        if self.hearts <= 0 or server.ascend_t > 0:    # 쓰러지거나 계단을 올라가는 중엔 입력을 받지 않음
            return
        if e.type == SDL_KEYDOWN and e.key in game_settings.KEY_MOVE:
            self.held.add(e.key)
        elif e.type == SDL_KEYUP:
            self.held.discard(e.key)
        elif e.type == SDL_MOUSEBUTTONDOWN and e.button == game_settings.MOUSE_LEFT:
            self.update_aim()                      # 누른 순간 바라보는 방향으로 공격
            self.attack()
        elif e.type == SDL_KEYDOWN and e.key in game_settings.KEY_THROW:
            self.update_aim()                      # 누른 순간 바라보는 방향으로 던짐
            self.throw()

    def input_dir(self):
        held = self.held
        mx = int(any(k in held for k in game_settings.KEY_RIGHT)) - int(any(k in held for k in game_settings.KEY_LEFT))
        my = int(any(k in held for k in game_settings.KEY_UP)) - int(any(k in held for k in game_settings.KEY_DOWN))
        return mx, my

    def update_aim(self):
        """걷는 방향을 바라봄 (멈추면 마지막으로 걷던 방향 그대로)"""
        mx, my = self.input_dir()
        if not (mx or my):
            return
        ln = math.hypot(mx, my)
        self.fx, self.fy = mx / ln, my / ln
        if mx:
            self.face = 1 if mx > 0 else -1
        self.view = 'back' if self.fy > 0.75 else ('front' if self.fy < -0.75 else 'side')

    def walk(self):
        mx, my = self.input_dir()
        ln = math.hypot(mx, my)                    # 대각선도 같은 속도로
        d = server.ST['speed'] * game_framework.frame_time     # 이동 속도 강화가 반영됨
        level.move(self, mx / ln * d, my / ln * d)

    def feet(self):
        return self.y - self.r

    def hand(self):
        """손에 든 빛의 위치 (바라보는 쪽에 따라 다름)"""
        f = self.feet()
        if self.view == 'back':
            return self.x + 7, f + 25
        if self.view == 'front':
            return self.x + 11, f + 16
        return self.x + self.face * 12, f + 17

    def update(self):
        dt = game_framework.frame_time
        self.clock += dt
        self.atk_cd = max(0.0, self.atk_cd - dt)
        self.throw_cd = max(0.0, self.throw_cd - dt)
        self.invuln = max(0.0, self.invuln - dt)
        self.hurt_t = max(0.0, self.hurt_t - dt)
        if self.kx or self.ky:                     # 맞고 밀려나는 중
            level.move(self, self.kx * dt, self.ky * dt)
            decay = math.exp(-8 * dt)
            self.kx *= decay
            self.ky *= decay
            if abs(self.kx) + abs(self.ky) < 5:
                self.kx = self.ky = 0.0
        if self.hearts <= 0:                       # 쓰러지면 움직이지 않음
            return
        if server.ascend_t > 0:                    # 계단을 올라가는 중엔 움직이지 않음 (server.check_exit 가 옮김)
            return
        self.update_aim()
        if self.combo_t > 0:
            self.combo_t -= dt
            if self.combo_t <= 0:
                server.player_attack()
        self.states[self.state].do(self)

    def draw(self):
        if server.ascend_t > 0 or server.cleared:  # 계단을 올라가는 중엔 어둠 위에서 draw_ascend 로 그림 (다 올라가면 안 그림)
            return
        if self.invuln > 0 and self.hearts > 0 and int(self.invuln * 14) % 2 == 0:
            return                                 # 무적 시간엔 깜빡임
        img_draw('shadow', self.x, self.feet() + 2, 34, 9, 0.9)
        if self.shield > 0:                        # 방어막: 몸 뒤로 보랏빛 막이 숨쉬듯 은은하게
            img_draw('glow_l', self.x, self.feet() + 30, 88, 96, 0.45 + 0.1 * math.sin(self.clock * 4))
        if self.hurt_t > 0 and self.view == 'side':
            self.draw_frame('hurt', 0)             # 맞은 순간엔 피격 그림
        else:
            self.states[self.state].draw(self)

    def draw_frame(self, kind, col):
        row = ROWS[(self.view, kind)]
        flip = 'h' if self.view == 'side' and self.face < 0 else ''
        Player.image.draw(col, row, self.x, self.feet(), PLAYER_HEIGHT, flip)

    def draw_ascend(self):
        """출구 계단을 올라가는 모습 (어둠 위에서 부름): 뒷모습으로 걸어 올라가다 꼭대기 어둠 속에서 흐려짐"""
        k = server.ascend_progress()
        t = 1 - server.ascend_t / game_settings.ASCEND_TIME
        alpha = 1.0 if t < 0.7 else max(0.0, (1 - t) / 0.3)
        draw_util.LIFT = k * game_settings.EXIT_STAIR_H * game_settings.TILE
        Player.image.draw(int(t * 10) % 4, ROWS[('back', 'walk')], self.x, self.feet(), PLAYER_HEIGHT, alpha=alpha)
        draw_util.LIFT = 0.0

    def draw_aim(self):
        """공격 범위 부채꼴 (어둠 위에 그림): 평소엔 은은하게, 대기 중이면 흐렸다가 차오름.
        AI 베기 궤적이 나오는 동안은 숨겨서 이펙트와 겹치지 않게"""
        st = server.ST
        if art.ok and self.atk_cd > 0 and st['slash_cd'] - self.atk_cd < Flash_TIME:   # 공격 직후에만 숨김
            return
        name = 'fan%d' % int(round(st['arc']))
        if name not in IMG:
            name = 'fan110'
        ang = math.atan2(self.fy, self.fx)
        size = st['reach'] * 2
        if self.atk_cd <= 0:
            img_draw(name, self.x, self.y, size, size, 0.22 + 0.05 * math.sin(self.clock * 6), ang)
        else:
            k = 1 - self.atk_cd / max(st['slash_cd'], 0.01)
            img_draw(name, self.x, self.y, size, size, 0.08, ang)
            img_draw(name, self.x, self.y, size * k, size * k, 0.18, ang)
