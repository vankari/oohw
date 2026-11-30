"""Immutable domain values; no UI, file-system or process state."""
from dataclasses import dataclass
from enum import IntEnum


class GameError(ValueError):
    """An expected, user-correctable domain error."""


class Stone(IntEnum):
    EMPTY = 0
    BLACK = 1
    WHITE = 2

    @property
    def other(self) -> "Stone":
        if self == Stone.EMPTY:
            raise GameError("空点没有对手。")
        return Stone.WHITE if self == Stone.BLACK else Stone.BLACK

    @property
    def label(self) -> str:
        return ("空", "黑方", "白方")[self]


@dataclass(frozen=True)
class Outcome:
    winner: Stone
    reason: str
    black_score: float | None = None
    white_score: float | None = None

    @property
    def text(self) -> str:
        result = "平局" if self.winner == Stone.EMPTY else f"{self.winner.label}获胜"
        scores = ""
        if self.black_score is not None:
            scores = f"；黑 {self.black_score:g} / 白 {self.white_score:g}（含贴目 7.5）"
        return f"{result}：{self.reason}{scores}"


@dataclass(frozen=True)
class Action:
    """Command value, also used as the portable replay format."""
    kind: str
    row: int | None = None
    col: int | None = None


@dataclass(frozen=True)
class GameState:
    size: int
    board: tuple[Stone, ...]
    turn: Stone = Stone.BLACK
    move_count: int = 0
    passes: int = 0
    captures: tuple[int, int] = (0, 0)
    positions: frozenset[bytes] = frozenset()
    last: tuple[int, int] | None = None
    outcome: Outcome | None = None

    @classmethod
    def initial(cls, size: int) -> "GameState":
        if type(size) is not int or not 8 <= size <= 19:
            raise GameError("棋盘大小必须为 8–19 的整数。")
        board = (Stone.EMPTY,) * (size * size)
        return cls(size, board, positions=frozenset((bytes(board),)))

    def index(self, row: int, col: int) -> int:
        if type(row) is not int or type(col) is not int:
            raise GameError("坐标必须为整数。")
        if not (0 <= row < self.size and 0 <= col < self.size):
            raise GameError(f"落子越界：行、列必须在 1–{self.size} 内。")
        return row * self.size + col

    def at(self, row: int, col: int) -> Stone:
        return self.board[self.index(row, col)]

    def neighbors(self, point: int):
        row, col = divmod(point, self.size)
        if row:
            yield point - self.size
        if row + 1 < self.size:
            yield point + self.size
        if col:
            yield point - 1
        if col + 1 < self.size:
            yield point + 1

    def require_active(self):
        if self.outcome is not None:
            raise GameError("对局已经结束，请开始新局。")
