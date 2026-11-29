"""효과음과 배경음.
- 효과음: 코드로 만든 WAV(escape_assets)를 기본으로 쓰고, sounds 폴더에 같은 이름 파일(.wav, .ogg)이 있으면 그걸 먼저 씀 (예 sounds/atk.wav)
- 배경음: 코드로 만든 곡을 기본으로 쓰고, sounds 폴더에 bgm_이름 파일(.ogg, .mp3, .wav)이 있으면 그걸 먼저 씀 (예 sounds/bgm_title.mp3)
play(이름, 크기) 로 효과음, play_at 은 주인공에게 가까울수록 크게, music(이름) 으로 배경음 (title, play 는 반복, over 는 한 번)"""
import math
import os
import random
import struct
import wave

from pico2d import load_wav, load_music

import game_settings

SND_VER = 26                    # 효과음 만드는 방식이 바뀌면 올려서 다시 만듦
MUSIC_VER = 2                    # 배경음 만드는 방식이 바뀌면 올려서 다시 만듦
RATE = 22050                     # 1초에 점 수
SOUND_DIR = os.path.join(game_settings.BASE_DIR, 'sounds')   # 바꿔 끼울 효과음·배경음 파일 폴더
MASTER = 0.8                     # 효과음 전체 크기
TONE_PITCH = 0.35                # 효과음 음높이 배율 (낮을수록 어둡고 묵직함. 1.0 = 원래 높이)
TONE_SOFT = 0.35                 # 효과음을 부드럽게 거르는 정도 (작을수록 고음이 깎여 어둡고 부드러움, 1.0 = 거르지 않음)
MUSIC_VOL = 0.45                 # 배경음 크기 (0~1)
VOL = {                          # 효과음마다 기본 크기 (0~1)
    'step': 0.25, 'estep': 0.45, 'tstep': 0.4, 'heavy': 0.75, 'atk': 0.6, 'hit': 0.6, 'block': 0.5,
    'throw': 0.5, 'land': 0.45, 'kill': 0.6, 'pick': 0.55, 'key': 0.6, 'keydrop': 1.0, 'gold': 0.55,
    'door': 0.65, 'lock': 0.65, 'hurt': 0.8, 'slam': 0.85, 'alert': 0.45, 'steal': 0.55, 'ui': 0.45,
    'ok': 0.5, 'tick': 0.6, 'go': 0.6, 'intro': 0.6, 'die': 0.7, 'card': 0.9,
    'hop': 0.35, 'hland': 0.4, 'summon': 0.6,
}
SND = {}                         # 효과음 이름 → 불러온 소리
BGM = {}                         # 곡 이름 → 불러온 배경음
_music_now = None                # 지금 틀고 있는 곡 이름


def _tone(dur, f0, f1, shape='sin', noise=0.0, decay=2, g=1.0):
    """음 하나: 높이가 f0 → f1 (Hz)로 바뀌고 점점 작아짐.
    shape: sin(부드러움), tri(레트로 게임기 부드러운 음), pul(레트로 게임기 음: 삑 소리를 부드럽게 다듬음), sq(삑)"""
    rnd = random.Random(int(f0 * 7 + f1))
    out, ph = [], 0.0
    for i in range(int(dur * RATE)):
        t = i / RATE
        ph += (f0 + (f1 - f0) * t / dur) * TONE_PITCH / RATE
        if shape == 'sq':
            v = 1.0 if ph % 1 < 0.5 else -1.0
        elif shape == 'tri':
            v = 4 * abs(ph % 1 - 0.5) - 1
        elif shape == 'pul':
            v = 0.5 * (1.0 if ph % 1 < 0.5 else -1.0) + 0.5 * (4 * abs(ph % 1 - 0.5) - 1)
        else:
            v = math.sin(ph * math.tau)
        v = v * (1 - noise) + rnd.uniform(-1, 1) * noise
        out.append(v * g * min(1.0, t / 0.004) * max(0.0, 1 - t / dur) ** decay)
    return out


