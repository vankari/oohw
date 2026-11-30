"""Rule and integration regression tests, including hostile saves and real command streams."""
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from boardgames.cli import run
from boardgames.controller import Controller
from boardgames.model import Action, GameError, GameState, Stone
from boardgames.rules import GoRules, GomokuRules
from boardgames.service import GameService
from boardgames.session import GameFactory
from boardgames.view import TextView, ViewBuilder


def setup_state(size=8, black=(), white=(), turn=Stone.BLACK):
    board = [Stone.EMPTY] * (size*size)
    for color, points in ((Stone.BLACK, black), (Stone.WHITE, white)):
        for row, col in points:
            board[row*size+col] = color
    return replace(GameState.initial(size), board=tuple(board), turn=turn,
                   positions=frozenset((bytes(board),)))


class GomokuTests(unittest.TestCase):
    def setUp(self):
        self.rules = GomokuRules()

    def test_four_win_directions(self):
        for dr, dc, start in ((0,1,(0,0)), (1,0,(0,0)), (1,1,(0,0)), (1,-1,(0,4))):
            with self.subTest(direction=(dr,dc)):
                points = [(start[0]+i*dr, start[1]+i*dc) for i in range(4)]
                state = setup_state(black=points)
                end = self.rules.place(state, start[0]+4*dr, start[1]+4*dc)
                self.assertEqual(end.outcome.winner, Stone.BLACK)

    def test_white_win_and_overline(self):
        state = setup_state(white=[(0,i) for i in (0,1,2,4,5)], turn=Stone.WHITE)
        self.assertEqual(self.rules.place(state,0,3).outcome.winner, Stone.WHITE)

    def test_broken_line_does_not_win(self):
        state = setup_state(black=[(0,i) for i in (0,1,3,5)])
        self.assertIsNone(self.rules.place(state,0,6).outcome)

    def test_draw_on_full_board(self):
        # This periodic pattern has no five along any of the four axes.
        board = tuple(Stone.BLACK if (r+2*c)%4 < 2 else Stone.WHITE for r in range(8) for c in range(8))
        state = replace(GameState.initial(8), board=(Stone.EMPTY,)+board[1:])
        result = self.rules.place(state,0,0)
        self.assertEqual(result.outcome.winner, Stone.EMPTY)

    def test_fifth_stone_on_full_board_wins_before_draw(self):
        board = [Stone.WHITE] * 64
        for col in range(4):
            board[col] = Stone.BLACK
        board[4] = Stone.EMPTY
        result = self.rules.place(replace(GameState.initial(8), board=tuple(board)),0,4)
        self.assertEqual(result.outcome.winner, Stone.BLACK)

    def test_occupied_and_out_of_range_do_not_mutate(self):
        state = setup_state(black=[(0,0)])
        for point in ((0,0),(-1,0),(8,0),(0,8),(True,0)):
            with self.subTest(point=point), self.assertRaises(GameError):
                self.rules.place(state,*point)
        self.assertEqual(state.at(0,0), Stone.BLACK)
        self.assertEqual(state.move_count, 0)

    def test_gomoku_rejects_pass(self):
        with self.assertRaises(GameError):
            self.rules.pass_turn(GameState.initial(8))


