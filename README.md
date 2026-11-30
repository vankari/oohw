# 对弈 · 棋类对战平台

面向对象程序设计大作业第一阶段。本地双人五子棋与围棋，提供命令行和 Tkinter 图形界面，共享独立规则后端。

## 运行

Python **3.10+**，游戏与测试不需要第三方包。在本目录运行：

```text
python -m boardgames
python -m boardgames --gui
python -m unittest discover -s tests -v
```

Windows 官方 Python 通常包含 Tkinter。Linux 如缺少 Tkinter，安装发行版的 `python3-tk`；无桌面环境可直接使用命令行。终端若不能显示中文，请使用 UTF-8 终端，或设置 `PYTHONIOENCODING=utf-8`。

## 操作

```text
start gomoku 15              开始五子棋，8–19 路
start go 19                  开始围棋，8–19 路
move 3 4                     第 3 行、第 4 列，坐标从 1 开始
pass                         围棋虚着
undo                         悔棋一步，每方每局最多 3 次
resign                       当前方认负
restart                      重开当前棋种、当前尺寸
save "我的棋局.json"          保存，包括可恢复历史和悔棋额度
load "我的棋局.json"          验证存档后覆盖当前局面
hints off                    隐藏提示，hints on 恢复
status                       刷新局面
help                         显示操作帮助
quit                         退出
```

进行中不能用 `start` 换局，使用 `restart` 重开；结束后可重新选择棋种。CLI 用 `X` 表示黑棋、`O` 表示白棋，黑棋先行。GUI 可点选棋盘交叉点、操作按钮，或在指令框中使用全部指令，最后落点有彩色标记。

## 规则约定

- 五子棋：无禁手自由规则，四个方向连续五子或以上获胜；满盘无胜方则平局。
- 围棋：先提敌子再判己方气，禁止自杀及位置超级劫。连续两次虚着或双方无合法落点时结束；使用面积计分，白贴 7.5 目。按终局盘面计算，不自动裁定死子，虚着前请通过行棋提掉死子。
- 悔棋：只限进行中，撤销最近一手落子或虚着；当前请求方消耗一次额度。每方每局 3 次，额度不会因悔棋或读档恢复。撤销分支的同形记录同时撤销。

## 交付材料

- [第一阶段设计文档](docs/design.md)：需求映射、模式、类/函数职责、UML、规则与测试说明。
- [设计文档 PDF](docs/第一阶段设计文档.pdf)：用于提交的打印版本。
- [实际测试记录](docs/test-results.md)。
- [演示视频 MP4](demo/phase1-demo.mp4) 与 [演示脚本](demo/README.md)。

## 结构

```text
boardgames/
  model.py       不可变状态、棋子枚举、动作、终局结果
  rules.py       RuleSet 策略：五子棋和围棋
  session.py     规则工厂、动作执行、备忘录、悔棋额度
  storage.py     原子 JSON 保存、严格解析与动作重放
  service.py     对局生命周期和读档事务
  controller.py  两种客户端共用的指令与反馈
  view.py        建造者/组合式界面声明、文本渲染
  cli.py         控制台客户端
  gui.py         Tkinter Canvas 客户端
tests/           标准库 unittest 回归与集成测试
tools/           录屏和文档导出工具（非游戏运行依赖）
```