def _whoosh(dur, a0, a1, g=1.0):
    """바람·마찰 소리: 걸러진 잡음 (거르는 정도 a0 → a1, 클수록 날카로움). 가운데가 가장 큼"""
    rnd = random.Random(int(dur * 1000 + a0 * 100))
    out, y = [], 0.0
    n = int(dur * RATE)
    for i in range(n):
        k = i / n
        y += (a0 + (a1 - a0) * k) * (rnd.uniform(-1, 1) - y)
        out.append(y * 3 * g * math.sin(math.pi * k) ** 1.5)
    return out


def _ring(dur, parts, decay=6, drop=0.0, g=1.0):
    """때리는 소리의 울림: parts 의 (높이 Hz, 크기)가 함께 울리다 빠르게 사라짐 (TONE_PITCH 를 곱하지 않음).
    drop: 울리는 동안 높이가 내려가는 정도 (0.3 이면 끝에 30% 낮아짐)"""
    out = []
    phs = [0.0] * len(parts)
    for i in range(int(dur * RATE)):
        t = i / RATE
        k = 1 - drop * t / dur
        v = 0.0
        for j, (f, a) in enumerate(parts):
            phs[j] += f * k / RATE
            v += a * math.sin(phs[j] * math.tau)
        out.append(v * g * min(1.0, t / 0.002) * math.exp(-decay * t / dur))
    return out


def _burst(dur, a, decay=6, g=1.0):
    """부딪히는 순간의 짧은 잡음: 바로 커졌다가 빠르게 사라짐 (a 클수록 날카로움)"""
    rnd = random.Random(int(dur * 1000 + a * 100))
    out, y = [], 0.0
    for i in range(int(dur * RATE)):
        t = i / RATE
        y += a * (rnd.uniform(-1, 1) - y)
        out.append(y * 3 * g * min(1.0, t / 0.001) * math.exp(-decay * t / dur))
    return out


def _mix(*parts):
    """여러 소리를 겹침"""
    out = [0.0] * max(len(p) for p in parts)
    for p in parts:
        for i, v in enumerate(p):
            out[i] += v
    return out


def _seq(*parts):
    """여러 소리를 이어 붙임"""
    return [v for p in parts for v in p]


def _gap(sec):
    """쉼 (소리 없음)"""
    return [0.0] * int(sec * RATE)


def _pluck(f, dur=1.0, g=0.5):
    """하프 줄을 튕긴 소리: 맑은 음 + 배음, 튕긴 뒤 빠르게 작아짐"""
    return [g * (math.sin(math.tau * f * t) + 0.5 * math.sin(math.tau * 2 * f * t)
                 + 0.2 * math.sin(math.tau * 3 * f * t)) * min(1.0, t / 0.003) * math.exp(-4 * t / dur)
            for t in (i / RATE for i in range(int(dur * RATE)))]


