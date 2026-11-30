"""Application facade: manages current game and transactional loading."""
from .model import Action, GameError
from .session import GameFactory, GameSession
from .storage import JsonRepository


class GameService:
    def __init__(self, factory: GameFactory | None = None):
        self.factory = factory or GameFactory()
        self.repository = JsonRepository(self.factory)
        self.session: GameSession | None = None

    def require_session(self) -> GameSession:
        if self.session is None:
            raise GameError("尚未开始游戏，请先 start gomoku 15 或 start go 19。")
        return self.session

    def start(self, kind: str, size: int):
        if self.session is not None and self.session.state.outcome is None:
            raise GameError("对局正在进行；重开请用 restart，或先认负。")
        candidate = self.factory.create(kind, size)
        self.session = candidate

    def restart(self):
        session = self.require_session()
        self.session = self.factory.create(session.kind, session.state.size)

    def apply(self, action: Action):
        self.require_session().apply(action)

    def save(self, path: str):
        self.repository.save(self.require_session(), path)

    def load(self, path: str):
        candidate = self.repository.load(path)
        self.session = candidate
