"""Rule strategies. Every rejected operation leaves its input state unchanged."""
from abc import ABC, abstractmethod
from dataclasses import replace
from .model import GameError, GameState, Outcome, Stone


class RuleSet(ABC):
    @abstractmethod
    def place(self, state: GameState, row: int, col: int) -> GameState:
        """Return the next state or raise GameError without mutation."""

    def pass_turn(self, state: GameState) -> GameState:
        state.require_active()
        raise GameError("五子棋不能虚着。")

    @staticmethod
    def empty_point(state: GameState, row: int, col: int) -> int:
        state.require_active()
        point = state.index(row, col)
        if state.board[point] != Stone.EMPTY:
            raise GameError("该位置已有棋子，请选择空点。")
        return point


class GomokuRules(RuleSet):
    def place(self, state: GameState, row: int, col: int) -> GameState:
        point = self.empty_point(state, row, col)
        board = list(state.board)
        board[point] = state.turn
        outcome = None
        for dr, dc in ((1, 0), (0, 1), (1, 1), (1, -1)):
            count = 1
            for sign in (-1, 1):
                r, c = row + sign * dr, col + sign * dc
                while 0 <= r < state.size and 0 <= c < state.size:
                    if board[r * state.size + c] != state.turn:
                        break
                    count += 1
                    r, c = r + sign * dr, c + sign * dc
            if count >= 5:
                outcome = Outcome(state.turn, "五子连线")
                break
        if outcome is None and Stone.EMPTY not in board:
            outcome = Outcome(Stone.EMPTY, "棋盘已满")
        return replace(state, board=tuple(board), turn=state.turn.other,
                       move_count=state.move_count + 1, last=(row, col), outcome=outcome)


class GoRules(RuleSet):
    KOMI = 7.5

    @staticmethod
    def group(state: GameState, board, point: int) -> tuple[set[int], set[int]]:
        """Flood-fill one connected stone group and its distinct liberties."""
        color = board[point]
        stones, liberties, pending = {point}, set(), [point]
        while pending:
            for neighbor in state.neighbors(pending.pop()):
                if board[neighbor] == Stone.EMPTY:
                    liberties.add(neighbor)
                elif board[neighbor] == color and neighbor not in stones:
                    stones.add(neighbor)
                    pending.append(neighbor)
        return stones, liberties

    def _place_board(self, state: GameState, row: int, col: int, player: Stone):
        point = self.empty_point(state, row, col)
        board = list(state.board)
        board[point] = player
        checked, captured = set(), 0
        for neighbor in state.neighbors(point):
            if board[neighbor] != player.other or neighbor in checked:
                continue
            group, liberties = self.group(state, board, neighbor)
            checked.update(group)
            if not liberties:
                captured += len(group)
                for item in group:
                    board[item] = Stone.EMPTY
        if not self.group(state, board, point)[1]:
            raise GameError("禁止自杀：该处落子后己方棋块无气。")
        key = bytes(board)
        if key in state.positions:
            raise GameError("禁止全局同形（超级劫）：不能重现有效历史局面。")
        return tuple(board), captured, key

    def has_legal_move(self, state: GameState, player: Stone) -> bool:
        for point, color in enumerate(state.board):
            if color == Stone.EMPTY:
                try:
                    self._place_board(state, *divmod(point, state.size), player)
                    return True
                except GameError:
                    continue
        return False

    def place(self, state: GameState, row: int, col: int) -> GameState:
        board, captured, key = self._place_board(state, row, col, state.turn)
        captures = list(state.captures)
        captures[state.turn - 1] += captured
        result = replace(state, board=board, turn=state.turn.other,
                         move_count=state.move_count + 1, passes=0,
                         captures=tuple(captures), positions=state.positions | {key},
                         last=(row, col))
        if not self.has_legal_move(result, Stone.BLACK) and not self.has_legal_move(result, Stone.WHITE):
            result = replace(result, outcome=self.score(result, "双方无合法落点，面积计分"))
        return result

    def pass_turn(self, state: GameState) -> GameState:
        state.require_active()
        result = replace(state, turn=state.turn.other, passes=state.passes + 1,
                         move_count=state.move_count + 1, last=None)
        if result.passes == 2:
            result = replace(result, outcome=self.score(result, "连续两次虚着，面积计分"))
        return result

    def score(self, state: GameState, reason: str = "面积计分") -> Outcome:
        totals = [float(state.board.count(Stone.BLACK)), float(state.board.count(Stone.WHITE))]
        visited = set()
        for point, color in enumerate(state.board):
            if color != Stone.EMPTY or point in visited:
                continue
            region, borders, pending = {point}, set(), [point]
            visited.add(point)
            while pending:
                for neighbor in state.neighbors(pending.pop()):
                    color = state.board[neighbor]
                    if color == Stone.EMPTY and neighbor not in visited:
                        visited.add(neighbor)
                        region.add(neighbor)
                        pending.append(neighbor)
                    elif color != Stone.EMPTY:
                        borders.add(color)
            if len(borders) == 1:
                owner = next(iter(borders))
                totals[owner - 1] += len(region)
        totals[1] += self.KOMI
        winner = Stone.BLACK if totals[0] > totals[1] else Stone.WHITE
        if totals[0] == totals[1]:
            winner = Stone.EMPTY
        return Outcome(winner, reason, *totals)
