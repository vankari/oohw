"""Tkinter client: widget construction follows the declared component tree."""
import tkinter as tk
from tkinter import filedialog, ttk
from .controller import Controller
from .view import ViewBuilder, hints_text, status_text


class TkClient:
    BG = "#101e2a"
    PANEL = "#192c3a"
    TEXT = "#e9eee9"
    MUTED = "#b0c3c8"
    ACCENT = "#8ed2b2"
    QUICK_HELP = ("点击交叉点落子，坐标从 1 开始。\n黑先白后；每方每局可悔棋 3 次。\n"
                  "围棋：禁自杀、超级劫；白贴 7.5。\n连续两次虚着终局，请先提掉死子。\n"
                  "输入 help 查看全部指令。")

    def __init__(self, root: tk.Tk, controller: Controller | None = None):
        self.root = root
        self.controller = controller or Controller()
        self.root.title("棋类对战平台 | 第一阶段")
        self.root.geometry("1120x800+35+35")
        self.root.minsize(1020, 760)
        self.root.configure(bg=self.BG)
        self.font = ("Microsoft YaHei UI", 10)
        self.feedback = tk.StringVar(value="欢迎。请选择棋种和棋盘大小，然后开始对局。")
        self.status = tk.StringVar()
        self.kind = tk.StringVar(value="五子棋")
        self.size = tk.StringVar(value="15")
        self.command = tk.StringVar()
        self.buttons = {}
        self.logs = []
        self.plan = ViewBuilder().plan()  # Design first, then construct the components.
        self._construct(self.plan, root)
        self.refresh()

    def label(self, parent, text=None, **kwargs):
        options = dict(bg=parent.cget("bg"), fg=self.TEXT, font=self.font,
                       anchor="w", justify="left")
        options.update(kwargs)
        return tk.Label(parent, text=text, **options)

    def button(self, parent, text, command, key=None):
        button = tk.Button(parent, text=text, command=command, bg="#2a4656", fg=self.TEXT,
                           activebackground=self.ACCENT, activeforeground=self.BG,
                           font=self.font, relief="flat", padx=10, pady=6, cursor="hand2")
        if key:
            self.buttons[key] = button
        return button

    def _construct(self, part, parent):
        if part.kind == "root":
            for child in part.children:
                self._construct(child, parent)
        elif part.kind == "title":
            header = tk.Frame(parent, bg=self.BG, padx=24, pady=15)
            header.pack(fill="x")
            tk.Label(header, text="对弈", bg=self.BG, fg=self.ACCENT,
                     font=("Microsoft YaHei UI", 24, "bold")).pack(side="left")
            self.label(header, "    五子棋  /  围棋     ·     本地双人对战").pack(side="left")
        elif part.kind == "body":
            body = tk.Frame(parent, bg=self.BG, padx=18)
            body.pack(fill="both", expand=True, pady=(0, 12))
            for child in part.children:
                self._construct(child, body)
        elif part.kind == "board":
            frame = tk.Frame(parent, bg="#c69b60", padx=6, pady=6)
            frame.pack(side="left", fill="both", expand=True, padx=(0, 16))
            self.canvas = tk.Canvas(frame, bg="#d9b87f", highlightthickness=0,
                                    width=660, height=660, cursor="crosshair")
            self.canvas.pack(fill="both", expand=True)
            self.canvas.bind("<Configure>", lambda event: self.draw_board())
            self.canvas.bind("<Button-1>", self.on_board_click)
        elif part.kind == "sidebar":
            sidebar = tk.Frame(parent, bg=self.PANEL, width=322, padx=16, pady=14)
            sidebar.pack(side="right", fill="y")
            sidebar.pack_propagate(False)
            for child in part.children:
                self._construct(child, sidebar)
        elif part.kind == "controls":
            self._controls(parent)
        elif part.kind == "status":
            self.label(parent, "对局状态", fg=self.ACCENT).pack(fill="x", pady=(12, 5))
            self.label(parent, textvariable=self.status, wraplength=285).pack(fill="x")
        elif part.kind == "feedback":
            self.feedback_label = self.label(parent, textvariable=self.feedback,
                                             wraplength=285, height=3)
            self.feedback_label.pack(fill="x", pady=(9, 2))
            self.log_label = self.label(parent, "", wraplength=285, fg=self.MUTED)
            self.log_label.pack(fill="x", pady=(0, 7))
        elif part.kind == "hints":
            self.hints_label = self.label(parent, self.QUICK_HELP, wraplength=285, fg=self.MUTED,
                                         anchor="nw", font=("Microsoft YaHei UI",9))
            self.hints_label.pack(fill="x", pady=(4, 0))

    def _controls(self, parent):
        self.label(parent, "新对局", fg=self.ACCENT).pack(fill="x", pady=(0, 6))
        row = tk.Frame(parent, bg=self.PANEL)
        row.pack(fill="x")
        ttk.Combobox(row, textvariable=self.kind, values=("五子棋", "围棋"),
                     state="readonly", width=9).pack(side="left", padx=(0, 8))
        ttk.Spinbox(row, from_=8, to=19, textvariable=self.size, width=5).pack(side="left")
        self.label(row, " 路").pack(side="left")
        first = tk.Frame(parent, bg=self.PANEL)
        first.pack(fill="x", pady=8)
        self.button(first, "开始对局", self.start_game, "start").pack(side="left", expand=True, fill="x", padx=(0, 5))
        self.button(first, "重新开始", lambda: self.dispatch("restart"), "restart").pack(side="left", expand=True, fill="x")
        for labels in ((("悔棋一步", "undo"), ("虚着", "pass"), ("认负", "resign")),
                       (("保存", "save"), ("读取", "load"), ("提示显隐", "hints"))):
            row = tk.Frame(parent, bg=self.PANEL)
            row.pack(fill="x", pady=(0, 6))
            for text, command in labels:
                callback = {"save": self.save_dialog, "load": self.load_dialog,
                            "hints": self.toggle_hints}.get(command, lambda cmd=command: self.dispatch(cmd))
                self.button(row, text, callback, command).pack(side="left", expand=True, fill="x", padx=2)
        self.label(parent, "指令输入（也可点击棋盘和按钮）", fg=self.MUTED).pack(fill="x", pady=(8, 4))
        entry = tk.Entry(parent, textvariable=self.command, font=self.font,
                         bg="#e9eee9", fg=self.BG, relief="flat")
        entry.pack(fill="x", ipady=5)
        entry.bind("<Return>", lambda event: self.submit_command())
        self.entry = entry
        self.button(parent, "执行指令", self.submit_command, "execute").pack(fill="x", pady=(5, 0))

    def start_game(self):
        kind = "go" if self.kind.get() == "围棋" else "gomoku"
        self.dispatch(f"start {kind} {self.size.get()}")

    def toggle_hints(self):
        self.dispatch("hints off" if self.controller.hints else "hints on")

    def save_dialog(self):
        path = filedialog.asksaveasfilename(parent=self.root, title="保存当前局面", defaultextension=".json",
                                          filetypes=[("棋局 JSON", "*.json")])
        if path:
            self.dispatch(f'save "{path}"')
        else:
            self.feedback.set("已取消保存。")

    def load_dialog(self):
        path = filedialog.askopenfilename(parent=self.root, title="读取棋局并覆盖当前局面",
                                        filetypes=[("棋局 JSON", "*.json"), ("所有文件", "*.*")])
        if path:
            self.dispatch(f'load "{path}"')
        else:
            self.feedback.set("已取消读取。")

    def submit_command(self):
        command = self.command.get()
        self.command.set("")
        self.dispatch(command)

    def dispatch(self, command: str):
        feedback = self.controller.execute(command)
        self.feedback.set(("✓ " if feedback.ok else "✕ ") + feedback.message)
        self.feedback_label.configure(fg=self.ACCENT if feedback.ok else "#ffb3a6")
        self.logs.append(command)
        self.log_label.configure(text="最近操作\n" + "\n".join(self.logs[-2:]))
        if feedback.quit:
            self.root.destroy()
            return
        self.refresh()
        if command.strip().lower() == "help" and feedback.ok:
            help_window = tk.Toplevel(self.root)
            help_window.title("操作帮助")
            help_window.configure(bg=self.PANEL)
            self.label(help_window, hints_text(), padx=20, pady=20).pack()

    def refresh(self):
        self.status.set(status_text(self.controller))
        self.hints_label.configure(text=self.QUICK_HELP if self.controller.hints else "提示已隐藏；点击“提示显隐”可恢复。")
        session = self.controller.service.session
        if session:
            self.kind.set("围棋" if session.kind == "go" else "五子棋")
            self.size.set(str(session.state.size))
        self.draw_board()

    def geometry(self):
        session = self.controller.service.session
        size = session.state.size if session else 15
        width, height = max(self.canvas.winfo_width(), 200), max(self.canvas.winfo_height(), 200)
        step = (min(width, height) - 72) / (size - 1)
        x0, y0 = (width - step * (size - 1)) / 2, (height - step * (size - 1)) / 2
        return size, step, x0, y0

    def draw_board(self):
        if not hasattr(self, "canvas"):
            return
        canvas = self.canvas
        canvas.delete("all")
        size, step, x0, y0 = self.geometry()
        for index in range(size):
            x, y = x0 + index * step, y0 + index * step
            canvas.create_line(x, y0, x, y0 + (size - 1) * step, fill="#755232")
            canvas.create_line(x0, y, x0 + (size - 1) * step, y, fill="#755232")
            canvas.create_text(x, y0 - 18, text=index + 1, fill="#4b3527", font=("Segoe UI", 9))
            canvas.create_text(x0 - 20, y, text=index + 1, fill="#4b3527", font=("Segoe UI", 9))
        stars = {size // 2}
        if size >= 9:
            stars |= {2 if size < 13 else 3, size - (3 if size < 13 else 4)}
        for row in stars:
            for col in stars:
                x, y = x0 + col * step, y0 + row * step
                canvas.create_oval(x-3, y-3, x+3, y+3, fill="#755232", outline="")
        session = self.controller.service.session
        if not session:
            canvas.create_rectangle(80, 275, max(canvas.winfo_width()-80, 300), 365,
                                    fill="#f4e5c8", outline="")
            canvas.create_text(canvas.winfo_width()/2, 320, text="请选择棋种，开始一局对弈", fill="#4b3527",
                               font=("Microsoft YaHei UI", 17))
            return
        radius = step * .43
        for point, color in enumerate(session.state.board):
            if not color:
                continue
            row, col = divmod(point, size)
            x, y = x0 + col * step, y0 + row * step
            canvas.create_oval(x-radius+2, y-radius+3, x+radius+2, y+radius+3,
                               fill="#9c7a50", outline="")
            fill, outline = ("#1c2229", "#0b1117") if color == 1 else ("#f7f6ee", "#b2afa3")
            canvas.create_oval(x-radius, y-radius, x+radius, y+radius, fill=fill, outline=outline)
            if session.state.last == (row, col):
                canvas.create_oval(x-3, y-3, x+3, y+3, fill="#e8a35b" if color == 1 else "#c35b42", outline="")

    def on_board_click(self, event):
        size, step, x0, y0 = self.geometry()
        row, col = round((event.y-y0)/step), round((event.x-x0)/step)
        if (not 0 <= row < size or not 0 <= col < size or
                abs(event.x-(x0+col*step)) > step*.46 or abs(event.y-(y0+row*step)) > step*.46):
            self.feedback.set("✕ 请点击棋盘交叉点。")
            return
        self.dispatch(f"move {row+1} {col+1}")


def run() -> int:
    root = tk.Tk()
    TkClient(root)
    root.mainloop()
    return 0
