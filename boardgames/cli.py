"""Interactive console client; streams are injectable for integration tests."""
import sys
from .controller import Controller
from .view import TextView, hints_text


def run(input_stream=None, output_stream=None) -> int:
    source, output = input_stream or sys.stdin, output_stream or sys.stdout
    controller, view = Controller(), TextView()
    print(view.render(controller), file=output)
    try:
        while True:
            print("指令> ", end="", file=output, flush=True)
            line = source.readline()
            if not line:
                print("\n输入结束，已退出。", file=output)
                return 0
            feedback = controller.execute(line)
            print(f"{'成功' if feedback.ok else '错误'}：{feedback.message}", file=output)
            if feedback.quit:
                return 0
            print(view.render(controller), file=output)
            if line.strip().lower() == "help" and not controller.hints:
                print(hints_text(), file=output)
    except KeyboardInterrupt:
        print("\n已中断，退出游戏。", file=output)
        return 0