class GoTests(unittest.TestCase):
    def setUp(self):
        self.rules = GoRules()

    def test_corner_capture_and_suicide(self):
        state = setup_state(black=[(0,1)], white=[(0,0)])
        result = self.rules.place(state,1,0)
        self.assertEqual(result.at(0,0), Stone.EMPTY)
        self.assertEqual(result.captures, (1,0))
        with self.assertRaisesRegex(GameError, "自杀"):
            self.rules.place(result,0,0)

    def test_multi_stone_capture(self):
        state = setup_state(black=[(0,1),(0,2),(1,0),(2,1),(2,2)], white=[(1,1),(1,2)])
        result = self.rules.place(state,1,3)
        self.assertEqual(result.captures, (2,0))
        self.assertEqual(result.at(1,1), Stone.EMPTY)
        self.assertEqual(result.at(1,2), Stone.EMPTY)

    def test_capture_two_separate_groups(self):
        state = setup_state(black=[(0,0),(0,2),(1,3),(2,0),(2,2)], white=[(0,1),(1,2)])
        # (0,1) also touches the move; its final liberty is (1,1).
        state = replace(state, board=tuple(Stone.BLACK if i == 3 else v for i,v in enumerate(state.board)))
        result = self.rules.place(state,1,1)
        self.assertEqual(result.captures, (2,0))

    def test_capture_is_legal_before_suicide_check(self):
        state = setup_state(black=[(0,2),(1,1),(2,0)], white=[(0,1),(1,0)])
        result = self.rules.place(state,0,0)
        self.assertEqual(result.captures, (2,0))

    def test_group_distinct_liberties(self):
        state = setup_state(black=[(1,1),(1,2),(2,1)])
        group, liberties = self.rules.group(state,state.board,9)
        self.assertEqual(len(group),3)
        self.assertEqual(len(liberties),7)

    def test_ko_from_reachable_game_and_undo_restores_history(self):
        session = GameFactory().create("go",8)
        for row,col in [(0,1),(1,1),(1,0),(0,2),(2,1),(2,2),(7,7),(1,3)]:
            session.apply(Action("move",row,col))
        previous = session.state
        session.apply(Action("move",1,2))
        self.assertEqual(session.state.captures,(1,0))
        with self.assertRaisesRegex(GameError,"超级劫"):
            session.apply(Action("move",1,1))
        session.apply(Action("undo"))
        self.assertEqual(session.state, previous)
        session.apply(Action("move",1,2))  # Discarded branch cannot falsely forbid this.

    def test_superko_checks_older_positions(self):
        state = GameState.initial(8)
        candidate = bytearray(state.board)
        candidate[0] = Stone.BLACK
        state = replace(state, positions=state.positions | {bytes(candidate), bytes([2]*64)})
        with self.assertRaisesRegex(GameError,"超级劫"):
            self.rules.place(state,0,0)

    def test_two_passes_empty_board(self):
        result = self.rules.pass_turn(self.rules.pass_turn(GameState.initial(8)))
        self.assertEqual(result.outcome.winner,Stone.WHITE)
        self.assertEqual((result.outcome.black_score,result.outcome.white_score),(0,7.5))

    def test_move_resets_pass_count(self):
        state = self.rules.pass_turn(GameState.initial(8))
        state = self.rules.place(state,0,0)
        self.assertEqual(state.passes,0)
        self.assertIsNone(self.rules.pass_turn(state).outcome)

    def test_area_territory_neutral_and_komi(self):
        state = setup_state(black=[(0,1),(1,0)], white=[(7,7)])
        outcome = self.rules.score(state)
        # Corner (0,0) is Black territory; the large mixed-border region is neutral.
        self.assertEqual((outcome.black_score,outcome.white_score),(3,8.5))

    def test_all_empty_region_has_no_owner(self):
        outcome = self.rules.score(GameState.initial(19))
        self.assertEqual(outcome.black_score,0)
        self.assertEqual(outcome.white_score,7.5)

    def test_no_legal_points_triggers_automatic_scoring(self):
        # A single black group has its sole liberty at (0,0); filling it is suicide.
        state = setup_state(black=[(r,c) for r in range(8) for c in range(8) if (r,c)!=(0,0)])
        self.assertFalse(self.rules.has_legal_move(state,Stone.BLACK))
        self.assertTrue(self.rules.has_legal_move(state,Stone.WHITE))  # White can capture it.
        # Exercise automatic termination with a constructed legal-move predicate.
        from unittest.mock import patch
        with patch.object(self.rules,"has_legal_move",return_value=False):
            result = self.rules.place(GameState.initial(8),0,0)
        self.assertIn("双方无合法落点",result.outcome.reason)


