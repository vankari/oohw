"""Record the actual Tk client on Windows, with repeatable actions and Chinese captions.

Tool dependencies only: pip install imageio-ffmpeg
The game itself has no third-party dependencies. No prerecorded boards are rendered.
"""
import json
from pathlib import Path
import subprocess
import sys
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from boardgames.gui import TkClient


def main():
    import imageio_ffmpeg
    base = Path(__file__).resolve().parents[1]
    target = base / "demo"
    target.mkdir(exist_ok=True)
    work = Path("tmp")
    work.mkdir(exist_ok=True)
    root = tk.Tk()
    app = TkClient(root)
    title = "OOHW Phase 1 Demonstration"
    root.title(title)
    root.geometry("1120x860+35+35")
    caption = tk.StringVar(value="第一阶段功能演示 / 五子棋与围棋\n实际运行图形客户端 · 规则、存档和异常处理")
    tk.Label(root, textvariable=caption, bg="#0c1720", fg="#f5dfab", font=("Microsoft YaHei UI",14),
             justify="left", anchor="w", padx=20, pady=10).pack(side="bottom",fill="x")
    root.update()
    log = (work/"recording.log").open("w",encoding="utf-8")
    width, height = root.winfo_width(), root.winfo_height()
    ffmpeg = subprocess.Popen([
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "warning",
        "-f", "gdigrab", "-framerate", "12", "-draw_mouse", "0", "-i", f"title={title}",
        "-vf", f"crop={width}:{height}:0:0", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-y",
        str(target/"phase1-demo.mp4")],stdin=subprocess.PIPE,stdout=log,stderr=log)
    records = []
    failures = []
    root.report_callback_exception = lambda kind,value,tb: failures.append(f"callback: {value}")

    def command(text, expected=True):
        app.command.set(text)
        app.buttons["execute"].invoke()
        good = app.feedback.get().startswith("✓")
        records.append({"command":text,"expected_ok":expected,"actual_ok":good,
                        "feedback":app.feedback.get(), "state":app.controller.service.session.summary()
                        if app.controller.service.session else None})
        if good != expected:
            failures.append(text)

    def click(row,col):
        _,step,x0,y0 = app.geometry()
        app.canvas.event_generate("<Button-1>",x=round(x0+(col-1)*step),y=round(y0+(row-1)*step))
        records.append({"mouse_move":[row,col],"feedback":app.feedback.get()})

    def start(kind,size):
        app.kind.set(kind)
        app.size.set(str(size))
        app.buttons["start"].invoke()

    def schedule(seconds, text, callback):
        def execute():
            caption.set(text)
            callback()
        root.after(int(seconds*1000),execute)

    schedule(5,"01 / 输入检查\n棋盘仅允许 8–19 路，错误输入不创建对局。",lambda:command("start gomoku 7",False))
    schedule(10,"02 / 五子棋双人对战\n选择 8 路棋盘，黑方先行；鼠标点击交叉点落子。",lambda:start("五子棋",8))
    schedule(14,"02 / 交替落子与非法占位\n黑色棋子代表黑方；最后落点以小圆点标记。",lambda:click(1,1))
    schedule(18,"02 / 交替落子与非法占位\n重复落在已有棋子的交叉点会失败，仍轮到白方。",lambda:command("move 1 1",False))
    for sec,cmd in ((22,"move 3 1"),(25,"move 1 2"),(28,"move 3 2")):
        schedule(sec,"02 / 双方交替行棋\n按钮、鼠标和指令使用同一套后端规则。",lambda cmd=cmd:command(cmd))
    schedule(32,"03 / 悔棋一步\n恢复上一手完整局面，请求方消耗一次额度，每方每局最多 3 次。",lambda:app.buttons["undo"].invoke())
    schedule(37,"03 / 悔棋后的轮次\n撤销白方上一手后，重新轮到白方落子。",lambda:command("move 3 2"))
    schedule(41,"04 / 保存局面\nUTF-8 JSON 保存动作历史、棋盘、轮次和悔棋额度。",lambda:command(f'save "{work / "五子棋 存档.json"}"'))
    schedule(45,"04 / 保存后继续落子\n随后读取刚才的文件，验证能恢复保存时的局面。",lambda:command("move 1 3"))
    schedule(48,"04 / 保存后继续落子\n现在比存档多出两手棋。",lambda:command("move 3 3"))
    schedule(52,"04 / 读取并覆盖\n多出的棋子消失，轮次和悔棋剩余额度恢复为存档内容。",lambda:command(f'load "{work / "五子棋 存档.json"}"'))
    for sec,cmd in ((58,"move 1 3"),(61,"move 3 3"),(64,"move 1 4"),(67,"move 3 4"),(70,"move 1 5")):
        schedule(sec,"05 / 五子棋自动判胜\n黑方在第一行连成五子时立即获胜。",lambda cmd=cmd:command(cmd))
    schedule(76,"05 / 终局保护\n对局结束后继续落子会被拒绝，可以开始新局。",lambda:command("move 2 2",False))
    schedule(81,"06 / 围棋提子\n开始围棋，先演示角上的提子和禁止自杀。",lambda:start("围棋",8))
    for sec,cmd in ((85,"move 1 2"),(88,"move 1 1"),(91,"move 2 1")):
        schedule(sec,"06 / 围棋提子\n白棋在左上角被黑棋围至无气后移除，黑方提子数增加。",lambda cmd=cmd:command(cmd))
    schedule(97,"06 / 禁止自杀\n白方不能回填无气的左上角；失败操作不改变轮次。",lambda:command("move 1 1",False))
    schedule(103,"07 / 提子也能悔棋\n被提走的白棋恢复，黑方提子数恢复为 0。",lambda:app.buttons["undo"].invoke())
    schedule(109,"07 / 恢复后再次提子\n棋盘、轮次与提子统计一起恢复，之后仍能正常行棋。",lambda:command("move 2 1"))
    schedule(114,"08 / 围棋存读档\n保存包含提子和悔棋额度的对局。",lambda:command(f'save "{work / "围棋存档.json"}"'))
    schedule(119,"08 / 围棋虚着\n白方虚着一次，随后黑方落子会清零连续虚着数。",lambda:app.buttons["pass"].invoke())
    schedule(123,"08 / 落子清零虚着数\n读取存档将同时恢复棋盘、轮次、提子与虚着状态。",lambda:command("move 8 8"))
    schedule(127,"08 / 读取恢复\n右下角新增黑子消失，轮到白方，连续虚着数恢复为 0。",lambda:command(f'load "{work / "围棋存档.json"}"'))
    schedule(133,"09 / 连续虚着与面积计分\n双方均选择不再落子；白棋贴 7.5 目。",lambda:app.buttons["pass"].invoke())
    schedule(138,"09 / 系统判断围棋胜负\n盘上棋子加独占空点；本局黑 64，白 7.5，黑方获胜。",lambda:app.buttons["pass"].invoke())
    schedule(145,"10 / 打劫与全局同形\n创建一个可达的劫形，验证即时回提被拒绝。",lambda:start("围棋",8))
    ko = [(1,2),(2,2),(2,1),(1,3),(3,2),(3,3),(8,8),(2,4)]
    for index,(row,col) in enumerate(ko):
        schedule(149+index*2,"10 / 构造劫形\n黑白双方依次合法落子，未使用预置棋盘。",lambda r=row,c=col:command(f"move {r} {c}"))
    schedule(167,"10 / 黑方提劫\n黑方落在第 2 行第 3 列，提掉第 2 行第 2 列的白子。",lambda:command("move 2 3"))
    schedule(173,"10 / 超级劫检查\n白方立即回提将重现旧局面，系统拒绝且保留原局。",lambda:command("move 2 2",False))
    schedule(180,"11 / 投子认负\n当前行棋的白方认负，系统立即宣布黑方获胜。",lambda:app.buttons["resign"].invoke())
    schedule(186,"12 / 棋盘尺寸与重新开始\n终局后开始 19 路五子棋，验证最大尺寸。",lambda:start("五子棋",19))
    schedule(191,"12 / 重新开始\n重新开始保留棋种与尺寸，清空棋盘并重置悔棋额度。",lambda:app.buttons["restart"].invoke())
    schedule(196,"13 / 提示显隐\n用户可隐藏帮助文字，保留必要的对局状态。",lambda:app.buttons["hints"].invoke())
    schedule(201,"13 / 重新显示提示\n再次点击按钮即可恢复操作说明。",lambda:app.buttons["hints"].invoke())
    schedule(206,"14 / 未知指令反馈\n非法指令返回清楚提示，程序保持运行。",lambda:command("unknown",False))
    schedule(211,"演示结束 / 第一阶段主要功能已展示\n五子棋 · 围棋 · 提子与劫 · 悔棋 · 存读档 · 终局 · 图形交互",lambda:None)

    def finish():
        ffmpeg.communicate(b"q\n",timeout=30)
        log.close()
        (target/"demo-actions.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf-8")
        root.destroy()
    root.after(217000,finish)
    root.mainloop()
    if ffmpeg.returncode or failures:
        raise RuntimeError(f"Recording failed: ffmpeg={ffmpeg.returncode}, assertions={failures}")
    print("Recorded demo/phase1-demo.mp4; expected command results verified.")


if __name__ == "__main__":
    main()
