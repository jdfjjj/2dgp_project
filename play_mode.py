from pico2d import get_events, clear_canvas, update_canvas, SDL_QUIT, SDL_KEYDOWN, SDLK_ESCAPE

import game_settings
from game_settings import W, H
import game_framework
import game_world
import darkness
import level
import mapgen
import server
import items
import hud
from player import Player
from enemy import Enemy
from draw_util import box
import title_mode
import gameover_mode


def init():
    server.floor = 0
    server.play_time = 0.0
    start_floor()


def start_floor():
    """지금 층(server.floor)을 새로 만듦: 랜덤 맵, 출구, 적, 빛 조각, 주인공 (하트와 빛은 층마다 다시 채움)"""
    game_world.clear()
    level.build(mapgen.gen_map(server.floor))
    level.place_exit(game_settings.EXIT_MIN_DIST)
    game_world.add_object(level.LevelView(), game_world.LAYER_FLOOR)
    server.reset_floor()
    kinds = ['blob', 'blob', 'thief', 'brute']           # 시험용 배치 (층마다 적 구성은 다음에 정함)
    for kind, (x, y) in zip(kinds, level.random_spots(len(kinds), level.start, 170)):
        server.enemies.append(Enemy(kind, x, y))
    game_world.add_objects(server.enemies, game_world.LAYER_CHAR)
    server.need = min(max(3, len(server.enemies) - 2), 14)   # 열쇠에 필요한 처치 수 (PRD 8.3)
    for x, y in level.random_spots(game_settings.SHARD_COUNT, level.start, 150):
        server.pickups.append(items.Pickup(x, y))
    game_world.add_objects(server.pickups, game_world.LAYER_ITEM)
    server.player = Player(*level.start)
    game_world.add_object(server.player, game_world.LAYER_CHAR)
    game_world.add_object(darkness.Darkness(), game_world.LAYER_DARK)


def finish():
    game_world.clear()


def pause():
    pass


def resume():
    pass


def handle_events():
    for e in get_events():
        if e.type == SDL_QUIT:
            game_framework.quit()
        elif e.type == SDL_KEYDOWN and e.key == SDLK_ESCAPE:
            game_framework.change_mode(title_mode)
        else:
            server.player.handle_event(e)


def update():
    dt = game_framework.frame_time
    level.update_flow(server.player.x, server.player.y)   # 주인공이 다른 칸으로 가면 길 찾기 다시
    game_world.update()
    server.update_light(dt)
    server.check_contacts()
    server.check_traps()
    server.check_exit(dt)
    if server.player.hearts > 0:
        server.play_time += dt
    if server.cleared:                         # 열쇠를 들고 출구에 들어가면 다음 층
        server.floor += 1
        start_floor()
        return
    if server.dead_t > 0:                      # 쓰러지고 잠깐 뒤 게임 오버
        server.dead_t -= dt
        if server.dead_t <= 0:
            game_framework.change_mode(gameover_mode)


def draw():
    clear_canvas()
    box('dark', 0, 0, W, H)
    game_world.render()
    hud.draw()
    update_canvas()
