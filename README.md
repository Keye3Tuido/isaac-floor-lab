# Isaac Floor Lab

《以撒的结合》楼层生成研究工具：**独立 Python 生成地图，原生 x86 验证**。提供逐次拓扑尝试、房间配置、独立随机流、原始描述符、条件输入校验与游戏原生小地图图标。

## 当前边界

这是仍在逆向中的研究版本，不是“全 DLC 所有分支均已完成”的生成器。

- 独立实现包含普通拓扑、特殊房、秘密房／超隐／究极隐藏房、Boss 池、替代路线任务房间、Greed 专用资源库、Blue Womb、Home 与挑战分派；原生 x86 用于逐项差分，不代替独立生成。
- 普通生成使用 43 个楼层／变体作为基础矩阵，另跑直接条件族、全部普通挑战、Challenge 44、Greed／Greedier、Blue Womb／Home 和任务支路。43 不是游戏中全部楼层或全部条件组合；实际通过数量以 `verification/summary.json` 为准。
- 商店升级成就 151–154 与特殊存档分支已接入自动推导，保留原始升级位覆盖模式。手持／吞下／历史饰品的通用状态已用 9 组原生函数调用验证；全部饰品的特殊跨效果仍未穷尽。
- 成就 635「A Strange Door」控制 Depths II 的入口阻挡格及后半章 Fool Room 替换；挑战还读取挑战记录的角色类型。普通 XL 不会无条件触发这些规则。成就 390「The Forgotten」解锁 Dark Room 的 variant 3–9 Grave Room 池，未解锁时固定 variant 3。
- 挑战 1 号玩家的初始角色、资源、普通／固有道具与饰品默认按 `players.xml` 和 `challenges.xml` 自动应用，可手动覆盖或恢复。小 Boss 历史可按控制台楼层路线逐层重放，包含后来失败的拓扑尝试；逐层临时道具／资源变化、多人第二物品组的自动分配、房间实体／掉落物初始化和 Repentance 旧版本地址表仍未全部完成。
- 完整网页生成验证针对工作副本的 `Repentance+ v1.9.7.20.J514`。另已独立定位 `Repentance v1.7.9b.J835` 的普通生成、拓扑、房间写入、房间配置与 Boss 池候选地址，旧版原生拓扑通过 69 组差分；这不代表旧版完整楼层已接入，网页版本选项仍保持禁用。所有结果都显示对应二进制版本与 SHA-256，不同版本绝不复用地址。

## 克隆与安装

需要 Windows、Python 3.11+、Node.js 20+，以及你合法拥有的游戏文件。仓库不包含 `isaac-ng.exe`、房间 STB、图集或游戏存档。

```bash
git clone https://github.com/Keye3Tuido/isaac-floor-lab.git
cd isaac-floor-lab
python -m pip install -r requirements-reverse.txt
cd app
npm ci
npm run build
```

## 配置本机游戏资源

以下路径必须按你的安装位置替换：

```bash
cd ..  # 仓库根目录
python scripts/configure_local.py \
  --exe "D:\\Games\\The Binding of Isaac Repentance\\isaac-ng.exe" \
  --resources "D:\\Games\\The Binding of Isaac Repentance\\resources" \
  --metadata "D:\\Games\\The Binding of Isaac Repentance\\resources" \
  --icons "D:\\Games\\The Binding of Isaac Repentance\\resources-dlc3\\gfx\\ui\\minimap_icons.png" \
  --curse-icons "D:\\Games\\The Binding of Isaac Repentance\\resources-dlc3\\gfx\\ui\\hudstats2.png"
python scripts/prepare_catalog.py
```

- `--resources` 指向包含 `rooms/` 和 `bosspools.xml` 的目录；普通及 Greed 房间库均从该目录读取。
- `--metadata` 指向包含 `items.xml`、`achievements.xml`、`challenges.xml`、`players.xml` 的目录，用于 ID 与名称检索。
- `--icons` 是原生小地图图集，供网页显示房间和资源图标。没有配置时页面会明确标记图标缺失，不使用字母冒充。
- `--curse-icons` 是原生 `hudstats2.png`，网页按 `hudstats2.anm2` 的裁剪坐标显示八种诅咒自身的 HUD 图标，不再借用咒诅房图标。
- 配置只写入被忽略的 `.local/config.json`、`.local/catalog/`、`app/public/minimap_icons.png` 与 `app/public/hudstats2.png`。不要提交这些本机文件。
- 没有 EXE 时，已支持的独立生成仍可运行，但原生验证显示“不可用”，不会显示“通过”。

如果你使用解包后的资源目录或本地资源归档，也可以传 `--reference-resources <目录>`。`prepare_catalog.py` 只读取本地文件，不要求上传游戏内容。

## 启动

```bash
cd app
npm run dev -- --host 127.0.0.1 --port 7100
```

打开 `http://127.0.0.1:7100/`。修改条件后会自动派生与验证，也可点击“生成并验证”立即执行。页面只展示统一地图、生成过程与校验状态，不提供独立生成或原生验证的模式切换；内部仍固定由独立实现生成、原生 x86 验证。

## 条件输入

