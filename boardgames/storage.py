"""Versioned, bounded, replay-validated JSON storage with atomic replacement."""
import json
import os
from pathlib import Path
import tempfile
from dataclasses import asdict
from .model import Action, GameError
from .session import GameFactory, GameSession


class JsonRepository:
    MAX_BYTES = 2 * 1024 * 1024

    def __init__(self, factory: GameFactory):
        self.factory = factory

    @staticmethod
    def _path(path: str) -> Path:
        if not isinstance(path, str) or not path.strip() or "\x00" in path:
            raise GameError("文件路径不能为空或含空字符。")
        return Path(path).expanduser()

    def save(self, session: GameSession, path: str):
        target = self._path(path)
        data = {"format": "oohw-boardgame", "version": 1, "kind": session.kind,
                "size": session.state.size, "events": [asdict(a) for a in session.events],
                "state": session.summary()}
        content = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=target.parent,
                                             prefix=".oohw-", suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        except (OSError, ValueError) as exc:
            raise GameError(f"保存失败：{exc}") from exc
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    @staticmethod
    def _unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise GameError(f"存档包含重复字段：{key}")
            result[key] = value
        return result

    @staticmethod
    def _reject_constant(value):
        raise GameError(f"存档含非法数值：{value}")

    def load(self, path: str) -> GameSession:
        target = self._path(path)
        try:
            with target.open("rb") as stream:
                content = stream.read(self.MAX_BYTES + 1)
            if len(content) > self.MAX_BYTES:
                raise GameError("存档超过 2 MiB 大小上限。")
            data = json.loads(content.decode("utf-8"), object_pairs_hook=self._unique_object,
                              parse_constant=self._reject_constant)
            fields = {"format", "version", "kind", "size", "events", "state"}
            if type(data) is not dict or set(data) != fields:
                raise GameError("存档顶层字段不合法。")
            if data["format"] != "oohw-boardgame" or type(data["version"]) is not int or data["version"] != 1:
                raise GameError("不支持的存档格式或版本。")
            session = self.factory.create(data["kind"], data["size"])
            events = data["events"]
            if type(events) is not list or len(events) > GameSession.MAX_EVENTS:
                raise GameError("存档动作列表不合法或超过上限。")
            for event in events:
                if type(event) is not dict or set(event) != {"kind", "row", "col"}:
                    raise GameError("存档动作字段不合法。")
                if event["kind"] not in ("move", "pass", "undo", "resign"):
                    raise GameError("存档含未知动作。")
                if event["kind"] == "move":
                    if type(event["row"]) is not int or type(event["col"]) is not int:
                        raise GameError("存档落子坐标必须为整数。")
                elif event["row"] is not None or event["col"] is not None:
                    raise GameError("非落子动作不能携带坐标。")
                session.apply(Action(**event))
            # Canonical JSON also distinguishes True from 1 and rejects extra nested fields.
            canonical = lambda value: json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
            if canonical(session.summary()) != canonical(data["state"]):
                raise GameError("存档状态与动作重放结果不一致。")
            return session
        except GameError:
            raise
        except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
            raise GameError(f"读取失败，存档不合法或不可访问：{exc}") from exc
