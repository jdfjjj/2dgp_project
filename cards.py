"""강화 카드: 층을 통과하면 3장 중 1장을 고름 (PRD 10). 보스층 직전에는 특별 카드
eff: (능력치 이름, '+' 더하기 또는 '*' 곱하기, 값). 단계(lv)만큼 거듭 적용"""
import random

NORMAL = [
    dict(id='reach', name='사거리', desc=['공격이 더 멀리 닿음'], icon='fan', max=4, eff=[('reach', '+', 18)]),
    dict(id='arc', name='공격 범위', desc=['공격 각도 +30도'], icon='fan', max=4, eff=[('arc', '+', 30)]),
    dict(id='quick', name='공격 속도', desc=['공격 대기시간 -20%'], icon='fan', max=3, eff=[('slash_cd', '*', 0.8)]),
    dict(id='power', name='공격력', desc=['공격 피해 +1'], icon='fan', max=1, eff=[('dmg', '+', 1)]),
    dict(id='tank', name='최대 빛', desc=['최대 빛 +6'], icon='light', max=4, eff=[('light_cap', '+', 6)]),
    dict(id='flare', name='빛 지속시간', desc=['던진 빛 +2초'], icon='light', max=4, eff=[('orb_life', '+', 2)]),
    dict(id='eyes', name='시야', desc=['시야 +20', '적도 빨리 알아챔'], icon='light', max=3, eff=[('sight', '+', 20)]),
    dict(id='boots', name='이동 속도', desc=['이동 속도 +10%'], icon='hero', max=3, eff=[('speed', '*', 1.1)]),
    dict(id='cheap', name='빛 절약', desc=['빛 던지기 비용 -0.4'], icon='light', max=2, eff=[('throw_cost', '+', -0.4)]),
    dict(id='soul', name='처치 보상', desc=['처치할 때 빛 +1'], icon='light', max=3, eff=[('kill_light', '+', 1)]),
]
SPECIAL = [
    dict(id='life', name='', desc=['보스층에서', '하트 +1'], icon='heart', max=3, eff=[('max_hearts', '+', 1)]),
    dict(id='guard', name='', desc=['보스층에서', '공격 1번 막기'], icon='shield', max=2, eff=[('shield', '+', 1)]),
    dict(id='blade', name='', desc=['사거리 +18', '공격 피해 +1'], icon='fan', max=1,
         eff=[('reach', '+', 18), ('dmg', '+', 1)]),
    dict(id='vessel', name='', desc=['최대 빛 +12', '층마다 빛 +4'], icon='light', max=1,
         eff=[('light_cap', '+', 12), ('start_light', '+', 4)]),
    dict(id='swift', name='', desc=['공격·던지기', '대기시간 -25%'], icon='fan', max=1,
         eff=[('slash_cd', '*', 0.75), ('throw_cd', '*', 0.75)]),
    dict(id='hunter', name='', desc=['처치할 때 빛 +2', '던진 빛 +3초'], icon='light', max=1,
         eff=[('kill_light', '+', 2), ('orb_life', '+', 3)]),
]
ALL = NORMAL + SPECIAL


def apply(st, card, lv):
    """카드 하나를 lv 단계만큼 능력치(st)에 적용"""
    for key, op, v in card['eff']:
        st[key] = st[key] + v * lv if op == '+' else st[key] * v ** lv


def pick(up, special):
    """아직 최대 단계가 아닌 카드 중 3장을 고름 (특별 카드를 다 가졌으면 일반 카드에서)"""
    pool = [c for c in (SPECIAL if special else NORMAL) if up.get(c['id'], 0) < c['max']]
    if not pool and special:
        pool = [c for c in NORMAL if up.get(c['id'], 0) < c['max']]
    return random.sample(pool, min(3, len(pool)))
