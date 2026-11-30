# 棋类对战平台 · 第一阶段设计文档

仓库：<https://github.com/vankari/oohw>

演示视频：[第一阶段功能演示 MP4](../demo/phase1-demo.mp4)，时长约 3 分 37 秒，含中文字幕。

## 1. 需求与实现范围

第一阶段实现五子棋、围棋的本地双人对战，黑棋先行，棋盘边长为 8–19。包含开始、重新开始、落子、围棋虚着、悔棋、认负、保存和读取、提示显隐，以及所有操作的成功或失败反馈。平台在本地运行，命令行与 Tkinter 图形客户端共享相同的后端和指令分发器。

| 作业要求 | 设计落点 | 验收方式 |
| --- | --- | --- |
| 五子棋四方向五连与满盘平局 | GomokuRules | 四方向胜局、长连和无五连满盘测试 |
| 围棋提子、禁自杀、合法落子 | GoRules | 单子/多子提取、提子后获得气、自杀与打劫测试 |
| 围棋虚着、终局和胜负 | GoRules / GameSession | 连续两次虚着或双方无合法落点，面积计分 |
| 认负立即结束 | GameSession | 任一棋种认负，终局后禁止行棋 |
| 新局、重开、8–19 路 | GameFactory / GameService | 边界和非法尺寸、进行中禁止 start、restart 清空状态 |
| 悔棋及上限 | GameSession + Memento | 每局每方最多 3 次，恢复上一手完整状态 |
| 保存与读取覆盖 | JsonRepository | JSON 重放校验、原子保存、失败保持原局 |
| 后端与客户端分离 | service / cli / gui | 两种客户端调用同一 Controller，不判断棋种规则 |
| 先设计后建造、界面含组件 | ViewBuilder + Composite | 先声明布局，再按声明建立标题、棋盘、状态、提示组件 |
| 提示显隐、错误反馈 | Controller / View | hints on/off；参数、路径、编码、指令异常测试 |
| 可选图形界面 | TkClient / Canvas | 鼠标落子、按钮控制、文件选择、棋盘和棋子绘制 |

## 2. 规则约定

### 五子棋

采用无禁手自由五子棋：横、竖、两条斜线任一方向连续至少五枚同色棋子即胜（包含长连），先检查获胜再检查满盘平局。黑白轮流落在空交叉点，不支持虚着。

### 围棋

采用面积法：每方分数 = 盘上该方棋子数 + 仅被该方围住的空点数；白棋贴 7.5 目，所有棋盘尺寸使用同一贴目。混合边界或没有任何棋子边界的空区为中立，不计分。棋盘边缘可作为围空的边界。提子不再额外计分。

落子按“放入棋子 → 移除相邻无气敌方棋块 → 检查己方棋块气 → 全局同形检查”执行。无气的己方落子非法；提子产生气则合法。采用位置超级劫（positional superko），落子后不能重现本局有效历史中任何棋盘；虚着豁免同形限制。撤销的分支不再属于有效同形历史。

连续两次虚着结束，落子使连续虚着数归零；双方都没有合法落点时也自动结束。终局按当前盘面计算面积，死子由玩家在结束前通过行棋提取。