- 种子支持带校验位的 8 位游戏种子、十进制或 `0x` 开头的 32 位数值；负数与越界值会被拒绝。
- 楼层使用原生控制台编号：无后缀及 `a/b/c/d` 分别对应内部类型 `0/1/2/4/5`，例如 `1、1a、1b、1c、1d`。目录列出 45 个游戏楼层编号并拦截无效组合；内部实验类型不会冒充控制台楼层。
- 难度支持 Normal、Hard、Greed、Greedier、Challenge；挑战有独立编号、名称和目录校验。选择挑战后自动应用原生初始角色、生命／金币覆盖、普通与固有道具、主动道具及饰品，可继续手动修改或一键恢复。
- 角色使用 0–40 的原生记录，支持 1–4 名玩家。每位玩家有独立角色、资源、道具、饰品与金色标记；可一键应用 `players.xml` 中的角色初始血量、资源和物品，再继续自定义。
- 道具与饰品检索保留完整原生 ID／名称／图标目录，但只允许添加已验证影响地图生成的项目；其他项目明确显示“不影响楼层生成”。挑战或角色自动初始状态中的非相关物品会保留并标注，不会静默删除。主动槽仅开放无与 Bible（33）两个生成条件，其他挑战初始主动道具只读保留。
- 成就默认启用 21 个生成相关项、默认折叠；点击“编辑成就”打开可键盘关闭的网格窗口，每页 50 个，支持搜索和逐个启停。搜索其余成就时会显示“不影响楼层生成”并禁用勾选，不再把 637 个成就全部当成地图条件。
- 当前相关性目录包含 11 个道具、10 个饰品和 21 个成就，定义在 `simulator/generation_effects.py`，由原生查询 census 和逐项差分支持。普通宝箱房的 Golden Horse Shoe／Pay To Win、Knife Piece 1 的秘密入口与两个压力板房、Devil’s Crown 的 `0x800` 描述符标记、Blue Womb 的 Bible 商店均有专项原生回归。
- 第 7／8 层商店查询 Silver Dollar（110），宝箱房查询 Bloody Crown（111）；Sheol／Cathedral 分支分别查询 Wicked Crown（161）与 Holy Crown（155）。这些不是同名成就，成就全解锁也不会代替饰品。
- 图书馆子类型复用商店升级状态，取模范围为最高有效升级位＋1。“本局已拾取过书籍”使用独立原生状态位 8，影响补充放置判定，不等于持有某一本书。
- 彩蛋是独立特殊规则，支持多选、名称解析、两两组合禁用及当前集合的 `CanAddSeedEffect` 检查，不覆盖普通生成种子。未实现或冲突项会置灰。
- 诅咒可选择自动推演或强制覆盖，使用 `hudstats2` 中各诅咒自己的 HUD 图标。商店升级默认根据成就 151–154、人数及特殊存档分支推导，也可手动覆盖原始升级位；页面显示实时推导值、生成后的原生掩码和最终商店配置。
- 历史、联机与任务状态使用中文说明。成就 406 控制星象房解锁，成就 635 控制奇异之门相关地图规则；已见 Boss 按楼层列出候选、原生 ID 与肖像，默认根据已访问楼层推断。小 Boss 历史默认按实际控制台楼层路线逐层独立重放，累计所有成功放置事件（包括后来失败的拓扑尝试），再进入当前层做原生输入与输出核对；也可切换为手动位图覆盖。路线可使用 `1 2b 3b` 这样的编号，非法顺序和无效楼层会被拒绝。逐层临时道具、资源和解锁变化仍需手动补充。玩家不可直接获得的 Boss 池 RNG 不提供伪造的手动覆盖入口。

## 验证

```bash
python simulator/test_seeds.py
python simulator/test_topology.py
python simulator/test_floor.py
python analysis/verify_condition_cases.py
python analysis/verify_generation_effect_cases.py
python analysis/verify_floor_matrix.py --output results/floor_matrix_full_trace.json
python analysis/verify_challenge_ordinary.py --seeds 1,2
python analysis/verify_challenge_setup.py
python analysis/verify_challenge44.py --count 20
python analysis/verify_miniboss_history.py
python analysis/verify_miniboss_replay.py
python analysis/verify_greed_conditions.py
python analysis/verify_special_independent.py
python analysis/verify_quest_independent.py --count 2
python analysis/verify_special_dispatch.py
python analysis/verify_trinket_functions.py
python analysis/verify_derived_states.py
python analysis/verify_special_room_gates.py
python analysis/verify_console_stages.py
python analysis/verify_icon_catalog.py
cd app
node scripts/verify-current.mjs
```

`verify-current.mjs` 需要本机 Edge，也可用 `ISAAC_CHROMIUM_PATH` 指定 Chromium。测试前先在 7100 端口启动开发服务。浏览器检查涵盖控制台楼层编号、`1b` 的原生一致生成、第 8 层特殊房门控、每页 50 个成就的网格与单选状态、多人添加删除、手持／吞下／历史饰品、真实诅咒 HUD 裁剪帧、彩蛋冲突置灰、自动小 Boss 路线重放、统一生成并验证，以及桌面和移动布局。

### 可选：Repentance 旧版拓扑验证

将你合法拥有的 `Repentance v1.7.9b.J835` 程序复制为仓库内的 `binary/repentance/isaac-ng.exe`（该目录已被 Git 忽略），然后运行：

```bash
python analysis/repentance_baseline.py
python analysis/verify_repentance_topology.py
```

这些脚本只使用旧版自己的静态地址与 CRT 跳板。69 组拓扑差分覆盖普通、XL、Void、组合和受限房型；完整旧版特殊房、房间库、玩家状态及网页生成仍待接入。

## 目录

- `simulator/`：独立拓扑、房间选择、Boss、种子、诅咒与本地资源配置。
- `analysis/`：x86 运行与插桩、逐项差分、目录、派生条件、原生彩蛋校验、JSON API。
- `app/`：React + TypeScript + Vite 网页与浏览器验证。
- `scripts/`：本机资源配置与目录准备。

所有研究代码均在本仓库中。原游戏程序、第三方资源、反汇编参考仓库与本机缓存不属于可再分发的源码依赖。
