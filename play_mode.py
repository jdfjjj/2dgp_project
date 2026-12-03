from pico2d import get_events, clear_canvas, update_canvas, SDL_QUIT, SDL_KEYDOWN, SDLK_ESCAPE, SDLK_F1, SDLK_F11

import game_settings
from game_settings import W, H
import game_framework
import game_world
import darkness
import level
import mapgen
import floors
import record
import server
import items
import hud
from player import Player
from enemy import Enemy
from draw_util import box
import effects
import gameover_mode
import ready_mode
import pause_mode
import help_mode
import upgrade_mode
import screen
import tension
import juice


def init():
    server.new_run()                           # 시작 층, 강화, 플레이 시간 초기화
    start_floor()


def start_floor():
    """지금 층(server.floor)을 새로 만듦: 랜덤 맵, 배경 테마, 출구, 적(층마다 늘어남), 빛 조각, 주인공
    (하트와 빛은 층마다 다시 채움). 층마다 달라지는 값은 floors.py"""
    game_world.clear()
    record.reach(server.floor + 1)             # 이 층에 도착: 최고 기록이면 저장
    f = server.floor
    level.build(mapgen.gen_map(f))
    level.theme = floors.theme(f)
    level.place_exit(game_settings.EXIT_MIN_DIST)
    game_world.add_object(level.LevelView(), game_world.LAYER_FLOOR)
    server.reset_floor()
    kinds = floors.enemy_kinds(f)
    for kind, (x, y) in zip(kinds, level.random_spots(len(kinds), level.start, 170)):
        server.enemies.append(Enemy(kind, x, y))
    game_world.add_objects(server.enemies, game_world.LAYER_CHAR)
    if floors.kind(f) == 'chase':                        # 추적층: 큰 그림자 하나가 열쇠를 삼킴
        carrier = next((e for e in server.enemies if e.kind == 'brute'), None)
        if carrier:
            carrier.keyed = True
    server.need = 1 if floors.kind(f) in ('boss', 'chase') else floors.need(len(server.enemies))   # 열쇠에 필요한 처치 수 (보스층·추적층은 정해진 적)
    server.spawn_cap = len(server.enemies)               # 증원은 이 수까지
    for x, y in level.random_spots(floors.shards(f), level.start, 150):
        server.pickups.append(items.Pickup(x, y))
    game_world.add_objects(server.pickups, game_world.LAYER_ITEM)
    server.player = Player(*level.start)
    game_world.add_object(server.player, game_world.LAYER_CHAR)
    game_world.add_object(darkness.Darkness(), game_world.LAYER_DARK)
    game_framework.push_mode(ready_mode)       # 층 시작 화면 (카운트다운 동안 게임은 멈춤)


def spawn_more(dt):
    """적 증원: 주기마다, 살아 있는 적이 층 시작 때보다 적으면 주인공에게서 먼 어두운 바닥에 그림자 한 마리"""
    p = server.player
    if p.hearts <= 0 or server.ascend_t > 0 or server.cleared or floors.is_boss(server.floor):   # 보스층은 증원 없음
        return
    server.spawn_t -= dt
    if server.spawn_t > 0:
        return
    server.spawn_t = floors.spawn_every(server.floor)
    if len(server.enemies) >= server.spawn_cap:
        return
    for x, y in level.random_spots(1, (p.x, p.y), game_settings.SPAWN_DIST):
        e = Enemy('blob', x, y)
        server.enemies.append(e)
        game_world.add_object(e, game_world.LAYER_CHAR)
        effects.flash2(x, y + 14, 2, 110, 0.5)          # 바닥에서 보랏빛 그림자가 피어오름


def finish():
    game_world.clear()


def pause():
    pass


def resume():
    if server.cleared:                         # 강화를 고르고 돌아오면 다음 층으로
        server.floor += 1
        start_floor()


def handle_events():
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYDOWN and e.key == SDLK_ESCAPE:
            game_framework.push_mode(pause_mode)     # ESC: 일시정지 (게임 위에 띄우고 게임은 멈춤)
            return
        elif e.type == SDL_KEYDOWN and e.key == SDLK_F1:
            game_framework.push_mode(help_mode)      # F1: 게임 방법 (게임 위에 띄우고 게임은 멈춤)
            return
        elif e.type == SDL_KEYDOWN and e.key == SDLK_F11:
            screen.toggle()                          # F11: 창 ↔ 풀스크린
        else:
            server.player.handle_event(e)


def update():
    dt = game_framework.frame_time
    if juice.frozen(dt):                       # 히트스톱: 잠깐 게임을 멈춤 (화면 흔들림 시간은 계속 흐름)
        return
    level.update_flow(server.player.x, server.player.y)   # 주인공이 다른 칸으로 가면 길 찾기 다시
    game_world.update()
    server.separate_enemies()                  # 적끼리 겹치지 않게
    server.update_light(dt)
    server.update_blackout(dt)
    server.update_dark(dt)
    server.update_summons(dt)                  # 보스가 불러낸 그림자가 소리 뒤에 나타남
    server.check_contacts()
    server.check_traps()
    server.check_exit(dt)
    spawn_more(dt)
    tension.update(dt)
    if server.player.hearts > 0:
        server.play_time += dt
    if server.cleared:                         # 열쇠를 들고 출구에 들어가면 강화를 고르고 다음 층
        game_framework.push_mode(upgrade_mode)
        return
    if server.dead_t > 0:                      # 쓰러지고 잠깐 뒤 게임 오버
        server.dead_t -= dt
        if server.dead_t <= 0:
            game_framework.change_mode(gameover_mode)


def draw_world():    
    """게임 화면만 그림 (층 시작 화면, 강화 화면이 뒤에 깔 때도 씀)"""
    box('dark', 0, 0, W, H)
    game_world.render()
    hud.draw()


def draw():
    clear_canvas()
    juice.apply()                                # 화면 흔들림 (게임 화면만)
    draw_world()   
    juice.draw_flash()                           # 보스가 바뀔 때 하얗게 번쩍
    update_canvas()