参考：英国围棋协会[规则比较](https://www.britgo.org/rules/compare.html)；Renju International Federation 的[五子棋规则分类](https://www.renju.se/rif/proof/chap5.pdf)。

### 悔棋与生命周期

只有进行中的对局可落子、虚着、悔棋和认负。一次悔棋撤销最近一手（落子或虚着），恢复棋盘、轮次、提子计数、连续虚着、超级劫历史和最后落点。请求悔棋时的当前行棋方消耗一次额度，每方每局 3 次；额度不随状态回滚恢复。保存和读取必须保留已经消耗的额度。新局或重新开始清零额度。终局后可新开不同棋种，进行中用 restart 重开当前棋种和尺寸。

## 3. 分层与面向对象设计

依赖方向为 `客户端 → Controller → GameService → GameSession → RuleSet / GameState`，存储由 JsonRepository 独立承担。领域模块处理对局状态与规则，客户端负责交互，存储模块负责文件访问。

| 模式 | 类与职责 | 选用原因 |
| --- | --- | --- |
| 策略 Strategy | RuleSet、GomokuRules、GoRules | 用同一个 place/pass 接口替换规则，客户端通过统一接口调用各棋种规则 |
| 工厂 Factory | GameFactory | 棋种注册表集中创建对局，复用无状态规则实例 |
| 命令 Command | Action | 不可变动作值对象，供执行、保存与重放统一使用 |
| 备忘录 Memento | GameState、GameSession.history | 使用不可变完整快照恢复棋盘、提子与劫状态 |
| 建造者 Builder | ViewBuilder | 先生成组件布局方案，再交给客户端构造控件 |
| 组合 Composite | ViewPart | 统一表示容器与叶组件，递归构造界面 |

Stone 枚举统一表示空、黑、白三种状态；工厂共享无状态规则策略；GameState 使用不可变元组，快照之间共享未改变的数据。对局实例由 GameService 维护。

单一职责：规则、对局历史、存储、指令解析和界面分别由独立模块承担。开闭原则：注册新的 RuleSet 即可扩展棋种，视图组件和指令层使用公共状态。里氏替换：各规则类遵守合法输入返回新状态、非法输入抛 GameError 的统一契约。接口隔离：RuleSet 提供行棋相关接口，存储和交互由独立接口承担。依赖倒置：GameSession 依赖 RuleSet 抽象，客户端通过服务读取状态并执行操作。

## 4. UML

```mermaid
classDiagram
    class RuleSet {
        <<abstract>>
        +place(state, row, col) GameState
        +pass_turn(state) GameState
    }
    class GomokuRules
    class GoRules {
        +group(board, point) stones, liberties
        +score(state) Outcome
        +has_legal_move(state, player) bool
    }
    class GameState {
        <<immutable>>
        +board: tuple
        +turn: Stone
        +positions: frozenset
        +outcome: Outcome
    }
    class Action {
        <<immutable command>>
        +kind: str
        +row: int
        +col: int
    }
    class GameSession {
        +apply(action)
        +undo()
        +history: list
        +events: list
    }
    class GameFactory {
        +create(kind, size) GameSession
    }
    class JsonRepository {
        +save(session, path)
        +load(path) GameSession
    }
    class GameService
    class Controller {
        +execute(text) Feedback
    }
    class ViewBuilder {
        +plan() ViewPart
    }
    class ViewPart {
        +children: tuple
    }
    class CliClient
    class TkClient
    RuleSet <|-- GomokuRules
    RuleSet <|-- GoRules
    GameSession --> RuleSet
    GameSession *-- GameState
    GameSession *-- Action
    GameFactory --> GameSession
    JsonRepository --> GameFactory : validated replay
    GameService --> GameFactory
    GameService --> JsonRepository
    GameService o-- GameSession
    Controller --> GameService
    CliClient --> Controller
    TkClient --> Controller
    CliClient --> ViewBuilder
    TkClient --> ViewBuilder
    ViewBuilder --> ViewPart
    ViewPart *-- ViewPart
```

```mermaid
sequenceDiagram
    actor Player
    participant Client
    participant Controller
    participant Service
    participant Session
    participant Rules
    Player->>Client: 落子 / 输入 move 2 3
    Client->>Controller: execute("move 2 3")
    Controller->>Service: move(2,3)
    Service->>Session: apply(Action)
    Session->>Rules: place(immutable_state,1,2)
    alt 合法
        Rules-->>Session: 新状态，含提子/终局结果
        Session->>Session: 保存备忘录与事件
        Session-->>Client: Feedback(success=True)
    else 非法
        Rules-->>Controller: GameError
        Controller-->>Client: Feedback(success=False)，原局不变
    end
    Client-->>Player: 刷新棋盘、轮次、结果和反馈
```

## 5. 关键类、算法与接口

| 模块 | 关键接口 | 功能 |
| --- | --- | --- |
| model.py | Stone.other、GameState.initial、GameState.at | 棋子枚举、不可变状态与边界检查 |
| rules.py | GomokuRules.place | 从最后落点双向扫描四条轴，O(N) 判胜 |
| rules.py | GoRules.group / place | 洪泛搜索连通棋块和气；一次落子处理四个相邻棋块 |
| rules.py | GoRules.score | 对每片空连通区域统计边界颜色，O(N²) 面积计分 |
| session.py | GameSession.apply / undo | 执行动作、保存快照、维护不可回退的悔棋额度和事件日志 |
| storage.py | JsonRepository.save / load | 同目录临时文件 + os.replace；加载时严格解析并重放每个事件 |
| service.py | GameService.start / restart / load | 管理生命周期；加载校验成功后才替换当前对局 |
| controller.py | Controller.execute | 统一参数检查、指令分发与结构化反馈，1 起始坐标转换 |
| view.py | ViewBuilder.plan、ViewPart | 明确界面设计阶段，组合标题/棋盘/状态/提示组件 |
| cli.py / gui.py | run / TkClient | 文本渲染、Canvas 棋盘、鼠标映射；不实现棋种规则 |

### 指令协议

| 指令 | 说明 |
| --- | --- |
| start gomoku 15 / start go 19 | 未开始或结束时开始新局 |
| restart | 重开当前棋种和尺寸 |
| move 行 列 | 1 起始交叉点坐标 |
| pass | 围棋虚着 |
| undo / resign | 撤销一手 / 当前方认负 |
| save "路径" / load "路径" | 支持含空格及中文路径 |
| hints on / hints off | 重新显示 / 隐藏操作提示 |
| help / status / quit | 指令说明 / 局面状态 / 退出 |

### 存档与错误策略

存档采用带版本号的 UTF-8 JSON，包含棋种、尺寸、动作日志和派生状态摘要。加载时校验字段、数据类型、文件大小、日志长度、坐标、局面转换、状态摘要和格式版本；通过逐步重放校验交替落子、自杀、超级劫、终局和悔棋额度。存档保留悔棋动作，读取后可以继续悔棋，并保留存档中记录的已用额度。写入失败或读取校验失败时，当前局面保持不变。

客户端负责指令语法和参数数量；后端负责尺寸、合法落子、棋种规则、终局状态、悔棋额度与存档合法性。Controller 将用户操作错误转换为中文反馈。EOF 和 Ctrl+C 用于退出程序。

## 6. 测试输入与输出

### 测试用例

1. `start gomoku 7` → 错误“棋盘大小必须为 8–19”，保持未开始。
2. `start gomoku 8; move 1 1; move 1 1` → 第一手黑棋成功，重复位置失败，仍轮到白棋。
3. 黑棋依次落 (1,1)…(1,5)，白棋交错落 (3,1)…(3,4) → 黑棋五连获胜，后续落子失败。
4. 围棋 `move 1 2; move 1 1; move 2 1` → 黑棋提白棋 (1,1)，提子数为 1；白棋再落 (1,1) 为无气自杀，失败且轮次不变。
5. 围棋 `pass; move 1 1; pass` → 仍进行；再 `pass` → 面积计分终局。
6. 空棋盘围棋 `pass; pass` → 黑 0，白 7.5，白胜；虚着不是超级劫。
7. `undo` 无历史 → 清楚错误；连续消费某方 3 次额度后第 4 次被拒绝，失败不改变状态。
8. 保存含提子/虚着/悔棋的对局，载入新服务 → 棋盘、轮次、历史、提子、劫和额度一致。
9. 将存档一手改成重复位置 / 篡改摘要 / 截断 JSON → 拒绝读取且原局保留。
10. 未知指令、缺参数、多参数、非整数、越界、空路径、不可写路径 → 每项均有失败反馈。

### 测试结果

在 Windows 11、Python 3.13.2、Tkinter 8.6 环境运行 `python -m unittest discover -s tests -v`：38 项测试全部通过（OK）。详细原始输出位于 `docs/test-output.txt`，输入和输出说明位于 `docs/test-results.md`。

| 实际输入或场景 | 实际输出或校验结果 |
| --- | --- |
| start gomoku 7 | 失败：棋盘大小必须为 8–19 的整数；不创建对局 |
| 黑 (1,1)…(1,5)，白交错 (3,1)…(3,4) | 黑方获胜：五子连线；终局后拒绝继续落子 |
| 围棋 (1,2)、(1,1)、(2,1) | (1,1) 白子被提走，黑提子数 1 |
| 白方立即回填 (1,1) | 禁止自杀：该处落子后己方棋块无气；轮次不变 |
| 上述围棋局面连续两次 pass | 黑方获胜；黑 64 / 白 7.5（含贴目 7.5） |
| 空围棋盘 pass、pass | 白方获胜；黑 0 / 白 7.5 |
| 可达劫形中立即回提 | 禁止全局同形（超级劫）：不能重现有效历史局面 |
| 含提子、虚着、悔棋的存档往返 | 棋盘、轮次、提子、有效同形历史、可悔历史和已用额度全部相等 |
| 篡改一手历史为重复占位后读取 | 拒绝读档；原对局对象及状态不变 |
| 同一方第 4 次请求悔棋 | 该方悔棋已达每局 3 次上限 |

图形客户端演示包含鼠标落子、按钮操作、指令输入、棋子区分、主要业务功能和异常反馈。双方无合法落点的自动计分分支采用模拟查询结果进行单元测试。

## 7. 运行与演示

运行环境：Python 3.10+，游戏和自动化测试仅依赖标准库，GUI 需可用的 Tkinter。入口为 `python -m boardgames`（命令行）、`python -m boardgames --gui`（图形界面），测试使用 `python -m unittest discover -s tests -v`。

演示视频涵盖五子棋获胜、围棋提子与不合法落子、悔棋、保存读取、虚着计分、认负、新局和提示显隐，时长约 3 分 37 秒，文件位于 `demo/phase1-demo.mp4`。