class SessionTests(unittest.TestCase):
    def test_sizes_and_factory_reuses_rules(self):
        factory = GameFactory()
        for size in (8,19):
            self.assertEqual(factory.create("go",size).state.size,size)
        for size in (7,20,True,8.0,"8"):
            with self.subTest(size=size),self.assertRaises(GameError):
                factory.create("go",size)
        self.assertIs(factory.create("go",8).rules,factory.create("go",19).rules)
        with self.assertRaises(GameError):
            factory.create("chess",8)

    def test_undo_pass_and_capture(self):
        session = GameFactory().create("go",8)
        for point in ((0,1),(0,0)):
            session.apply(Action("move",*point))
        prior = session.state
        session.apply(Action("move",1,0))
        session.apply(Action("undo"))
        self.assertEqual(session.state,prior)
        session.apply(Action("pass"))
        session.undo()
        self.assertEqual(session.state,prior)
        self.assertEqual(session.events[-1],Action("undo"))

    def test_undo_limit_cannot_be_undone(self):
        session = GameFactory().create("gomoku",8)
        with self.assertRaises(GameError):
            session.apply(Action("undo"))
        for _ in range(3):
            session.apply(Action("move",0,0))
            session.apply(Action("undo"))
        self.assertEqual(session.undo_used,[0,3])
        session.apply(Action("move",0,0))
        before = session.summary()
        with self.assertRaisesRegex(GameError,"3 次"):
            session.apply(Action("undo"))
        self.assertEqual(session.summary(),before)

    def test_resign_both_games_and_terminal_rejection(self):
        for kind in ("go","gomoku"):
            with self.subTest(kind=kind):
                session = GameFactory().create(kind,8)
                session.apply(Action("resign"))
                self.assertEqual(session.state.outcome.winner,Stone.WHITE)
                for action in (Action("move",0,0),Action("pass"),Action("undo"),Action("resign")):
                    with self.assertRaises(GameError):
                        session.apply(action)

    def test_start_restart_lifecycle(self):
        service = GameService()
        service.start("go",19)
        service.apply(Action("move",0,0))
        with self.assertRaises(GameError):
            service.start("gomoku",8)
        service.restart()
        self.assertEqual(service.session.state,GameState.initial(19))
        service.apply(Action("resign"))
        service.start("gomoku",8)
        self.assertEqual(service.session.kind,"gomoku")


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/"中文 存档.json"
        self.service = GameService()
        self.service.start("go",8)
        for action in (Action("move",0,1),Action("move",0,0),Action("move",1,0),Action("undo"),
                       Action("move",1,0),Action("pass")):
            self.service.apply(action)
        self.service.save(str(self.path))

    def mutate(self, change):
        data = json.loads(self.path.read_text(encoding="utf-8"))
        change(data)
        self.path.write_text(json.dumps(data),encoding="utf-8")

    def test_roundtrip_preserves_state_history_ko_and_usage(self):
        source = self.service.session
        loaded = self.service.repository.load(str(self.path))
        self.assertEqual(loaded.state,source.state)
        self.assertEqual(loaded.history,source.history)
        self.assertEqual(loaded.events,source.events)
        self.assertEqual(loaded.undo_used,source.undo_used)
        loaded.apply(Action("undo"))
        source.apply(Action("undo"))
        self.assertEqual(loaded.summary(),source.summary())

    def test_ended_games_roundtrip(self):
        self.service.apply(Action("pass"))
        self.service.save(str(self.path))
        self.assertEqual(self.service.repository.load(str(self.path)).state,self.service.session.state)

    def test_corrupt_json_preserves_current_game(self):
        original = self.service.session
        self.path.write_text('{"bad":',encoding="utf-8")
        with self.assertRaises(GameError):
            self.service.load(str(self.path))
        self.assertIs(self.service.session,original)

    def test_tampered_board_and_wrong_boolean_rejected(self):
        self.mutate(lambda data: data["state"]["board"].__setitem__(0,True))
        with self.assertRaises(GameError):
            self.service.load(str(self.path))

    def test_illegal_replay_rejected(self):
        self.mutate(lambda data: data["events"][1].update(row=0,col=1))
        with self.assertRaises(GameError):
            self.service.load(str(self.path))

    def test_duplicate_keys_rejected(self):
        self.path.write_text('{"version":1,"version":1}',encoding="utf-8")
        with self.assertRaises(GameError):
            self.service.load(str(self.path))

    def test_unknown_schema_fields_version_size_and_action(self):
        original = self.path.read_text(encoding="utf-8")
        for change in (lambda d:d.update(version=True), lambda d:d.update(version=2),
                       lambda d:d.update(size=7), lambda d:d.update(extra=0),
                       lambda d:d.update(events=[{"kind":"move","row":True,"col":1}]),
                       lambda d:d.update(events=[{"kind":"pass","row":0,"col":None}]),
                       lambda d:d.update(events=[{"kind":"eval","row":None,"col":None}])):
            self.path.write_text(original,encoding="utf-8")
            self.mutate(change)
            with self.subTest(change=change),self.assertRaises(GameError):
                self.service.load(str(self.path))

    def test_oversized_file_and_nonfinite_numbers(self):
        self.path.write_bytes(b" "*(self.service.repository.MAX_BYTES+1))
        with self.assertRaises(GameError):
            self.service.load(str(self.path))
        self.path.write_text('{"version":NaN}',encoding="utf-8")
        with self.assertRaises(GameError):
            self.service.load(str(self.path))

    def test_save_failures_leave_game_and_existing_files_intact(self):
        original = self.service.session
        for path in ("", str(self.path/"missing.json"), str(self.path.parent)):
            with self.subTest(path=path),self.assertRaises(GameError):
                self.service.save(path)
        self.assertIs(self.service.session,original)
        self.assertEqual(list(self.path.parent.glob(".oohw-*.tmp")),[])


