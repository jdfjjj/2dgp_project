from pico2d import open_canvas, close_canvas, hide_lattice

import game_settings
import resources
import game_framework
import title_mode
import art
import screen
import sounds

resources.prepare()
screen.prepare()   # 창을 처음부터 풀스크린으로
open_canvas(game_settings.W, game_settings.H)
screen.setup()   # 풀스크린 + W×640 논리 크기 (가로는 모니터 비율대로)
try:
    hide_lattice()
except Exception:
    pass
resources.load()
art.load()
sounds.load()
screen.show()      # 다 불러온 뒤에 창을 보여 줌 (불러오는 동안 까만 창이 안 뜸)
game_framework.run(title_mode)
close_canvas()