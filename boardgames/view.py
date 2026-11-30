"""Declarative Builder/Composite shared by text and graphical presentation."""
from dataclasses import dataclass
from .controller import Controller
from .model import Stone


@dataclass(frozen=True)
class ViewPart:
    kind: str
    children: tuple["ViewPart", ...] = ()


class ViewBuilder:
    def plan(self) -> ViewPart:
        sidebar = ViewPart("sidebar", (ViewPart("controls"), ViewPart("status"),
                                      ViewPart("feedback"), ViewPart("hints")))
        body = ViewPart("body", (ViewPart("board"), sidebar))
        return ViewPart("root", (ViewPart("title"), body))


def status_text(controller: Controller) -> str:
    session = controller.service.session
    if session is None:
        return "尚未开始 · 请选择棋种和棋盘大小"
    state = session.state
    kind = "围棋" if session.kind == "go" else "五子棋"
    status = f"{kind} · {state.size}×{state.size} · 第 {state.move_count} 手\n"
    status += state.outcome.text if state.outcome else f"当前行棋：{state.turn.label}"
    status += f"\n提子 黑 {state.captures[0]} / 白 {state.captures[1]} · 连续虚着 {state.passes}"
    status += f"\n剩余悔棋 黑 {3-session.undo_used[0]} / 白 {3-session.undo_used[1]}"
    return status


def hints_text() -> str:
    return ("start gomoku 15 / start go 19\nrestart · move 行 列 · pass（仅围棋）\n"
            "undo · resign · save/load \"路径\"\nhints on/off · status · help · quit\n"
            "坐标从 1 开始；黑先白后。每方可悔棋 3 次。\n"
            "围棋：禁自杀、全局同形；面积法，白贴 7.5。\n连续两次虚着终局；请先提掉死子再虚着。")


class TextView:
    def __init__(self):
        self.plan = ViewBuilder().plan()

    def render(self, controller: Controller) -> str:
        def build(part: ViewPart) -> str:
            if part.children:
                return "\n".join(filter(None, (build(child) for child in part.children)))
            if part.kind == "title":
                return "=== 棋类对战平台 · 第一阶段 ==="
            if part.kind == "status":
                return status_text(controller)
            if part.kind == "hints":
                return hints_text() if controller.hints else ""
            if part.kind != "board" or controller.service.session is None:
                return ""
            state = controller.service.session.state
            lines = ["    " + " ".join(f"{i+1:2}" for i in range(state.size))]
            for row in range(state.size):
                cells = [f"{('·', 'X', 'O')[state.at(row, col)]:>2}" for col in range(state.size)]
                lines.append(f"{row+1:2}  " + " ".join(cells))
            return "\n".join(lines) + "\nX = 黑棋  O = 白棋  · = 空点"
        return build(self.plan)
