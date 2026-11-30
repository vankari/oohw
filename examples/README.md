# 快速验收局面

在仓库根目录启动任一客户端，输入以下指令（GUI 使用右侧指令框）：

- `load examples/gomoku-near-win.json`：黑方落 `move 1 5` 即五连获胜。
- `load examples/go-before-capture.json`：黑方 `move 2 1` 提掉 (1,1) 白子；白方尝试 `move 1 1` 被判自杀。
- `load examples/go-ko.json`：黑方 `move 2 3` 提劫；白方 `move 2 2` 的即时回提被拒绝。

所有存档均由实际合法行棋生成，载入时和普通存档一样重放校验，可以继续对局和悔棋。