def _recipes():
    """효과음마다 만드는 방법: 레트로 픽셀 게임 느낌 (귀가 아프지 않게 부드럽게 다듬은 게임기 음 위주)"""
    def notes(ms, dur, shape='pul', g=0.45):
        return _seq(*[_tone(dur, _freq(m), _freq(m), shape, g=g) for m in ms])
    climb = notes((72, 75, 79, 84, 87, 91), 0.06)
    return {
        'step': _mix(_whoosh(0.07, 0.15, 0.05), _tone(0.07, 140, 90, noise=0.3, decay=3)),
        'estep': _tone(0.05, 150, 80, 'tri', noise=0.4, decay=3),                                       # 그림자: 톡톡 (낮게)
        'tstep': _tone(0.03, 1200, 900, 'tri', decay=4, g=0.5),                                         # 빛 도둑: 틱틱 (가볍게)
        'heavy': _mix(_tone(0.2, 90, 40, 'tri', decay=2), _tone(0.15, 60, 40, noise=0.6, decay=3, g=0.6)),   # 큰 그림자: 쿵
        'block': _seq(_tone(0.05, 1800, 1800, 'pul', g=0.5), _tone(0.12, 1400, 1400, 'pul', decay=3, g=0.4)),   # 팅 (튕겨 냄)
        'land': _tone(0.15, 1600, 1200, 'tri', decay=3, g=0.5),                                        # 팅 (빛 구슬 떨어짐)
        'pick': _seq(notes((84, 87), 0.05), _tone(0.14, _freq(91), _freq(91), 'pul', decay=3, g=0.45)),   # 띠리링 (빛 조각)
        'gold': _seq(_tone(0.06, 1319, 1319, 'tri'), _tone(0.25, 1976, 1976, 'tri', decay=3)),          # 큰 그림자 금빛
        'door': _seq(notes((62, 65, 69, 72, 74, 77, 81, 84, 86), 0.06),
                     _tone(0.5, _freq(86), _freq(86), 'tri', decay=3, g=0.5)),                          # 출구 계단: 띠리리리링~ (스테이지 클리어)
        'slam': _tone(0.4, 120, 40, 'tri', noise=0.6, decay=2),                                        # 쾅 (내려찍기)
        'alert': _seq(_tone(0.05, 988, 988, 'pul', g=0.4), _tone(0.1, 1480, 1480, 'pul', decay=3, g=0.4)),   # 띠링! (알아챔)
        'steal': _tone(0.3, 1400, 300, 'pul', decay=1, g=0.45),                                       # 빛 뺏김: 휘이익 내려감
        'ui': _tone(0.04, 880, 880, 'tri', decay=3, g=0.6),                                            # 버튼 옮김: 톡
        'ok': _seq(_tone(0.05, 880, 880, 'tri', g=0.6), _tone(0.12, 1320, 1320, 'tri', decay=3, g=0.6)),   # 결정: 띵
        'tick': _tone(0.12, 660, 660, 'tri', decay=3, g=0.7),                                         # 3, 2, 1: 똑
        'go': _seq(_tone(0.08, 880, 880, 'pul', g=0.45), _tone(0.3, 1760, 1760, 'pul', decay=2, g=0.45)),   # 시작: 띠-잉
        'intro': _seq(_ring(0.07, [(1568, 1.0), (3136, 0.2)], decay=3),
                      _ring(0.6, [(2093, 1.0), (4186, 0.15), (1046, 0.25)], decay=5)),                 # 새로운 적 등장: 띠리잉~ (종소리)
        'die': _seq(notes((72, 71, 70, 69), 0.12), _tone(0.5, _freq(57), _freq(45), 'tri', decay=2, g=0.6)),   # 쓰러짐: 레트로식으로 떨어짐
        'hurt': _mix(_tone(0.08, 500, 200, noise=0.6, decay=5), _tone(0.12, 430, 230, decay=3, g=0.9),
                     _seq(_gap(0.03), _tone(0.18, 1100, 800, 'sq', decay=3, g=0.15))),                 # 주인공 피격: 퍽! 윽
        'lock': _seq(_tone(0.03, 4000, 4000, 'sq', noise=0.6, decay=6, g=0.4), _gap(0.06),
                     _mix(_tone(0.25, 1500, 1450, 'tri', decay=4, g=0.5), _tone(0.25, 2170, 2100, 'tri', decay=5, g=0.35),
                          _tone(0.2, 3350, 3300, 'tri', decay=6, g=0.2), _tone(0.06, 600, 300, noise=0.7, decay=5, g=0.6))),  # 잠김: 철-컹
        'key': _mix(_seq(_tone(0.06, 3600, 3600, 'tri', decay=5, g=0.3), _gap(0.02),
                         _tone(0.06, 4300, 4300, 'tri', decay=5, g=0.3), _gap(0.02),
                         _tone(0.1, 3900, 3900, 'tri', decay=5, g=0.3)),
                    _seq(_gap(0.12), _tone(0.12, _freq(81), _freq(81), 'sq', decay=2, g=0.25),
                         _tone(0.35, _freq(88), _freq(88), 'sq', decay=2, g=0.25))),                   # 열쇠 획득: 짤그랑 + 딴-딴!
        'hit': _mix(_whoosh(0.05, 0.9, 0.6, 0.5), _tone(0.04, 2000, 1500, noise=0.5, decay=6, g=0.35)),   # 적 맞힘: 서걱
        'kill': _mix(_whoosh(0.07, 0.9, 0.5, 0.6), _tone(0.05, 2400, 1800, noise=0.5, decay=6, g=0.4),
                     _seq(_gap(0.05), _tone(0.35, 1400, 500, 'tri', decay=3, g=0.25))),                 # 적 처치: 서걱 + 스르르 꺼짐
        'keydrop': _mix(_tone(0.08, 630, 290, noise=0.5, decay=4), _tone(0.12, 400, 230, decay=3, g=0.8)),   # 열쇠 떨어짐: 툭
        'card': _mix(_tone(0.4, 200, 700, 'tri', decay=1, g=0.5), _whoosh(0.25, 0.1, 0.4, 0.6)),        # 강화 카드 창: 쓰윽 (바로 크게)
        'throw': _mix(_ring(0.55, [(1320, 1.0), (2640, 0.2), (660, 0.3)], decay=6),
                      _burst(0.015, 0.8, decay=5, g=0.2)),                                          # 빛 던지기: 핑-
        'atk': _mix(_whoosh(0.18, 0.45, 0.12, 0.8), _tone(0.16, 900, 500, 'tri', decay=3, g=0.35)),   # 공격: 후웅
        'hop': _mix(_tone(0.18, 900, 2200, 'tri', decay=2, g=0.5), _burst(0.03, 0.5, decay=5, g=0.4)),   # 튀는 그림자 뛰어오름: 뾰잉
        'hland': _mix(_burst(0.04, 0.5, decay=5, g=0.8),
                      _ring(0.12, [(300, 1.0), (520, 0.4)], decay=7, drop=0.3)),                    # 튀는 그림자 내려앉음: 철퍽
        'summon': _mix(_seq(*[_tone(0.045, _freq(m), _freq(m), 'pul', decay=1, g=0.35) for m in (86, 87) * 6]),
                       _seq(_gap(0.5), _tone(0.35, _freq(86), _freq(74), 'pul', decay=2, g=0.35))),   # 보스가 그림자를 불러냄: 부르르르 뚜웅
    }