class ClientTests(unittest.TestCase):
    def test_invalid_commands_are_feedback(self):
        controller = Controller()
        for command in ("", "???", "start go", "start go eight", "start go 20", "move 1 1", "undo", "restart",
                        "hints maybe", "pass extra", 'save "unterminated', "load", "status extra"):
            with self.subTest(command=command):
                self.assertFalse(controller.execute(command).ok)

    def test_text_hints_toggle_and_help(self):
        controller, view = Controller(), TextView()
        controller.execute("hints off")
        self.assertNotIn("start gomoku 15 /",view.render(controller))
        controller.execute("hints on")
        self.assertIn("start gomoku 15 /",view.render(controller))

    def test_paths_preserve_windows_backslashes(self):
        from unittest.mock import Mock
        service = Mock()
        controller = Controller(service)
        self.assertTrue(controller.execute('save "C:\\中文 目录\\局面.json"').ok)
        service.save.assert_called_once_with("C:\\中文 目录\\局面.json")

    def test_console_full_game_and_eof(self):
        commands = ["hints off","start gomoku 8"]
        for col in range(1,5):
            commands += [f"move 1 {col}",f"move 3 {col}"]
        commands += ["move 1 5","move 2 2","help","quit"]
        output = StringIO()
        self.assertEqual(run(StringIO("\n".join(commands)+"\n"),output),0)
        self.assertIn("黑方获胜",output.getvalue())
        self.assertIn("对局已经结束",output.getvalue())
        self.assertIn("已退出",output.getvalue())
        empty = StringIO()
        self.assertEqual(run(StringIO(""),empty),0)
        self.assertIn("输入结束",empty.getvalue())

    def test_plan_has_required_composite_parts(self):
        def walk(part):
            return {part.kind}.union(*(walk(child) for child in part.children))
        self.assertTrue({"title","board","controls","status","feedback","hints"} <= walk(ViewBuilder().plan()))


if __name__ == "__main__":
    unittest.main()
