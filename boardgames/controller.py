"""Shared command parsing and feedback for both clients."""
from dataclasses import dataclass
from .model import Action, GameError
from .service import GameService


@dataclass(frozen=True)
class Feedback:
    ok: bool
    message: str
    quit: bool = False


class Controller:
    def __init__(self, service: GameService | None = None):
        self.service = service or GameService()
        self.hints = True

    def execute(self, text: str) -> Feedback:
        try:
            if not isinstance(text, str) or len(text) > 4096:
                raise GameError("指令须为不超过 4096 字符的文本。")
            tokens = text.strip().split(maxsplit=1)
            if not tokens:
                raise GameError("请输入指令；help 查看帮助。")
            command = tokens[0].lower()
            argument = tokens[1].strip() if len(tokens) == 2 else ""
            if command in ("save", "load"):
                path = argument
                if path.startswith(('"', "'")):
                    if len(path) < 2 or path[-1] != path[0]:
                        raise GameError("路径引号不匹配。")
                    path = path[1:-1]
                if not path.strip():
                    raise GameError("用法：save/load \"文件路径\"。")
                getattr(self.service, command)(path)
                return Feedback(True, f"{'已保存' if command == 'save' else '已读取并覆盖当前局面'}：{path}")
            args = argument.split() if argument else []
            counts = {"start": 2, "move": 2, "hints": 1, "restart": 0, "pass": 0,
                      "undo": 0, "resign": 0, "help": 0, "status": 0, "quit": 0}
            if command not in counts:
                raise GameError("未知指令；输入 help 查看可用操作。")
            if len(args) != counts[command]:
                raise GameError(f"{command} 参数数量不正确；输入 help 查看用法。")
            if command == "start":
                self.service.start(args[0].lower(), self.integer(args[1]))
                return Feedback(True, f"已开始 {args[0]} {args[1]} 路对局，黑方先行。")
            if command == "move":
                row, col = (self.integer(item) for item in args)
                self.service.apply(Action("move", row - 1, col - 1))
                return Feedback(True, f"落子成功：第 {row} 行，第 {col} 列。")
            if command in ("pass", "undo", "resign"):
                self.service.apply(Action(command))
                return Feedback(True, {"pass": "已虚着。", "undo": "已悔棋一步，消耗请求方一次额度。",
                                       "resign": "已认负，对局结束。"}[command])
            if command == "restart":
                self.service.restart()
                return Feedback(True, "已重新开始，黑方先行，悔棋额度重置。")
            if command == "hints":
                if args[0] not in ("on", "off"):
                    raise GameError("用法：hints on 或 hints off。")
                self.hints = args[0] == "on"
                return Feedback(True, "操作提示已显示。" if self.hints else "操作提示已隐藏。")
            if command == "quit":
                return Feedback(True, "已退出。", quit=True)
            return Feedback(True, "操作说明已显示。" if command == "help" else "局面已刷新。")
        except GameError as exc:
            return Feedback(False, str(exc))

    @staticmethod
    def integer(value: str) -> int:
        try:
            return int(value)
        except ValueError as exc:
            raise GameError("棋盘大小和坐标必须为整数。") from exc
