import json
import random
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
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
    score_list: list[dict[str, object]] | None = None

    @property
    def average_score(self) -> float:
        if self.games_played == 0:
            return 0.0
        return self.total_score / self.games_played

    @property
    def recent_scores(self) -> list[dict[str, object]]:
        return self.score_list or []

    def record_game(self, score: int, length: int, reason: str) -> None:
        self.games_played += 1
        self.total_score += score
        self.best_score = max(self.best_score, score)
        self.longest_length = max(self.longest_length, length)
        entry = {
            "score": score,
            "length": length,
            "reason": reason,
            "played_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        history = self.recent_scores
        history.insert(0, entry)
        self.score_list = history[:15]


def load_stats() -> Stats:
    if not STATS_FILE.exists():
        return Stats()
    with STATS_FILE.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if "score_list" in data and not isinstance(data["score_list"], list):
        data["score_list"] = []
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
        self.language = "ru"
        self.state = "menu"
        self.move_delay_ms = 120
        self.last_move = 0
        self.menu_index = 0
        self.settings_index = 0
        self.reset()
        self._sync_menu()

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
            if key in (pygame.K_UP, pygame.K_w):
                self.menu_index = (self.menu_index - 1) % len(self.menu_actions)
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.menu_index = (self.menu_index + 1) % len(self.menu_actions)
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                self.trigger_menu_action()
            return

        if self.state == "stats":
            if key in (pygame.K_BACKSPACE, pygame.K_m, pygame.K_RETURN):
                self.state = "menu"
            return
        if self.state == "score_list":
            if key in (pygame.K_BACKSPACE, pygame.K_m, pygame.K_RETURN):
                self.state = "menu"
            return
        if self.state == "settings":
            if key in (pygame.K_UP, pygame.K_w):
                self.settings_index = (self.settings_index - 1) % 2
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.settings_index = (self.settings_index + 1) % 2
            elif key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                if self.settings_index == 0:
                    self.toggle_language()
            elif key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.settings_index == 0:
                    self.toggle_language()
                else:
                    self.state = "menu"
            elif key in (pygame.K_BACKSPACE, pygame.K_m):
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
            elif key == pygame.K_l:
                self.toggle_language()

    def _sync_menu(self) -> None:
        self.menu_actions = [
            ("start", self.start_game),
            ("scores", self.open_score_list),
            ("stats", self.open_stats),
            ("settings", self.open_settings),
            ("exit", self.quit_game),
        ]

    def tr(self, key: str) -> str:
        strings = {
            "ru": {
                "title": "Змейка",
                "subtitle": "Улучшенное меню и таблица результатов",
                "menu_start": "Начать игру",
                "menu_scores": "Список результатов",
                "menu_stats": "Общая статистика",
                "menu_settings": "Настройки",
                "menu_exit": "Выход",
                "menu_help": "↑↓/W,S — выбор   Enter/Space — подтвердить",
                "settings_title": "Настройки",
                "language": "Язык",
                "back": "Назад",
                "settings_help": "←→/A,D или Enter — сменить",
                "stats_title": "Статистика",
                "scores_title": "Список результатов",
                "no_scores": "Пока нет завершенных игр",
                "hud_score": "Очки",
                "hud_best": "Рекорд",
                "hud_help": "WASD/Стрелки: движение, L: язык, ESC: выход",
                "crash_wall": "Вы врезались в стену",
                "crash_self": "Вы укусили себя",
                "game_over": "Игра окончена",
                "your_score": "Ваш счет",
                "overlay_hint": "R/Enter — заново, M — меню",
                "return_hint": "Backspace / M / Enter — назад в меню",
            },
            "en": {
                "title": "Snake",
                "subtitle": "Extended menu and score list",
                "menu_start": "Start game",
                "menu_scores": "Score list",
                "menu_stats": "Overall stats",
                "menu_settings": "Settings",
                "menu_exit": "Exit",
                "menu_help": "↑↓/W,S — select   Enter/Space — confirm",
                "settings_title": "Settings",
                "language": "Language",
                "back": "Back",
                "settings_help": "←→/A,D or Enter — change",
                "stats_title": "Statistics",
                "scores_title": "Score list",
                "no_scores": "No finished games yet",
                "hud_score": "Score",
                "hud_best": "Best",
                "hud_help": "WASD/Arrows: move, L: language, ESC: quit",
                "crash_wall": "You hit a wall",
                "crash_self": "You bit yourself",
                "game_over": "Game over",
                "your_score": "Your score",
                "overlay_hint": "R/Enter — restart, M — menu",
                "return_hint": "Backspace / M / Enter — back to menu",
            },
        }
        return strings[self.language][key]

    def start_game(self) -> None:
        self.reset()
        self.state = "playing"

    def open_stats(self) -> None:
        self.state = "stats"

    def open_score_list(self) -> None:
        self.state = "score_list"

    def open_settings(self) -> None:
        self.state = "settings"
        self.settings_index = 0

    def quit_game(self) -> None:
        save_stats(self.stats)
        pygame.quit()
        sys.exit(0)

    def trigger_menu_action(self) -> None:
        _, action = self.menu_actions[self.menu_index]
        action()

    def toggle_language(self) -> None:
        self.language = "en" if self.language == "ru" else "ru"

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
            self.end_game(self.tr("crash_wall"))
            return
        if new_head in self.snake:
            self.end_game(self.tr("crash_self"))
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
        self.stats.record_game(self.score, len(self.snake), reason)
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
        elif self.state == "score_list":
            self.draw_score_list()
        elif self.state == "settings":
            self.draw_settings()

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
        score_text = self.mid_font.render(f"{self.tr('hud_score')}: {self.score}", True, TEXT_COLOR)
        best_text = self.mid_font.render(f"{self.tr('hud_best')}: {self.stats.best_score}", True, TEXT_COLOR)
        help_text = self.small_font.render(self.tr("hud_help"), True, (188, 197, 216))
        self.screen.blit(score_text, (20, y0 + 18))
        self.screen.blit(best_text, (220, y0 + 18))
        self.screen.blit(help_text, (20, y0 + 52))

    def draw_menu(self) -> None:
        title = self.big_font.render(self.tr("title"), True, ACCENT)
        subtitle = self.small_font.render(self.tr("subtitle"), True, TEXT_COLOR)
        menu_labels = [
            self.tr("menu_start"),
            self.tr("menu_scores"),
            self.tr("menu_stats"),
            self.tr("menu_settings"),
            self.tr("menu_exit"),
        ]
        help_text = self.small_font.render(self.tr("menu_help"), True, (188, 197, 216))

        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 180)))
        self.screen.blit(subtitle, subtitle.get_rect(center=(SCREEN_WIDTH // 2, 240)))
        for idx, item in enumerate(menu_labels):
            color = ACCENT if idx == self.menu_index else TEXT_COLOR
            prefix = "▶ " if idx == self.menu_index else "  "
            text = self.mid_font.render(prefix + item, True, color)
            self.screen.blit(text, text.get_rect(center=(SCREEN_WIDTH // 2, 330 + idx * 52)))
        self.screen.blit(help_text, help_text.get_rect(center=(SCREEN_WIDTH // 2, 600)))

    def draw_stats(self) -> None:
        title = self.big_font.render(self.tr("stats_title"), True, ACCENT)
        lines = [
            f"Games played: {self.stats.games_played}" if self.language == "en" else f"Игр сыграно: {self.stats.games_played}",
            f"Best score: {self.stats.best_score}" if self.language == "en" else f"Лучший счет: {self.stats.best_score}",
            f"Average score: {self.stats.average_score:.1f}" if self.language == "en" else f"Средний счет: {self.stats.average_score:.1f}",
            f"Max snake length: {self.stats.longest_length}" if self.language == "en" else f"Максимальная длина змейки: {self.stats.longest_length}",
            "",
            self.tr("return_hint"),
        ]
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 140)))
        for i, line in enumerate(lines):
            color = TEXT_COLOR if i < 4 else (188, 197, 216)
            text = self.mid_font.render(line, True, color)
            self.screen.blit(text, text.get_rect(center=(SCREEN_WIDTH // 2, 240 + i * 52)))

    def draw_score_list(self) -> None:
        title = self.big_font.render(self.tr("scores_title"), True, ACCENT)
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 96)))
        scores = self.stats.recent_scores
        if not scores:
            no_scores = self.mid_font.render(self.tr("no_scores"), True, TEXT_COLOR)
            self.screen.blit(no_scores, no_scores.get_rect(center=(SCREEN_WIDTH // 2, 300)))
        else:
            for idx, entry in enumerate(scores[:10], start=1):
                date_short = str(entry["played_at"])[0:19].replace("T", " ")
                line = f"{idx:02}. {entry['score']:>3} pts | len {entry['length']:>2} | {date_short}"
                text = self.small_font.render(line, True, TEXT_COLOR)
                self.screen.blit(text, (90, 150 + (idx - 1) * 42))
        hint = self.small_font.render(self.tr("return_hint"), True, (188, 197, 216))
        self.screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, 600)))

    def draw_settings(self) -> None:
        title = self.big_font.render(self.tr("settings_title"), True, ACCENT)
        self.screen.blit(title, title.get_rect(center=(SCREEN_WIDTH // 2, 180)))
        current_lang = "Русский" if self.language == "ru" else "English"
        lines = [
            f"{self.tr('language')}: {current_lang}",
            self.tr("back"),
        ]
        for idx, line in enumerate(lines):
            color = ACCENT if idx == self.settings_index else TEXT_COLOR
            prefix = "▶ " if idx == self.settings_index else "  "
            text = self.mid_font.render(prefix + line, True, color)
            self.screen.blit(text, text.get_rect(center=(SCREEN_WIDTH // 2, 300 + idx * 56)))
        help_text = self.small_font.render(self.tr("settings_help"), True, (188, 197, 216))
        self.screen.blit(help_text, help_text.get_rect(center=(SCREEN_WIDTH // 2, 600)))

    def draw_game_over_overlay(self) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 150))
        self.screen.blit(overlay, (0, 0))

        game_over = self.big_font.render(self.tr("game_over"), True, DANGER)
        reason = self.mid_font.render(self.game_over_reason, True, TEXT_COLOR)
        score_line = self.mid_font.render(f"{self.tr('your_score')}: {self.score}", True, TEXT_COLOR)
        hint = self.small_font.render(self.tr("overlay_hint"), True, TEXT_COLOR)

        self.screen.blit(game_over, game_over.get_rect(center=(SCREEN_WIDTH // 2, 220)))
        self.screen.blit(reason, reason.get_rect(center=(SCREEN_WIDTH // 2, 280)))
        self.screen.blit(score_line, score_line.get_rect(center=(SCREEN_WIDTH // 2, 330)))
        self.screen.blit(hint, hint.get_rect(center=(SCREEN_WIDTH // 2, 390)))


if __name__ == "__main__":
    SnakeGame().run()
