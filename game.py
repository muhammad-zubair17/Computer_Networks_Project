"""Authoritative game state and movement rules."""

import math
import random
from dataclasses import dataclass

from config import (
    MIN_PLAYERS,
    ARENA_WIDTH,
    ARENA_HEIGHT,
    PLAYER_RADIUS,
    COIN_RADIUS,
    PLAYER_SPEED,
    MATCH_DURATION,
    TICK_RATE,
    MOVE_UP,
    MOVE_DOWN,
    MOVE_LEFT,
    MOVE_RIGHT,
)


@dataclass
class Player:
    id: int
    name: str
    x: float
    y: float
    score: int = 0
    direction: int = 0


class Game:
    def __init__(self, min_players=MIN_PLAYERS):
        if min_players not in (2, 3, 4):
            raise ValueError('Minimum players must be 2, 3 or 4')
        self.min_players = min_players
        self.players = {}
        self.coin = self.spawn_coin()
        self.tick = 0
        self.match_tick = 0
        self.started = False
        self.finished = False
        self.round_id = 0
        self.ready_players = set()

    def spawn_coin(self):
        return (
            random.randint(COIN_RADIUS, ARENA_WIDTH - COIN_RADIUS),
            random.randint(COIN_RADIUS, ARENA_HEIGHT - COIN_RADIUS),
        )

    def add_player(self, player_id, name):
        if player_id in self.players:
            return self.players[player_id]

        player = Player(
            id=player_id,
            name=name,
            x=random.randint(
                PLAYER_RADIUS, ARENA_WIDTH - PLAYER_RADIUS
            ),
            y=random.randint(
                PLAYER_RADIUS, ARENA_HEIGHT - PLAYER_RADIUS
            ),
        )

        self.players[player_id] = player
        return player

    def remove_player(self, player_id):
        self.players.pop(player_id, None)
        self.ready_players.discard(player_id)

        if not self.players:
            self.reset_match()

    def reset_match(self):
        self.match_tick = 0
        self.started = False
        self.finished = False
        self.ready_players.clear()
        self.coin = self.spawn_coin()

        for player in self.players.values():
            player.score = 0
            player.direction = 0

            player.x = random.randint(
                PLAYER_RADIUS, ARENA_WIDTH - PLAYER_RADIUS
            )

            player.y = random.randint(
                PLAYER_RADIUS, ARENA_HEIGHT - PLAYER_RADIUS
            )

    def mark_ready(self, player_id):
        if self.finished and player_id in self.players:
            self.ready_players.add(player_id)

    def match_state(self):
        phase = 2 if self.finished else int(self.started)

        return (
            phase,
            self.round_id,
            max(0, MATCH_DURATION * TICK_RATE - self.match_tick),
            len(self.ready_players),
        )

    def set_direction(self, player_id, direction):
        if player_id not in self.players:
            return False

        if not isinstance(direction, int) or not 0 <= direction <= 15:
            return False

        self.players[player_id].direction = direction
        return True

    def move_player(self, player):
        direction = player.direction

        dx = int(bool(direction & MOVE_RIGHT))
        dx -= int(bool(direction & MOVE_LEFT))

        dy = int(bool(direction & MOVE_DOWN))
        dy -= int(bool(direction & MOVE_UP))

        magnitude = math.hypot(dx, dy)

        if magnitude:
            step = PLAYER_SPEED / TICK_RATE

            player.x += dx / magnitude * step
            player.y += dy / magnitude * step

        player.x = max(
            PLAYER_RADIUS,
            min(ARENA_WIDTH - PLAYER_RADIUS, player.x),
        )

        player.y = max(
            PLAYER_RADIUS,
            min(ARENA_HEIGHT - PLAYER_RADIUS, player.y),
        )

    def check_coin_collision(self):
        for player in self.players.values():
            distance = math.hypot(
                player.x - self.coin[0],
                player.y - self.coin[1],
            )

            if distance <= PLAYER_RADIUS + COIN_RADIUS:
                player.score = min(255, player.score + 1)
                self.coin = self.spawn_coin()
                return player.id

        return None

    def update(self):
        self.tick += 1

        if self.finished:
            if (
                len(self.players) >= self.min_players
                and self.ready_players == set(self.players)
            ):
                self.reset_match()
            else:
                return

        if not self.started:
            if len(self.players) < self.min_players:
                return

            self.started = True
            self.round_id = (self.round_id + 1) % 65536

        for player in self.players.values():
            self.move_player(player)

        self.check_coin_collision()

        self.match_tick += 1

        if self.match_tick >= MATCH_DURATION * TICK_RATE:
            self.finished = True

    def get_players(self):
        return [
            {
                "id": player.id,
                "x": player.x,
                "y": player.y,
                "score": player.score,
            }
            for player in self.players.values()
        ]

    def remaining_time(self):
        return max(
            0,
            MATCH_DURATION - self.match_tick / TICK_RATE,
        )

    def get_winners(self):
        if not self.players:
            return []

        highest_score = max(
            player.score for player in self.players.values()
        )

        return [
            player.id
            for player in self.players.values()
            if player.score == highest_score
        ]
