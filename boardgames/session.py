"""Session lifecycle, command execution, mementos and factory registration."""
from dataclasses import replace
from .model import Action, GameError, GameState, Outcome, Stone
from .rules import GomokuRules, GoRules, RuleSet


class GameSession:
    UNDO_LIMIT = 3
    MAX_EVENTS = 10000

    def __init__(self, kind: str, size: int, rules: RuleSet):
        self.kind = kind
        self.rules = rules
        self.state = GameState.initial(size)
        self.history: list[GameState] = []
        self.events: list[Action] = []
        self.undo_used = [0, 0]

    def apply(self, action: Action):
        if not isinstance(action, Action) or action.kind not in ("move", "pass", "undo", "resign"):
            raise GameError("未知的对局动作。")
        if action.kind != "move" and (action.row is not None or action.col is not None):
            raise GameError("非落子动作不能携带坐标。")
        self.state.require_active()
        if len(self.events) >= self.MAX_EVENTS:
            raise GameError("动作记录已达 10000 条上限，请重新开始。")
        if action.kind == "undo":
            self._undo()
        else:
            if action.kind == "move":
                next_state = self.rules.place(self.state, action.row, action.col)
            elif action.kind == "pass":
                next_state = self.rules.pass_turn(self.state)
            elif action.kind == "resign":
                next_state = replace(self.state, outcome=Outcome(self.state.turn.other,
                                     f"{self.state.turn.label}认负"))
            else:
                raise GameError("未知的对局动作。")
            self.history.append(self.state)
            self.state = next_state
        self.events.append(action)

    def undo(self):
        """Public convenience method; always record the undo event for persistence."""
        self.apply(Action("undo"))

    def _undo(self):
        """Usage counters deliberately live outside the memento."""
        self.state.require_active()
        if not self.history:
            raise GameError("无棋子或虚着可悔。")
        requester = self.state.turn - 1
        if self.undo_used[requester] >= self.UNDO_LIMIT:
            raise GameError("该方悔棋已达每局 3 次上限。")
        self.undo_used[requester] += 1
        self.state = self.history.pop()

    def summary(self) -> dict:
        """Redundant derived data is checked against a validated replay on load."""
        state = self.state
        outcome = state.outcome
        return {
            "board": list(map(int, state.board)), "turn": int(state.turn),
            "move_count": state.move_count, "passes": state.passes,
            "captures": list(state.captures), "undo_used": list(self.undo_used),
            "last": list(state.last) if state.last else None,
            "outcome": None if outcome is None else {
                "winner": int(outcome.winner), "reason": outcome.reason,
                "black_score": outcome.black_score, "white_score": outcome.white_score,
            },
        }


class GameFactory:
    """An instance-owned registry shares stateless strategies without global games."""
    def __init__(self):
        self.rules: dict[str, RuleSet] = {"gomoku": GomokuRules(), "go": GoRules()}

    def create(self, kind: str, size: int) -> GameSession:
        if not isinstance(kind, str) or kind not in self.rules:
            raise GameError("棋种必须为 gomoku（五子棋）或 go（围棋）。")
        return GameSession(kind, size, self.rules[kind])
