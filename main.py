import pygame
import random
import sys
from pathlib import Path

# -------------------------
# 設定（定数）
# -------------------------
WIDTH, HEIGHT = 480, 640
FPS = 60

PLAYER_SPEED = 5
BULLET_SPEED = -12
SPAWN_MS = 650
SHOT_COOLDOWN_MS = 180
GAME_TIME_LIMIT = 60_000   # 60秒（ミリ秒）
LIVES_START = 3            # 実機3

FONT_NAME = "consolas"

# 敵サイズ（w, h, points）→長方形＆大きめ
ENEMY_TYPES = [
    ((100, 40), 1),  # 大：1点
    ((80, 34),  2),  # 中：2点
    ((60, 28),  3),  # 小：3点
]
ENEMY_FALL_SPEED = (2, 5)  # 少しだけ遅く

# -------------------------
# ユーティリティ
# -------------------------
def draw_text(surf, text, size, color, center):
    font = pygame.font.SysFont(FONT_NAME, size)
    img = font.render(text, True, color)
    rect = img.get_rect(center=center)
    surf.blit(img, rect)

# -------------------------
# スプライト
# -------------------------
class Player(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        w, h = 40, 24
        self.image = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.polygon(self.image, (120, 180, 255), [(0, h), (w//2, 0), (w, h)])
        pygame.draw.rect(self.image, (255, 255, 255), (w//2 - 2, 6, 4, 8))
        self.rect = self.image.get_rect(center=(x, y))
        self.speed = PLAYER_SPEED
        self.last_shot_time = 0

    def update(self, keys):
        dx = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        self.rect.x += dx * self.speed
        self.rect.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))

    def can_shoot(self):
        now = pygame.time.get_ticks()
        return (now - self.last_shot_time) >= SHOT_COOLDOWN_MS

    def shoot(self, bullets_group, all_sprites_group):
        if self.can_shoot():
            bullet = Bullet(self.rect.centerx, self.rect.top)
            bullets_group.add(bullet)
            all_sprites_group.add(bullet)
            self.last_shot_time = pygame.time.get_ticks()

class Bullet(pygame.sprite.Sprite):
    def __init__(self, x, y):
        super().__init__()
        self.image = pygame.Surface((5, 14))
        self.image.fill((255, 255, 255))  # 黒背景で見やすい白
        self.rect = self.image.get_rect(center=(x, y))
        self.speedy = BULLET_SPEED

    def update(self):
        self.rect.y += self.speedy
        if self.rect.bottom < 0:
            self.kill()

class Enemy(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        (w, h), self.points = random.choice(ENEMY_TYPES)
        self.image = pygame.Surface((w, h))
        self.image.fill(random.choice([
            (255, 150, 150), (255, 200, 120), (255, 255, 140),
            (160, 255, 160), (150, 210, 255), (200, 180, 255)
        ]))
        # 端に寄りすぎないように少しマージン
        margin = 40
        self.rect = self.image.get_rect(center=(random.randint(margin, WIDTH - margin), -h))
        self.speedy = random.randint(*ENEMY_FALL_SPEED)

    def update(self):
        # 縦に落ちるだけ（横移動なし）
        self.rect.y += self.speedy
        if self.rect.top > HEIGHT:
            self.kill()

# -------------------------
# メイン
# -------------------------
def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Shooting - pygame")  # 「Simple」は抜き
    clock = pygame.time.Clock()
    font_small = pygame.font.SysFont(FONT_NAME, 20)

    # 状態管理
    STATE_START = "start"
    STATE_PLAY = "play"
    STATE_GAMEOVER = "gameover"
    state = STATE_START

    score = 0
    best = 0
    lives = LIVES_START
    start_ticks = 0

    # ベストスコア永続化
    best_file = Path(__file__).with_name("best.txt")
    if best_file.exists():
        try:
            best = int(best_file.read_text(encoding="utf-8").strip() or "0")
        except:
            best = 0

    # グループ
    all_sprites = pygame.sprite.Group()
    enemies = pygame.sprite.Group()
    bullets = pygame.sprite.Group()

    player = Player(WIDTH // 2, HEIGHT - 60)
    all_sprites.add(player)

    # 敵スポーン
    SPAWN_EVENT = pygame.USEREVENT + 1
    pygame.time.set_timer(SPAWN_EVENT, SPAWN_MS)

    def draw_bg(surface):
        surface.fill((0, 0, 0))

    running = True
    while running:
        clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if state == STATE_START:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                    # ゲーム開始
                    state = STATE_PLAY
                    score = 0
                    lives = LIVES_START
                    enemies.empty()
                    bullets.empty()
                    all_sprites.empty()
                    player = Player(WIDTH // 2, HEIGHT - 60)
                    all_sprites.add(player)
                    start_ticks = pygame.time.get_ticks()   # ←修正済み
                    pygame.time.set_timer(SPAWN_EVENT, SPAWN_MS)

            elif state == STATE_PLAY:
                if event.type == SPAWN_EVENT:
                    e = Enemy()
                    enemies.add(e)
                    all_sprites.add(e)

                if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                    player.shoot(bullets, all_sprites)

            elif state == STATE_GAMEOVER:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                    state = STATE_START

        keys = pygame.key.get_pressed()

        # 更新
        if state == STATE_PLAY:
            player.update(keys)
            bullets.update()
            enemies.update()

            # 弾×敵：サイズに応じた得点
            hits = pygame.sprite.groupcollide(enemies, bullets, True, True)
            for enemy in hits.keys():
                score += getattr(enemy, "points", 1)

            # 敵×プレイヤー：当たると1機失う（敵は消える）
            if pygame.sprite.spritecollide(player, enemies, dokill=True):
                lives -= 1
                if lives <= 0:
                    state = STATE_GAMEOVER
                    if score > best:
                        best = score
                        try:
                            best_file.write_text(str(best), encoding="utf-8")
                        except:
                            pass

            # タイムアップでも終了
            elapsed = pygame.time.get_ticks() - start_ticks
            if elapsed >= GAME_TIME_LIMIT and state == STATE_PLAY:
                state = STATE_GAMEOVER
                if score > best:
                    best = score
                    try:
                        best_file.write_text(str(best), encoding="utf-8")
                    except:
                        pass

        # 描画
        draw_bg(screen)

        if state == STATE_START:
            draw_text(screen, "SHOOTING", 40, (255, 255, 255), (WIDTH//2, HEIGHT//2 - 40))
            draw_text(screen, "Score as high as you can in 60s!", 20, (200, 200, 200), (WIDTH//2, HEIGHT//2 + 5))
            draw_text(screen, "Move: ←/→ or A/D   Shoot: SPACE", 20, (200, 200, 200), (WIDTH//2, HEIGHT//2 + 35))
            draw_text(screen, "Press SPACE to Start", 22, (180, 220, 255), (WIDTH//2, HEIGHT//2 + 70))
            draw_text(screen, f"Best: {best}", 20, (160, 200, 255), (WIDTH//2, HEIGHT//2 + 105))

        elif state == STATE_PLAY:
            all_sprites.draw(screen)
            elapsed = pygame.time.get_ticks() - start_ticks
            remaining = max(0, (GAME_TIME_LIMIT - elapsed) // 1000)
            hud = font_small.render(f"Score: {score}   Time: {remaining}s   Lives: {lives}", True, (255, 255, 255))
            screen.blit(hud, (10, 10))

        elif state == STATE_GAMEOVER:
            draw_text(screen, "GAME OVER", 40, (255, 200, 120), (WIDTH//2, HEIGHT//2 - 20))
            draw_text(screen, f"Score: {score}   Best: {best}", 24, (200, 200, 200), (WIDTH//2, HEIGHT//2 + 18))
            draw_text(screen, "Press SPACE to Return to Title", 20, (180, 220, 255), (WIDTH//2, HEIGHT//2 + 58))

        pygame.display.flip()

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()
