import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path

import pygame

SCREEN_WIDTH = 800
SCREEN_HEIGHT = 640
GRID_SIZE = 32
GRID_WIDTH = SCREEN_WIDTH // GRID_SIZE
GRID_HEIGHT = (SCREEN_HEIGHT - 96) // GRID_SIZE
HUD_HEIGHT = SCREEN_HEIGHT - GRID_HEIGHT * GRID_SIZE
FPS = 60

ASSET_DIR = Path(__file__).parent / "assets"
STATS_FILE = Path(__file__).parent / "stats.json"

BG_COLOR = (18, 18, 24)
PANEL_COLOR = (26, 28, 38)
TEXT_COLOR = (233, 237, 244)
ACCENT = (66, 191, 104)
DANGER = (209, 63, 63)


@dataclass
class Stats:
    games_played: int = 0
    best_score: int = 0
    total_score: int = 0
    longest_length: int = 3

    @property
    def average_score(self) -> float:
        if self.games_played == 0:
            return 0.0
        return self.total_score / self.games_played

    def record_game(self, score: int, length: int) -> None:
        self.games_played += 1
        self.total_score += score
        self.best_score = max(self.best_score, score)
        self.longest_length = max(self.longest_length, length)


def load_stats() -> Stats:
    if not STATS_FILE.exists():
        return Stats()
    with STATS_FILE.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return Stats(**data)


def save_stats(stats: Stats) -> None:
    with STATS_FILE.open("w", encoding="utf-8") as fh:
        json.dump(stats.__dict__, fh, ensure_ascii=False, indent=2)


def load_scaled_asset(name: str) -> pygame.Surface:
    image = pygame.image.load(str(ASSET_DIR / name)).convert_alpha()
    return pygame.transform.smoothscale(image, (GRID_SIZE, GRID_SIZE))


def random_food(snake: list[tuple[int, int]]) -> tuple[int, int]:
    cells = {(x, y) for x in range(GRID_WIDTH) for y in range(GRID_HEIGHT)}
    free = list(cells.difference(snake))
    return random.choice(free)


