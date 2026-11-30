"""AI로 만든 그림(images 폴더)을 게임에 맞게 손질해서 불러옴.
- 2 × 2 칸으로 나누고, 분홍 배경(#FF00FF)을 지우고, 도트 크기로 줄임
- 손질한 그림은 escape_assets 에 저장해 두고 다음부터는 바로 불러옴 (원본이 바뀌면 다시 만듦)
- 그림 파일이 하나라도 없으면 ok = False 로 두고, 코드로 그린 예전 그림을 그대로 씀"""
import os

import sdl2
from pico2d import load_image

import game_settings
import resources
import sheet
import draw_util

ART_VER = 8                      # 손질 방식이 바뀌면 숫자를 올려서 다시 만듦
TILE_PX = 64                     # 줄인 타일 그림 한 칸 크기 (px)
TILE_INSET = 8                   # 타일 그림을 자를 때 칸 가장자리에서 버릴 두께 (원본 px): 칸 사이 구분선이 바닥·벽에 줄로 남지 않게
FLOOR_PX = 64                    # 바닥 그림 한 칸 크기 (게임 타일 2 × 2 를 덮음). 작을수록 무늬가 굵고 덜 어지러움
PROP_PX = 64                     # 소품 그림 높이 (px)
PARTS = {                        # 이름: (원본 파일, 가로 칸, 세로 칸, 크기, 종류)
    'a_floor0': ('tiles_floor.png', 0, 0, FLOOR_PX, 'tile'),    # tile: 꽉 찬 타일
    'a_floor1': ('tiles_floor.png', 1, 0, FLOOR_PX, 'tile'),
    'a_floor2': ('tiles_floor.png', 0, 1, FLOOR_PX, 'tile'),
    'a_floor3': ('tiles_floor.png', 1, 1, FLOOR_PX, 'tile'),
    'a_wtop0': ('tiles_wall.png', 0, 0, TILE_PX, 'tile'),       # 벽 윗면 2종
    'a_wtop1': ('tiles_wall.png', 1, 0, TILE_PX, 'tile'),
    'a_wfront0': ('tiles_wall.png', 0, 1, TILE_PX, 'tile'),     # 벽 앞면 2종
    'a_wfront1': ('tiles_wall.png', 1, 1, TILE_PX, 'tile'),
    'a_spikewall': ('tiles_trap.png', 1, 1, TILE_PX, 'tile'),   # 가시벽
    'a_pit': ('tiles_trap2.png', 0, 0, TILE_PX, 'tile'),        # 구덩이 밑바닥
    'a_pitrim': ('tiles_trap2.png', 1, 0, TILE_PX, 'tile'),     # 구덩이 안쪽 벽
    'a_spikes': ('tiles_trap2.png', 0, 1, TILE_PX, 'prop'),     # 올라온 바닥 가시 (가시만 잘라 냄)
    'a_holes': ('tiles_trap2.png', 1, 1, TILE_PX, 'prop'),      # 가시 구멍 (구멍만 잘라서 칸에 꽉 차게)
    'a_barrel': ('props.png', 0, 0, PROP_PX, 'prop'),           # prop: 배경을 지우고 그림만 잘라 냄
    'a_skull': ('props.png', 1, 0, PROP_PX, 'prop'),
    'a_pillar': ('props.png', 0, 1, PROP_PX, 'prop'),
    'a_candle': ('props.png', 1, 1, PROP_PX, 'prop'),
}
FX_FILE = 'effects.png'          # 4 × 4 이펙트 (검은 배경, 빛을 더하는 방식으로 그림)
FX2_FILE = 'effects2.png'        # 4 × 4 이펙트 2 (내려찍기 충격파, 빛 조각 반짝임, 적 나타남, 금빛 노출). 없으면 안 씀
STAIR_FILE = 'tiles_stairs.png'  # 출구 계단 4장 (왼위 위쪽 잠김, 오위 위쪽 열림, 왼아래 옆쪽 잠김, 오아래 옆쪽 열림), 분홍 배경
STAIR_PX = (160, 220)             # 줄인 출구 계단 그림 너비 (위쪽, 옆쪽) (px)
STAIR_TONE_FROM = ('a_floor0', 'a_wfront0')   # 출구 계단을 이 그림들(바닥, 벽 앞면)의 평균 색으로 다시 물들임 (빈 () 면 원래 색)
STAIR_TONE_MIX = 0.85                        # 얼마나 물들일지 (1 = 바닥·벽과 같은 색, 0 = 원래 그림 색). 바꾸면 알아서 다시 만듦
stairs_ok = False                # 출구 계단 그림을 불러왔는지
SPIKE_FILE = 'tiles_spike.png'   # 바닥 가시 4장 (왼위 들어감 → 오위 → 왼아래 → 오아래 다 솟음), 흰 배경
SPIKE_PX = 96                    # 줄인 바닥 가시 그림 너비 (px)
spike_ok = False                 # 바닥 가시 그림을 불러왔는지 (없으면 도형 가시)
CARD_FILE = 'cards.png'          # 강화 카드 테두리 (왼위 보통, 오위 고름, 왼아래 특별, 오아래 안 씀), 분홍 배경
CARD_PX = 230                    # 줄인 카드 테두리 그림 너비 (px). 화면에는 키우지 않고 그대로 그림
card_ok = False                  # 카드 테두리 그림을 불러왔는지 (없으면 네모 카드)
ok = False                       # AI 그림을 다 불러왔는지
fx = None                        # 이펙트 그림
fx2 = None                       # 이펙트 그림 2 (없으면 None)


