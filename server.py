import socket
import json
import threading
import time
import random

WIDTH, HEIGHT = 800, 600
BALL_SPEED = 5
BALL_RADIUS = 10
TOP_WALL = 0
BOTTOM_WALL = HEIGHT
PADDLE_SPEED = 10
COUNTDOWN_START = 3

# Розміри й позиції платформ (мають збігатися з тим, що малює client.py)
PADDLE_W = 20
PADDLE_H = 100
PADDLE_X = {0: 20, 1: WIDTH - 40}


class GameServer:
    def __init__(self, host='localhost', port=8080):
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind((host, port))
        self.server.listen(2)
        print(f"🎮 Server started on {host}:{port}")

        self.clients = {0: None, 1: None}
        self.connected = {0: False, 1: False}
        self.lock = threading.Lock()
        self.reset_game_state()
        self.sound_event = None

    def reset_game_state(self):
        self.paddles = {0: 250, 1: 250}
        self.scores = [0, 0]
        self.ball = {
            "x": WIDTH // 2,
            "y": HEIGHT // 2,
            "vx": BALL_SPEED * random.choice([-1, 1]),
            "vy": BALL_SPEED * random.choice([-1, 1])
        }
        self.countdown = COUNTDOWN_START
        self.game_over = False
        self.winner = None

    def handle_client(self, pid):
        conn = self.clients[pid]
        try:
            while True:
                data = conn.recv(64).decode()
                if not data:
                    break
                with self.lock:
                    if data == "UP":
                        self.paddles[pid] = max(TOP_WALL, self.paddles[pid] - PADDLE_SPEED)
                    elif data == "DOWN":
                        self.paddles[pid] = min(BOTTOM_WALL - PADDLE_H, self.paddles[pid] + PADDLE_SPEED)
        except:
            pass
        finally:
            with self.lock:
                if not self.game_over:
                    self.connected[pid] = False
                    self.game_over = True
                    self.winner = 1 - pid
                    print(f"Гравець {pid} відключився. Переміг гравець {1 - pid}.")

    def broadcast_state(self):
        state = json.dumps({
            "paddles": self.paddles,
            "ball": self.ball,
            "scores": self.scores,
            "countdown": max(self.countdown, 0),
            "winner": self.winner if self.game_over else None,
            "sound_event": self.sound_event
        }) + "\n"
        for pid, conn in self.clients.items():
            if conn:
                try:
                    conn.sendall(state.encode())
                except:
                    self.connected[pid] = False

    def paddle_collision(self, pid):
        """Зіткнення кола (м'яч) з прямокутником (платформа гравця pid)."""
        ball = self.ball
        px = PADDLE_X[pid]
        py = self.paddles[pid]

        # М'яч має рухатись У БІК платформи, інакше він уже відбився або летить повз
        if pid == 0 and ball['vx'] >= 0:
            return False
        if pid == 1 and ball['vx'] <= 0:
            return False

        # Найближча до центру м'яча точка прямокутника платформи
        nearest_x = max(px, min(ball['x'], px + PADDLE_W))
        nearest_y = max(py, min(ball['y'], py + PADDLE_H))
        dx = ball['x'] - nearest_x
        dy = ball['y'] - nearest_y
        if dx * dx + dy * dy > BALL_RADIUS * BALL_RADIUS:
            return False

        # Відбиття: змінюємо напрям і виштовхуємо м'яч з платформи,
        # щоб він не "застрягав" і не відбивався кілька кадрів поспіль
        ball['vx'] = -ball['vx']
        if pid == 0:
            ball['x'] = px + PADDLE_W + BALL_RADIUS
        else:
            ball['x'] = px - BALL_RADIUS
        return True

    def ball_logic(self):
        while self.countdown > 0 and not self.game_over:
            time.sleep(1)
            with self.lock:
                self.countdown -= 1
                self.broadcast_state()

        while not self.game_over:
            with self.lock:
                self.ball['x'] += self.ball['vx']
                self.ball['y'] += self.ball['vy']

                # Стіни
                if self.ball['y'] - BALL_RADIUS <= TOP_WALL:
                    self.ball['y'] = TOP_WALL + BALL_RADIUS
                    self.ball['vy'] = abs(self.ball['vy'])
                    self.sound_event = "wall_hit"
                elif self.ball['y'] + BALL_RADIUS >= BOTTOM_WALL:
                    self.ball['y'] = BOTTOM_WALL - BALL_RADIUS
                    self.ball['vy'] = -abs(self.ball['vy'])
                    self.sound_event = "wall_hit"

                # Платформи
                hit0 = self.paddle_collision(0)
                hit1 = self.paddle_collision(1)
                if hit0 or hit1:
                    self.sound_event = 'platform_hit'

                # Голи
                if self.ball['x'] + BALL_RADIUS < 0:
                    self.scores[1] += 1
                    self.reset_ball()
                elif self.ball['x'] - BALL_RADIUS > WIDTH:
                    self.scores[0] += 1
                    self.reset_ball()

                if self.scores[0] >= 10:
                    self.game_over = True
                    self.winner = 0
                elif self.scores[1] >= 10:
                    self.game_over = True
                    self.winner = 1

                self.broadcast_state()
                self.sound_event = None
            time.sleep(0.016)

    def reset_ball(self):
        self.ball = {
            "x": WIDTH // 2,
            "y": HEIGHT // 2,
            "vx": BALL_SPEED * random.choice([-1, 1]),
            "vy": BALL_SPEED * random.choice([-1, 1])
        }

    def accept_players(self):
        for pid in [0, 1]:
            print(f"Очікуємо гравця {pid}...")
            conn, _ = self.server.accept()
            self.clients[pid] = conn
            conn.sendall((str(pid) + "\n").encode())
            self.connected[pid] = True
            print(f"Гравець {pid} приєднався")
            threading.Thread(target=self.handle_client, args=(pid,), daemon=True).start()

    def run(self):
        while True:
            self.accept_players()
            self.reset_game_state()
            threading.Thread(target=self.ball_logic, daemon=True).start()

            while not self.game_over and all(self.connected.values()):
                time.sleep(0.1)

            print(f"Гравець {self.winner} переміг!")
            time.sleep(5)

            # Закриваємо старі з'єднання
            for pid in [0, 1]:
                try:
                    if self.clients[pid]:
                        self.clients[pid].close()
                except:
                    pass
                self.clients[pid] = None
                self.connected[pid] = False


if __name__ == "__main__":
    GameServer().run()