class SnakeGame:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Snake: Public Assets Edition")
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()
        self.big_font = pygame.font.SysFont("arial", 42, bold=True)
        self.mid_font = pygame.font.SysFont("arial", 28)
        self.small_font = pygame.font.SysFont("arial", 22)

        self.tile = load_scaled_asset("tile_grass.ppm")
        self.food_sprite = load_scaled_asset("apple.ppm")
        self.head_sprite = load_scaled_asset("snake_head.ppm")
        self.body_sprite = load_scaled_asset("snake_body.ppm")

        self.stats = load_stats()
        self.state = "menu"
        self.move_delay_ms = 120
        self.last_move = 0
        self.reset()

    def reset(self) -> None:
        self.snake = [(GRID_WIDTH // 2 - i, GRID_HEIGHT // 2) for i in range(3)]
        self.direction = (1, 0)
        self.next_direction = (1, 0)
        self.food = random_food(self.snake)
        self.score = 0
        self.game_over_reason = ""

    def run(self) -> None:
        while True:
            self.handle_events()
            self.update()
            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_stats(self.stats)
                pygame.quit()
                sys.exit(0)
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    save_stats(self.stats)
                    pygame.quit()
                    sys.exit(0)
                self.handle_key(event.key)

    def handle_key(self, key: int) -> None:
        if self.state == "menu":
            if key in (pygame.K_RETURN, pygame.K_SPACE):
                self.reset()
                self.state = "playing"
            elif key == pygame.K_s:
                self.state = "stats"
            return

        if self.state == "stats":
            if key in (pygame.K_BACKSPACE, pygame.K_m, pygame.K_RETURN):
                self.state = "menu"
            return

        if self.state == "game_over":
            if key in (pygame.K_r, pygame.K_RETURN, pygame.K_SPACE):
                self.reset()
                self.state = "playing"
            elif key in (pygame.K_m, pygame.K_BACKSPACE):
                self.state = "menu"
            return

        if self.state == "playing":
            mapping = {
                pygame.K_UP: (0, -1),
                pygame.K_w: (0, -1),
                pygame.K_DOWN: (0, 1),
                pygame.K_s: (0, 1),
                pygame.K_LEFT: (-1, 0),
                pygame.K_a: (-1, 0),
                pygame.K_RIGHT: (1, 0),
                pygame.K_d: (1, 0),
            }
            if key in mapping:
                new_dir = mapping[key]
                if (new_dir[0] * -1, new_dir[1] * -1) != self.direction:
                    self.next_direction = new_dir

    def update(self) -> None:
        if self.state != "playing":
            return
        now = pygame.time.get_ticks()
        if now - self.last_move < self.move_delay_ms:
            return
        self.last_move = now

        self.direction = self.next_direction
        head_x, head_y = self.snake[0]
        dx, dy = self.direction
        new_head = (head_x + dx, head_y + dy)

        if not (0 <= new_head[0] < GRID_WIDTH and 0 <= new_head[1] < GRID_HEIGHT):
            self.end_game("Вы врезались в стену")
            return
        if new_head in self.snake:
            self.end_game("Вы укусили себя")
            return

        self.snake.insert(0, new_head)
        if new_head == self.food:
            self.score += 10
            self.food = random_food(self.snake)
            self.move_delay_ms = max(60, self.move_delay_ms - 1)
        else:
            self.snake.pop()

    def end_game(self, reason: str) -> None:
        self.game_over_reason = reason
        self.stats.record_game(self.score, len(self.snake))
        save_stats(self.stats)
        self.move_delay_ms = 120
        self.state = "game_over"

    def draw(self) -> None:
        self.screen.fill(BG_COLOR)
        if self.state in {"playing", "game_over"}:
            self.draw_board()
            self.draw_hud()
        elif self.state == "menu":
            self.draw_menu()
        elif self.state == "stats":
            self.draw_stats()

        if self.state == "game_over":
            self.draw_game_over_overlay()

    def draw_board(self) -> None:
        for y in range(GRID_HEIGHT):
            for x in range(GRID_WIDTH):
                self.screen.blit(self.tile, (x * GRID_SIZE, y * GRID_SIZE))

        fx, fy = self.food
        self.screen.blit(self.food_sprite, (fx * GRID_SIZE, fy * GRID_SIZE))

        for i, (sx, sy) in enumerate(self.snake):
            sprite = self.head_sprite if i == 0 else self.body_sprite
            self.screen.blit(sprite, (sx * GRID_SIZE, sy * GRID_SIZE))

    def draw_hud(self) -> None:
        y0 = GRID_HEIGHT * GRID_SIZE
        pygame.draw.rect(self.screen, PANEL_COLOR, (0, y0, SCREEN_WIDTH, HUD_HEIGHT))
        score_text = self.mid_font.render(f"Очки: {self.score}", True, TEXT_COLOR)
        best_text = self.mid_font.render(f"Рекорд: {self.stats.best_score}", True, TEXT_COLOR)
        help_text = self.small_font.render("WASD/Стрелки: движение, ESC: выход", True, (188, 197, 216))
        self.screen.blit(score_text, (20, y0 + 18))
        self.screen.blit(best_text, (220, y0 + 18))
        self.screen.blit(help_text, (20, y0 + 52))

    def draw_menu(self) -> None:
        title = self.big_font.render("Змейка", True, ACCENT)
        subtitle = self.small_font.render("Версия с ассетами общественного пользования", True, TEXT_COLOR)
        start = self.mid_font.render("Enter / Space — начать", True, TEXT_COLOR)
        stats = self.mid_font.render("S — статистика", True, TEXT_COLOR)
        exit_msg = self.mid_font.render("ESC — выход", True, TEXT_COLOR)

        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 180)))
        self.screen.blit(subtitle, subtitle.get_rect(center=(SCREEN_WIDTH // 2, 240)))
        self.screen.blit(start, start.get_rect(center=(SCREEN_WIDTH // 2, 340)))
        self.screen.blit(stats, stats.get_rect(center=(SCREEN_WIDTH // 2, 390)))
        self.screen.blit(exit_msg, exit_msg.get_rect(center=(SCREEN_WIDTH // 2, 440)))

    def draw_stats(self) -> None:
        title = self.big_font.render("Статистика", True, ACCENT)
        lines = [
            f"Игр сыграно: {self.stats.games_played}",
            f"Лучший счет: {self.stats.best_score}",
            f"Средний счет: {self.stats.average_score:.1f}",
            f"Максимальная длина змейки: {self.stats.longest_length}",
            "",
            "Backspace / M / Enter — назад в меню",
        ]
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 140)))
        for i, line in enumerate(lines):
            color = TEXT_COLOR if i < 4 else (188, 197, 216)
            text = self.mid_font.render(line, True, color)
            self.screen.blit(text, text.get_rect(center=(SCREEN_WIDTH // 2, 240 + i * 52)))

    def draw_game_over_overlay(self) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))

        game_over = self.big_font.render("Игра окончена", True, DANGER)
        reason = self.mid_font.render(self.game_over_reason, True, TEXT_COLOR)
        score_line = self.mid_font.render(f"Ваш счет: {self.score}", True, TEXT_COLOR)
        hint = self.small_font.render("R/Enter — заново, M — меню", True, TEXT_COLOR)

        self.screen.blit(game_over, game_over.get_rect(center=(SCREEN_WIDTH // 2, 220)))
        self.screen.blit(reason, reason.get_rect(center=(SCREEN_WIDTH // 2, 280)))
        self.screen.blit(score_line, score_line.get_rect(center=(SCREEN_WIDTH // 2, 330)))
        self.screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, 390)))


if __name__ == "__main__":
    SnakeGame().run()
