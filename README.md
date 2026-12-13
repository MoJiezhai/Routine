# ROUTINE 日常防线 · Windows Demo 0.2 R3

完整解压 ROUTINE-0.2-r4-Windows-x64.zip，打开 ROUTINE-0.2-r4 文件夹，双击 ROUTINE-0.2-r4.exe。请保留同目录的 _internal、configs 和 assets。使用 Windows 简体中文字体，建议桌面可用区域至少 1000 × 680。无需安装 Python。首次游玩选择「开始教程」。

## 第一局

1. 点底部「进食」，点击理智圈内的空格子，塔会落在格子中心。每格一座，红色框表示不可放置，预览圆环表示真实占用。按住日常圆环拖向进食，再松开。连上后能量每秒增加。
2. 在附近放下睡眠和锻炼，从进食拖向睡眠，再从睡眠拖向锻炼。睡眠扩大理智圈，锻炼自动攻击范围内的愤怒。点击塔可以查看效率和射程。
3. 选中锻炼按 X，再从日常拖向锻炼，把它插到队首。点锻炼查看输入与输出。断开不会拆除。普通连线会自动补上日常的回路。
4. 放下免费的想象。能量达到 30 时建计划，从日常连向计划。按 P，从计划拖向想象。运行时间后，紫色虚线输送投射动力。
5. 选中想象，点「闭合成日常」。空想象也可以按 C 后连续点它两次。新日常从零开始分配真实动力。
6. 教程里可以主动拆掉已接入的行为演示破缺，等倒计时结束。残骸消失后空出位置，已受伤害保留。教程完成时点「进入无尽生存」会开始独立新局。

## 操作

| 操作 | 按键或手势 |
|---|---|
| 进食、睡眠、锻炼、计划、想象 | 1 到 5 |
| 普通连线 | 直接拖动，或 C 后依次点击起点与终点 |
| 计划投射 | P 后从计划拖向枢纽。点计划可取消投射 |
| 断开、拆除 | 选中后按 X、Delete。拆除需确认，无退款 |
| 取消工具、清除选择 | 右键取消工具，Esc 取消并清除选择 |
| 暂停与继续 | 空格。暂停仍可编辑，失焦自动暂停 |
| 平移、缩放、居中 | 右键拖动、滚轮、Home |
| 查看动力 | 悬停在流带上查看起点、终点与 Motivation。普通链每个行为只有一个后继，紫色投射单独显示。 |
| 声音设置 | F4 或侧栏「声音」。可调整总音量、音乐、音乐短句、警告、游戏音效和界面音量，本次运行内保留 |
| 自我面板、静音、低动效 | Tab、M、F。自我面板右上角切换精确值 |
| 同种子重试、调试信息 | R、F3 |

## 生存规则与试跑参数

无尽模式默认第 20 秒生成第一只愤怒。敌人进入圈内会锁定目标，优先考虑圈外行为。愤怒存活期间每秒触发强化的概率暂设 4%，持续 5 秒，结束后冷却 6 秒。强化不叠加，速度和伤害乘 1.5，攻击间隔除以 1.5。切换状态不改已有攻击截止时间。带红环和感叹号的愤怒正在强化。

同一条链有多处破缺时仅计算一次伤害。枢纽损毁时按失效前的真实与投射动力之和计伤，其他行为使用当前链动力。默认伤害达到 100 才失败。没有日常时，可放置想象再闭合。基础收入暂设每秒 0.5，进食最多额外提供每秒 2。每个未闭合想象占用 4 点理智，无需能量。剩余为零时允许再建一次，超载时无法新增想象。闭合或拆除释放占用。建造半径只看总理智。活力、体能与心境本版仅供查看。

未实现的想象不会吸引愤怒。没有合适目标时愤怒原地停留，全场合计每秒增加约 1.67 伤害，与残骸伤害相加。恢复合法目标后停止直接侵蚀。

在 configs/demo.toml 调参前建议备份。新局读取配置。只保存最近十局诊断记录，优先写入 %LOCALAPPDATA%\RoutineDemo\logs，不可写时尝试游戏目录 logs。没有中途存档。密集摆放时文字和连线可能重叠，可放大查看。

## 资源

节点与愤怒使用程序化图形。音色由 tools/audio/render_instruments.py 离线合成，清单与许可见 assets/audio/manifest.json。Python 许可证见 assets/LICENSE_PYTHON.txt。渲染使用 Pygame 2.6.1，项目与源码见 https://www.pygame.org/ 和 https://pypi.org/project/pygame/2.6.1/ 。

## 源码开发

在源码根目录用 Python 3.12 建立 .venv 并安装 requirements.txt。以下命令使用虚拟环境中的 Python。发布目录仅含运行所需文件。

```powershell
.venv/Scripts/python.exe main.py
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe lab.py --seeds 30 --seconds 180
.venv/Scripts/python.exe lab.py --bench
.venv/Scripts/python.exe lab.py --replay <日志文件路径>
.venv/Scripts/python.exe art_lab.py --scene combat --headless
.venv/Scripts/python.exe audio_lab.py --scene network --headless --bars 16
./build.ps1
```

音乐以 72 BPM、四拍子和 D Dorian 调式为基础。回路决定脉冲，进食驱动拨弦，睡眠加入音垫。想象和投射使用玻璃音色。当前小节中段会冻结下一小节的音乐参数，操作提示和战斗音效即时播放。暂停冻结背景乐，失焦自动暂停。F3 可查看小节、迟到丢弃、通道丢弃和展示事件溢出次数。

实验室默认输出 reports/v02。去掉 --headless 进入交互预览，空格暂停，R 重置，S 导出。美术实验室左右单步，F 低动效，滚轮缩放。音频实验室右方向键切场景，数字 1 至 7 静音声部，Shift 加数字独奏，0 恢复全部。F1 至 F7 单独试听音色，Tab 轮流试听事件音效。configs 下的 visual、audio、music 分别配置配色、混音和音乐语法。无可用设备时自动静音。

专项验证示例

```powershell
.venv/Scripts/python.exe art_lab.py --scene dense --bench --live --scale 42 --headless
.venv/Scripts/python.exe art_lab.py --scene combat --matrix --headless
.venv/Scripts/python.exe media_bench.py --fast
```

美术场景有 gallery、network、combat、dense、interaction、self、overload 和 mixer。音频场景有 gallery、rhythm、harmony、network、stinger、collapse、dense 和 transition。实验室使用合成夹具。音频离线导出包含立体声 WAV、音符和小节元数据。

lab.py 支持 --seed、--scenario、--config 和 --out。重放要求同版本、同配置。build.ps1 将重新生成 dist/ROUTINE-0.2-r4 与压缩包，修改过的发布配置请先备份。