def _freq(m):
    """MIDI 음 번호 → 높이 (Hz)"""
    return 440.0 * 2 ** ((m - 69) / 12)


def _add(out, part, at, g=1.0):
    """곡(out)의 at 자리부터 소리를 더함 (끝을 넘으면 처음으로 이어서: 반복할 때 끊기지 않게)"""
    n = len(out)
    for k, v in enumerate(part):
        out[(at + k) % n] += v * g


def _bell(f, dur=1.6, g=0.12):
    """종소리: 맑은 음 + 높은 울림, 천천히 사라짐"""
    return [g * (math.sin(math.tau * f * t) + 0.35 * math.sin(math.tau * f * 2.76 * t)) * math.exp(-3 * t / dur)
            for t in (i / RATE for i in range(int(dur * RATE)))]


def _music(bar, chords, drums, bells):
    """화음이 천천히 바뀌는 반복 곡: 낮은 베이스 + 살짝 어긋난 두 소리를 겹친 합창 같은 화음,
    마디마다 큰북(drums), 화음을 따라 울리는 종(bells), 메아리. 끝과 처음이 자연스럽게 이어짐"""
    T = 2048
    tab = [math.sin(math.tau * i / T) + 0.45 * math.sin(2 * math.tau * i / T)
           + 0.25 * math.sin(3 * math.tau * i / T) + 0.12 * math.sin(4 * math.tau * i / T) for i in range(T)]
    nb = int(bar * RATE)
    total = nb * len(chords)
    out = [0.0] * total
    fade = int(1.2 * RATE)
    for ci, (bass, notes) in enumerate(chords):
        start = ci * nb
        voices = [(bass - 12, 0.32, (1.0,)), (bass, 0.4, (1.0,))] + [(m, 0.22, (0.996, 1.004)) for m in notes]
        for m, g, dets in voices:
            for det in dets:
                step = _freq(m) * det * T / RATE
                ph = (m * 37 + det * 1000) % T
                for i in range(nb + fade):
                    env = i / fade if i < fade else (1.0 if i < nb else 1 - (i - nb) / fade)
                    out[(start + i) % total] += tab[int(ph) % T] * g * env
                    ph += step
        if drums:
            boom = _tone(1.2, _freq(bass - 12), _freq(bass - 12) * 0.6, decay=3, g=0.9)
            _add(out, boom, start)
            _add(out, boom, start + nb // 2, 0.45)
        if bells:
            for k in range(4):
                _add(out, _bell(_freq(notes[k % len(notes)] + 12)), start + int(k * nb / 4))
    d = int(0.33 * RATE)
    for _ in range(2):
        for i in range(total):
            out[i] += out[(i - d) % total] * 0.25
    return out


def _brass(m, dur, g=1.0):
    """금관 같은 소리: 삑 소리(sq) + 한 옥타브 아래 + 살짝 어긋난 소리를 겹침"""
    f = _freq(m)
    return _mix(_tone(dur, f, f, 'pul', decay=1, g=g * 0.3), _tone(dur, f / 2, f / 2, 'tri', decay=1, g=g * 0.6),
                _tone(dur, f * 1.004, f * 1.004, 'tri', decay=1, g=g * 0.4))


def _over():
    """게임 오버: 따-따-따-딴. 반음씩 내려가는 짧은 세 음 + 낮고 어두운 마지막 화음이 길게, 큰북과 낮은 종"""
    out = [0.0] * int(3.4 * RATE)
    t = 0.0
    for m in (70, 69, 68):                                   # 따 따 따
        _add(out, _brass(m, 0.2), int(t * RATE))
        t += 0.24
    t += 0.08
    at = int(t * RATE)                                       # 딴 ~ (D 단조 화음)
    for m, g in ((62, 1.2), (65, 0.7), (57, 0.7)):
        _add(out, _brass(m, 2.4, g), at)
    _add(out, _tone(1.6, _freq(38), _freq(38) * 0.6, decay=3, g=1.3), at)
    _add(out, _bell(_freq(50), 2.5, 0.3), at)
    return out


MUSIC = {                        # 곡 이름: 만드는 방법. 음은 MIDI 번호 (60 = 가운데 도)
    'title': lambda: _music(4.0, [(38, [62, 65, 69]), (34, [62, 65, 70]), (41, [60, 65, 69]), (36, [60, 64, 67])],
                            True, True),
    'play': lambda: _music(5.0, [(38, [62, 65, 69]), (43, [62, 67, 70]), (34, [62, 65, 70]), (33, [61, 64, 69])],
                           False, False),
    'over': _over,
}


def _soften(data):
    """효과음의 날카로운 고음을 깎아서 부드럽고 어둡게 (배경음 분위기와 맞추기)"""
    out, y = [], 0.0
    for v in data:
        y += TONE_SOFT * (v - y)
        out.append(y)
    return out


def _write(path, data):
    """점 목록을 16비트 WAV 파일로 저장 (가장 큰 소리가 0.9가 되게 맞춤)"""
    k = 0.9 / max(0.001, max(abs(v) for v in data))
    frames = b''.join(struct.pack('<h', int(max(-1.0, min(1.0, v * k)) * 32767)) for v in data)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(frames)


def _find(name, exts):
    """sounds 폴더에서 바꿔 끼운 파일 찾기 (없으면 None)"""
    for ext in exts:
        p = os.path.join(SOUND_DIR, name + ext)
        if os.path.exists(p):
            return p
    return None


def load():
    """효과음과 배경음을 불러옴 (캔버스를 연 뒤에). 바꿔 끼운 파일이 없으면 코드로 만든 파일 (처음 한 번만 만듦)"""
    try:
        from sdl2.sdlmixer import Mix_AllocateChannels
        Mix_AllocateChannels(24)                            # 동시에 날 수 있는 소리 수 (기본 8개는 모자람)
    except Exception:
        pass
    os.makedirs(game_settings.GEN_DIR, exist_ok=True)
    recipes = None
    for name in VOL:
        path = _find(name, ('.wav', '.ogg'))
        if path is None:
            path = os.path.join(game_settings.GEN_DIR, 'sfx_%s_v%d.wav' % (name, SND_VER))
            if not os.path.exists(path):
                if recipes is None:
                    print('효과음 만드는 중... (처음 한 번만)')
                    recipes = _recipes()
                _write(path, _soften(recipes[name]))
        try:
            SND[name] = load_wav(path)
        except Exception as ex:
            print('[sounds] 효과음 불러오기 실패:', name, ex)
    p = _find('bgm_boss', ('.ogg', '.mp3', '.wav'))           # 보스 곡은 sounds 폴더에 넣었을 때만 (없으면 게임 곡 그대로)
    if p:
        try:
            BGM['boss'] = load_music(p)
        except Exception as ex:
            print('[sounds] 배경음 불러오기 실패: boss', ex)
    for name, make in MUSIC.items():
        path = _find('bgm_' + name, ('.ogg', '.mp3', '.wav'))
        if path is None:
            path = os.path.join(game_settings.GEN_DIR, 'bgm_%s_v%d.wav' % (name, MUSIC_VER))
            if not os.path.exists(path):
                print('배경음 만드는 중... %s (처음 한 번만, 조금 걸려요)' % name)
                _write(path, make())
        try:
            BGM[name] = load_music(path)
        except Exception as ex:
            print('[sounds] 배경음 불러오기 실패:', name, ex)


def play(name, vol=1.0):
    """효과음 한 번. vol: 0~1 (거리에 따라 줄일 때)"""
    s = SND.get(name)
    if s is None or vol <= 0.01:
        return
    s.set_volume(int(128 * MASTER * VOL.get(name, 1.0) * min(1.0, vol)))
    s.play()


def play_at(name, x, y, reach=300):
    """(x, y)에서 나는 소리: 주인공에게 가까울수록 크게, reach(px) 밖이면 안 들림"""
    import server
    p = server.player
    if p is None:
        return
    d = math.hypot(x - p.x, y - p.y)
    if d < reach:
        play(name, 1 - d / reach)


def music(name, loop=True, fade=0, vol=None):
    """배경음 틀기. loop=True 면 계속 반복, False 면 한 번만 (게임 오버). fade(ms) 동안 서서히 커짐.
    vol: 이 곡만 따로 정할 크기 (0~1, 없으면 MUSIC_VOL). 이미 그 곡을 틀고 있으면 그대로 둠"""
    global _music_now
    if name == _music_now:
        return
    m = BGM.get(name)
    if m is None:
        return
    m.set_volume(int(128 * (MUSIC_VOL if vol is None else vol)))
    try:
        if not fade:
            raise RuntimeError
        from sdl2.sdlmixer import Mix_FadeInMusic
        Mix_FadeInMusic(m.music, -1 if loop else 1, fade)
    except Exception:
        if loop:
            m.repeat_play()
        else:
            m.play()
    _music_now = name


def stop_music(fade=0):
    """배경음 멈춤. fade(ms) 를 주면 그동안 서서히 작아지며 꺼짐 (층 시작 카운트다운), 0이면 바로 (주인공이 쓰러질 때)"""
    global _music_now
    try:
        from sdl2.sdlmixer import Mix_HaltMusic, Mix_FadeOutMusic
        if fade:
            Mix_FadeOutMusic(fade)
        else:
            Mix_HaltMusic()
    except Exception:
        pass
    _music_now = None