def _is_key(r, g, b, a):
    """지울 배경인지: 거의 투명하거나 분홍(#FF00FF 근처)"""
    return a <= 40 or (r > 150 and b > 150 and g < 120 and r - g > 70 and b - g > 70)


def _bbox(w, px, x0, y0, cw, ch):
    """칸 안에서 배경이 아닌 점들을 감싸는 사각형 (그림만 잘라 내기용)"""
    left, top, right, bottom = cw, ch, -1, -1
    for y in range(0, ch, 2):
        row = (y0 + y) * w
        for x in range(0, cw, 2):
            i = (row + x0 + x) * 4
            if not _is_key(px[i], px[i + 1], px[i + 2], px[i + 3]):
                left, right = min(left, x), max(right, x)
                top, bottom = min(top, y), max(bottom, y)
    if right < 0:
        return x0, y0, cw, ch
    return x0 + left, y0 + top, min(cw - left, right - left + 2), min(ch - top, bottom - top + 2)


def _shrink(w, px, x0, y0, cw, ch, ow, oh, key):
    """원본의 (x0, y0, cw, ch) 영역을 ow × oh 로 줄임: 칸마다 3 × 3 점의 평균 색.
    key=True 면 배경 점은 빼고 평균, 절반 넘게 배경인 칸은 투명"""
    out = bytearray(ow * oh * 4)
    for ty in range(oh):
        for tx in range(ow):
            rs = gs = bs = n = 0
            for sy in (0.2, 0.5, 0.8):
                yy = y0 + min(ch - 1, int((ty + sy) * ch / oh))
                for sx in (0.2, 0.5, 0.8):
                    xx = x0 + min(cw - 1, int((tx + sx) * cw / ow))
                    i = (yy * w + xx) * 4
                    r, g, b, a = px[i], px[i + 1], px[i + 2], px[i + 3]
                    if key and _is_key(r, g, b, a):
                        continue
                    rs, gs, bs, n = rs + r, gs + g, bs + b, n + 1
            if n == 0 or (key and n < 5):
                continue
            o = (ty * ow + tx) * 4
            out[o:o + 4] = bytes((rs // n, gs // n, bs // n, 255))
    return out


def _make(name, src_file, col, row, size, kind):
    """그림 한 조각을 손질해서 escape_assets 에 저장하고 경로를 돌려줌 (이미 최신이면 그대로)"""
    src = os.path.join(sheet.IMG_DIR, src_file)
    dst = os.path.join(game_settings.GEN_DIR, '%s_v%d.png' % (name, ART_VER))
    if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
        return dst
    got = sheet._surface_bytes(src)
    if not got:
        return None
    print('AI 그림 손질하는 중... %s (처음 한 번만)' % name)
    w, h, px = got
    cw, ch = w // 2, h // 2
    x0, y0 = col * cw, row * ch
    if kind == 'prop':
        x0, y0, cw, ch = _bbox(w, px, x0, y0, cw, ch)
        ow, oh = max(1, round(size * cw / ch)), size
    else:
        x0, y0, cw, ch = x0 + TILE_INSET, y0 + TILE_INSET, cw - 2 * TILE_INSET, ch - 2 * TILE_INSET   # 칸 사이 구분선·가장자리 어두운 줄은 빼고
        ow = oh = size
    out = _shrink(w, px, x0, y0, cw, ch, ow, oh, kind != 'tile')
    resources.write_png(dst, ow, oh, lambda x, y: out[(y * ow + x) * 4:(y * ow + x) * 4 + 4])
    return dst


EDGE_SKIP = 6                    # 칸 가장자리에서 무시할 두께 (px): 칸 사이 구분선이 그림으로 잡히지 않게
FRINGE_PASS = 2                  # 분홍 배경을 지운 뒤, 배경 바로 옆에 남은 자홍빛 점을 몇 겹 더 지울지


def _is_bg(r, g, b, a):
    """배경인지: 거의 투명하거나, 분홍(#FF00FF 근처)이거나, 거의 흰색"""
    return a <= 40 or min(r, g, b) > 225 or (r > 150 and b > 150 and g < 120 and r - g > 70 and b - g > 70)


def _is_fringe(r, g, b):
    """분홍 배경과 그림 사이에 섞여 남은 자홍빛 가장자리인지 (보라·금색 테두리는 초록이 높아서 아님)"""
    return r > 80 and b > 80 and g < 100 and r - g > 40 and b - g > 40


def _defringe(w, px, x0, y0, cw, ch, bg, passes=FRINGE_PASS):
    """배경 바로 옆의 자홍빛 점을 배경으로 바꿈 (passes 번 반복: 바깥부터 한 겹씩). 배경 표시(bg)를 고쳐서 돌려줌"""
    for _ in range(passes):
        edge = []
        for y in range(1, ch - 1):
            row = y * cw
            for x in range(1, cw - 1):
                k = row + x
                if bg[k] or not (bg[k - 1] or bg[k + 1] or bg[k - cw] or bg[k + cw]):
                    continue
                i = ((y0 + y) * w + x0 + x) * 4
                if _is_fringe(px[i], px[i + 1], px[i + 2]):
                    edge.append(k)
        for k in edge:
            bg[k] = 1
    return bg


def _flood(w, px, x0, y0, cw, ch):
    """칸 가장자리에서 이어진 배경만 찾음 (가시 안쪽의 흰 반짝임은 배경이 아님). 배경이면 1.
    칸 가장자리 EDGE_SKIP 픽셀(칸 사이 구분선)은 무조건 배경으로 봄"""
    bg = bytearray(cw * ch)
    m = EDGE_SKIP
    for y in range(ch):
        for x in range(cw):
            if x < m or y < m or x >= cw - m or y >= ch - m:
                bg[y * cw + x] = 1
    stack = [(x, m) for x in range(m, cw - m)] + [(x, ch - m - 1) for x in range(m, cw - m)]
    stack += [(m, y) for y in range(m, ch - m)] + [(cw - m - 1, y) for y in range(m, ch - m)]
    while stack:
        x, y = stack.pop()
        k = y * cw + x
        if bg[k]:
            continue
        i = ((y0 + y) * w + x0 + x) * 4
        if not _is_bg(px[i], px[i + 1], px[i + 2], px[i + 3]):
            continue
        bg[k] = 1
        if x > 0:
            stack.append((x - 1, y))
        if x < cw - 1:
            stack.append((x + 1, y))
        if y > 0:
            stack.append((x, y - 1))
        if y < ch - 1:
            stack.append((x, y + 1))
    return bg


def _make_frames():
    """바닥 가시 4장을 손질: 흰 배경 지우기, 4장 모두 같은 영역으로 잘라서(판이 같은 자리에 오게) 줄이기"""
    src = os.path.join(sheet.IMG_DIR, SPIKE_FILE)
    dsts = [os.path.join(game_settings.GEN_DIR, 'a_spike%d_v%d.png' % (i, ART_VER)) for i in range(4)]
    if all(os.path.exists(d) and os.path.getmtime(d) >= os.path.getmtime(src) for d in dsts):
        return dsts
    got = sheet._surface_bytes(src)
    if not got:
        return None
    print('AI 그림 손질하는 중... 바닥 가시 (처음 한 번만)')
    w, h, px = got
    cw, ch = w // 2, h // 2
    cells = [(0, 0), (1, 0), (0, 1), (1, 1)]
    masks = [_flood(w, px, c * cw, r * ch, cw, ch) for c, r in cells]
    left, top, right, bottom = cw, ch, -1, -1                    # 4장을 모두 감싸는 영역
    for bg in masks:
        for y in range(0, ch, 2):
            row = y * cw
            for x in range(0, cw, 2):
                if not bg[row + x]:
                    left, right = min(left, x), max(right, x)
                    top, bottom = min(top, y), max(bottom, y)
    bw, bh = right - left + 1, bottom - top + 1
    ow = SPIKE_PX
    oh = max(1, round(ow * bh / bw))
    for (c, r), bg, dst in zip(cells, masks, dsts):
        x0, y0 = c * cw, r * ch
        out = bytearray(ow * oh * 4)
        for ty in range(oh):
            for tx in range(ow):
                rs = gs = bs = n = 0
                for sy in (0.2, 0.5, 0.8):
                    yy = top + min(bh - 1, int((ty + sy) * bh / oh))
                    for sx in (0.2, 0.5, 0.8):
                        xx = left + min(bw - 1, int((tx + sx) * bw / ow))
                        if bg[yy * cw + xx]:
                            continue
                        i = ((y0 + yy) * w + x0 + xx) * 4
                        rs, gs, bs, n = rs + px[i], gs + px[i + 1], bs + px[i + 2], n + 1
                if n >= 5:
                    o = (ty * ow + tx) * 4
                    out[o:o + 4] = bytes((rs // n, gs // n, bs // n, 255))
        resources.write_png(dst, ow, oh, lambda x, y, out=out: out[(y * ow + x) * 4:(y * ow + x) * 4 + 4])
    return dsts


def _cut_frames(src_file, prefix, groups, tone=None):
    """2×2 그림을 칸별로 손질: 배경 지우기, 묶음마다 같은 영역으로 잘라서 같은 너비로 줄이기.
    groups: [([(가로 칸, 세로 칸), ...], 너비 px), ...] → prefix0, prefix1, ... 순서의 경로 목록"""
    src = os.path.join(sheet.IMG_DIR, src_file)
    count = sum(len(cells) for cells, _ in groups)
    dsts = [os.path.join(game_settings.GEN_DIR, '%s%d_v%d.png' % (prefix, i, ART_VER)) for i in range(count)]
    if all(os.path.exists(d) and os.path.getmtime(d) >= os.path.getmtime(src) for d in dsts):
        return dsts
    got = sheet._surface_bytes(src)
    if not got:
        return None
    print('AI 그림 손질하는 중... %s (처음 한 번만)' % src_file)
    w, h, px = got
    cw, ch = w // 2, h // 2
    i = 0
    for cells, ow in groups:
        masks = [_defringe(w, px, c * cw, r * ch, cw, ch, _flood(w, px, c * cw, r * ch, cw, ch))
                 for c, r in cells]                            # 배경 지우기 + 가장자리 자홍빛 점까지
        left, top, right, bottom = cw, ch, -1, -1              # 묶음 안의 그림을 모두 감싸는 영역
        for bg in masks:
            for y in range(0, ch, 2):
                row = y * cw
                for x in range(0, cw, 2):
                    if not bg[row + x]:
                        left, right = min(left, x), max(right, x)
                        top, bottom = min(top, y), max(bottom, y)
        bw, bh = right - left + 1, bottom - top + 1
        oh = max(1, round(ow * bh / bw))
        for (c, r), bg in zip(cells, masks):
            x0, y0 = c * cw, r * ch
            out = bytearray(ow * oh * 4)
            for ty in range(oh):
                for tx in range(ow):
                    rs = gs = bs = n = 0
                    for sy in (0.2, 0.5, 0.8):
                        yy = top + min(bh - 1, int((ty + sy) * bh / oh))
                        for sx in (0.2, 0.5, 0.8):
                            xx = left + min(bw - 1, int((tx + sx) * bw / ow))
                            if bg[yy * cw + xx]:
                                continue
                            k = ((y0 + yy) * w + x0 + xx) * 4
                            rs, gs, bs, n = rs + px[k], gs + px[k + 1], bs + px[k + 2], n + 1
                    if n >= 5:
                        o = (ty * ow + tx) * 4
                        out[o:o + 4] = bytes((rs // n, gs // n, bs // n, 255))
            if tone:
                _recolor(out, tone)                                # 바닥·벽과 비슷한 색으로
            resources.write_png(dsts[i], ow, oh,
                                lambda x, y, out=out, ow=ow: out[(y * ow + x) * 4:(y * ow + x) * 4 + 4])
            i += 1
    return dsts


def _avg_color(names):
    """손질해 둔 그림들(escape_assets)의 평균 색 (r, g, b). 투명한 점은 뺌. 그림이 없으면 None"""
    rs = gs = bs = n = 0
    for name in names:
        got = sheet._surface_bytes(os.path.join(game_settings.GEN_DIR, '%s_v%d.png' % (name, ART_VER)))
        if not got:
            continue
        px = got[2]
        for i in range(0, len(px), 4):
            if px[i + 3] > 40:
                rs, gs, bs, n = rs + px[i], gs + px[i + 1], bs + px[i + 2], n + 1
    return (rs / n, gs / n, bs / n) if n else None


def _recolor(out, tone):
    """그림(RGBA 바이트)을 tone 색으로 다시 물들임: 그림의 평균 밝기가 tone 색이 되고, 밝고 어두운 차이는 그대로.
    STAIR_TONE_MIX 만큼만 섞음 (출구 계단 돌을 바닥·벽 돌과 비슷한 색으로)"""
    def lum(i):
        return 0.3 * out[i] + 0.59 * out[i + 1] + 0.11 * out[i + 2]
    idx = [i for i in range(0, len(out), 4) if out[i + 3]]
    if not idx:
        return
    avg = max(1.0, sum(lum(i) for i in idx) / len(idx))
    m = STAIR_TONE_MIX
    for i in idx:
        k = lum(i) / avg
        for j in range(3):
            out[i + j] = max(0, min(255, int(out[i + j] * (1 - m) + tone[j] * k * m)))


def load():
    """AI 그림을 손질해서 불러옴 (캔버스를 연 뒤에). 원본이 하나라도 없으면 ok = False.
    바닥 가시(tiles_spike.png), 출구 계단(tiles_stairs.png)은 있으면 따로 불러옴"""
    global ok, fx, fx2, spike_ok, stairs_ok, card_ok
    files = {p[0] for p in PARTS.values()} | {FX_FILE}
    missing = sorted(f for f in files if not os.path.exists(os.path.join(sheet.IMG_DIR, f)))
    if missing:
        print('[art] AI 그림이 없어서 예전 그림을 씁니다:', ', '.join(missing))
        return
    os.makedirs(game_settings.GEN_DIR, exist_ok=True)
    draw_util.set_smooth(False)
    for name, (f, col, row, size, kind) in PARTS.items():
        path = _make(name, f, col, row, size, kind)
        if not path:
            print('[art] 그림 읽기 실패:', f)
            return
        draw_util.IMG[name] = load_image(path)
    if os.path.exists(os.path.join(sheet.IMG_DIR, SPIKE_FILE)):
        spikes = _make_frames()
        if spikes:
            for i, path in enumerate(spikes):
                draw_util.IMG['a_spike%d' % i] = load_image(path)
            spike_ok = True
    if os.path.exists(os.path.join(sheet.IMG_DIR, STAIR_FILE)):
        stairs = _cut_frames(STAIR_FILE, 'a_stair_t%d_' % (round(STAIR_TONE_MIX * 100) if STAIR_TONE_FROM else 0),
                             [([(0, 0)], STAIR_PX[0]), ([(1, 0)], STAIR_PX[0]),
                              ([(0, 1)], STAIR_PX[1]), ([(1, 1)], STAIR_PX[1])],
                             _avg_color(STAIR_TONE_FROM) if STAIR_TONE_FROM else None)   # 네 장 따로 자르고, 바닥·벽과 같은 색으로
        if stairs:
            for i, path in enumerate(stairs):
                draw_util.IMG['a_stair%d' % i] = load_image(path)
            stairs_ok = True
    if os.path.exists(os.path.join(sheet.IMG_DIR, CARD_FILE)):
        cards = _cut_frames(CARD_FILE, 'a_cardw', [([(0, 0)], CARD_PX), ([(1, 0)], CARD_PX), ([(0, 1)], CARD_PX)])   # 카드마다 따로 딱 맞게 자름
        if cards:
            for i, path in enumerate(cards):
                draw_util.IMG['a_cardw%d' % i] = load_image(path)
            card_ok = True
    draw_util.set_smooth(True)                                   # 이펙트는 부드럽게 늘림
    fx = load_image(os.path.join(sheet.IMG_DIR, FX_FILE))
    draw_util.set_smooth(False)
    path2 = os.path.join(sheet.IMG_DIR, FX2_FILE)
    fx2 = load_image(path2) if os.path.exists(path2) else None   # 이펙트 그림 2 는 도트라 계단식으로 키움
    for img in (fx, fx2):
        if img:
            sdl2.SDL_SetTextureBlendMode(img.texture, sdl2.SDL_BLENDMODE_ADD)   # 검은 배경은 사라지고 빛만 더해짐
    ok = True