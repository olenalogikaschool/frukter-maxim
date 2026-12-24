from pygame import *
import socket
import json
from threading import Thread


# --- НАЛАШТУВАННЯ ---
WIDTH, HEIGHT = 800, 600
init()
screen = display.set_mode((WIDTH, HEIGHT))
clock = time.Clock()
display.set_caption("Пінг-Понг")


# --- ШРИФТИ ---
font_win   = font.Font("Kurale-Regular.ttf", 54)
font_main  = font.Font("Kurale-Regular.ttf", 36)
font_small = font.Font("Kurale-Regular.ttf", 24)

# --- ЗОБРАЖЕННЯ ---
ball_img     = transform.scale(image.load("ball.png"), (20, 20))
platform_img = transform.scale(image.load("platform.png"), (20, 100))   # під розмір платформи
fone_img     = transform.scale(image.load("fone.png"), (WIDTH, HEIGHT))

# --- ЗВУКИ ---
music = mixer.Sound("ball_kikc.mp3")
music.set_volume(0.5)
mixer.music.load('music.mp3')
mixer.music.set_volume(0.1)
mixer.music.play(-1)


# =================== МЕНЮ ===================
def show_menu():
    server_text = "localhost"
    port_text = "8080"
    active = 'server'
    cursor_visible = True
    cursor_timer = 0

    while True:
        screen.fill((30, 30, 30))

        title = font_win.render("Пінг-Понг", True, (255, 255, 255))
        screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 50))

        # --- Поле "Сервер" ---
        screen.blit(font_main.render("Сервер:", True, (200, 200, 200)), (150, 170))
        rect1 = Rect(150, 220, 500, 60)
        draw.rect(screen, (50, 50, 50), rect1)
        draw.rect(screen, (255, 255, 0) if active == 'server' else (100, 100, 100), rect1, 2)
        cur1 = "|" if active == 'server' and cursor_visible else ""
        screen.blit(font_main.render(server_text + cur1, True, (255, 255, 255)),
                    (rect1.x + 10, rect1.y + 12))

        # --- Поле "Порт" ---
        screen.blit(font_main.render("Порт:", True, (200, 200, 200)), (150, 310))
        rect2 = Rect(150, 360, 500, 60)
        draw.rect(screen, (50, 50, 50), rect2)
        draw.rect(screen, (255, 255, 0) if active == 'port' else (100, 100, 100), rect2, 2)
        cur2 = "|" if active == 'port' and cursor_visible else ""
        screen.blit(font_main.render(port_text + cur2, True, (255, 255, 255)),
                    (rect2.x + 10, rect2.y + 12))

        # --- Кнопка ---
        btn = Rect(250, 470, 300, 70)
        draw.rect(screen, (0, 150, 0), btn)
        btn_t = font_main.render("Підключитись", True, (255, 255, 255))
        screen.blit(btn_t, (btn.x + btn.width // 2 - btn_t.get_width() // 2,
                            btn.y + btn.height // 2 - btn_t.get_height() // 2))

        # --- Підказка ---
        hint = font_small.render("Tab — наступне поле   |   Enter — підключитись",
                                 True, (150, 150, 150))
        screen.blit(hint, (WIDTH // 2 - hint.get_width() // 2, 570))

        display.update()
        clock.tick(30)

        cursor_timer += 1
        if cursor_timer >= 20:
            cursor_timer = 0
            cursor_visible = not cursor_visible

        for e in event.get():
            if e.type == QUIT:
                exit()

            if e.type == MOUSEBUTTONDOWN:
                if rect1.collidepoint(e.pos):
                    active = 'server'
                elif rect2.collidepoint(e.pos):
                    active = 'port'
                elif btn.collidepoint(e.pos):
                    try:
                        p = int(port_text)
                        if 1 <= p <= 65535 and server_text:
                            return server_text, p
                    except ValueError:
                        pass

            if e.type == KEYDOWN:
                if e.key == K_RETURN:
                    try:
                        p = int(port_text)
                        if 1 <= p <= 65535 and server_text:
                            return server_text, p
                    except ValueError:
                        pass
                elif e.key == K_TAB:
                    active = 'port' if active == 'server' else 'server'
                elif e.key == K_BACKSPACE:
                    if active == 'server':
                        server_text = server_text[:-1]
                    else:
                        port_text = port_text[:-1]
                elif e.key == K_ESCAPE:
                    exit()
                else:
                    ch = getattr(e, 'unicode', '')
                    if ch and ch.isprintable():
                        if active == 'server' and len(server_text) < 30:
                            server_text += ch
                        elif active == 'port' and ch.isdigit() and len(port_text) < 5:
                            port_text += ch


# =================== ПІДКЛЮЧЕННЯ ===================
def connect_to_server(host, port):
    while True:
        try:
            c = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            c.connect((host, port))
            my_id = int(c.recv(24).decode())
            return my_id, {}, "", c
        except Exception as err:
            screen.fill((30, 30, 30))
            msg = font_main.render(f"Підключення до {host}:{port}...", True, (255, 255, 255))
            screen.blit(msg, (WIDTH // 2 - msg.get_width() // 2, HEIGHT // 2 - 40))
            err_t = font_small.render(str(err)[:60], True, (255, 100, 100))
            screen.blit(err_t, (WIDTH // 2 - err_t.get_width() // 2, HEIGHT // 2 + 20))
            display.update()
            for e in event.get():
                if e.type == QUIT:
                    exit()
            time.wait(500)


# --- Запускаємо меню ---
server_host, server_port = show_menu()

# --- Підключаємось ---
game_over = False
winner = None
you_winner = None
my_id, game_state, buffer, client = connect_to_server(server_host, server_port)


def receive():
    global buffer, game_state
    while True:
        try:
            data = client.recv(1024).decode()
            if not data:
                game_state["winner"] = -1
                break
            buffer += data
            while "\n" in buffer:
                packet, buffer = buffer.split("\n", 1)
                if packet.strip():
                    game_state = json.loads(packet)
        except:
            game_state["winner"] = -1
            break


Thread(target=receive, daemon=True).start()

# =================== ГРА ===================
while True:
    for e in event.get():
        if e.type == QUIT:
            exit()

    if "countdown" in game_state and game_state["countdown"] > 0:
        screen.fill((0, 0, 0))
        countdown_text = font.Font(None, 72).render(
            str(game_state["countdown"]), True, (255, 255, 255))
        screen.blit(countdown_text, (WIDTH // 2 - 20, HEIGHT // 2 - 30))
        display.update()
        continue

    if "winner" in game_state and game_state["winner"] is not None:
        screen.fill((20, 20, 20))
        if you_winner is None:
            you_winner = (game_state["winner"] == my_id)

        text = "Ти переміг!" if you_winner else "Пощастить наступним разом!"
        win_text = font_win.render(text, True, (255, 215, 0))
        screen.blit(win_text, win_text.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

        restart_text = font_win.render('К - рестарт', True, (255, 215, 0))
        screen.blit(restart_text,
                    restart_text.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 120)))
        display.update()
        continue

    if game_state:
        screen.blit(fone_img, (0, 0))

        # >>> Платформи — картинка замість прямокутників <<<
        screen.blit(platform_img, (20, game_state['paddles']['0']))
        screen.blit(platform_img, (WIDTH - 40, game_state['paddles']['1']))

        # М'яч
        draw.circle(screen, (255, 255, 255),
                    (game_state['ball']['x'], game_state['ball']['y']), 10)
        screen.blit(ball_img, (game_state['ball']['x'] - 10,
                               game_state['ball']['y'] - 10))

        score_text = font_main.render(
            f"{game_state['scores'][0]} : {game_state['scores'][1]}",
            True, (255, 255, 255))
        screen.blit(score_text, (WIDTH // 2 - 25, 20))

        if game_state.get('sound_event') in ('wall_hit', 'platform_hit'):
            music.play()
    else:
        waiting_text = font_main.render("Очікування гравців...", True, (255, 255, 255))
        screen.blit(waiting_text, (WIDTH // 2 - 150, 20))

    display.update()
    clock.tick(60)

    keys = key.get_pressed()
    if keys[K_w]:
        client.send(b"UP")
    elif keys[K_s]:
        client.send(b"DOWN")