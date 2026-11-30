import argparse


def main():
    parser = argparse.ArgumentParser(description="棋类对战平台：五子棋 / 围棋")
    parser.add_argument("--gui", action="store_true", help="启动 Tkinter 图形界面")
    args = parser.parse_args()
    if args.gui:
        from .gui import run
    else:
        from .cli import run
    return run()


if __name__ == "__main__":
    raise SystemExit(main())
