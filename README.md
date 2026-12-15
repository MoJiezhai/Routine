# ROUTINE 日常防线 · Windows Demo 0.3.2-R2.1

完整解压 ROUTINE-0.3.2-R2.1-Windows-x64.zip，打开 ROUTINE-0.3.2-R2.1 文件夹，双击 ROUTINE-0.3.2-R2.1.exe。请保留同目录的 _internal、configs 和 assets。使用 Windows 简体中文字体，建议桌面可用区域至少 1000 × 680。无需安装 Python。首次游玩可选择「章节模式」→「序章 / 基础教程」。

## 0.3.2-R2.1 心智工程主义

在主菜单「设置 / 快捷栏」选槽位再点工具，重复选择会交换。序章固定使用默认顺序。偏好独立写入 %LOCALAPPDATA%/RoutineDemo/v03/ui_preferences.json。局内未授权的槽位不会切换到其他工具。行为库按维持、防御、动力、支持分类，滚轮换页。打开行为库时游戏仍运行，可先按空格暂停。

图鉴中的剪影只显示外轮廓，点击已发现的物件查看说明。选中节点后在右栏切换简洁和详细，滚轮或箭头翻看。配件面板打开时战斗和冷却继续，按空格可暂停或继续。点配件槽，再点适配物件可直接装备或替换，卸下单独操作。战场上的情绪仅悬停或选中时显示名称。

运行 .venv/Scripts/python.exe art_lab.py --scene r2 --headless 可导出奖励专项截图。从源码运行 .venv/Scripts/python.exe art_lab.py --scene v032 --headless 导出三档界面、图集和独立实机画面。美术为本项目原创程序化资产，见 assets/art。

永久解锁在局内以通知显示，首通时集中展示新增内容。无尽候选只授予当局权限。点击整张卡片或使用 Tab 选择焦点后按 Enter 确认，存档会保留未选候选。R2 沿用原存档结构，旧回放在餐盘涉及新减益时可能产生不同结果，建议用原版本播放。

## 0.3 章节与无尽构筑

选择「章节模式」→「身材焦虑」，进入第一章第一关。按空格暂停布置，从日常拖到进食，再从进食拖到冥想，最后接锻炼。冥想在底部「行为库 +」中。选中进食，点「配件」装备普通餐盘，逐项缓和进食的关卡减益和情绪效率减益。可提前装备，无减益时不额外增产。默认缓和 65%，与淋浴按剩余强度相乘。配件可重复装在不同节点，每个节点一个槽位。

按 Tab 看自我趋势，保持活力与心情，短暂失衡有宽限。维持满 60 秒后消灭自我否定即可过关。焦虑会在消灭时分裂一代。首次通关永久解锁冥想、普通餐盘和镜子。右侧「图鉴」可查已遇见的情绪。

「无尽构筑」从进食、睡眠和锻炼开始。每 30 游戏秒从已解锁池中选择新权限，候选不足时按实际数量显示。已选内容本局不再出现。配有便利贴的计划可多次按 P 拖动来增删目标。

章节和无尽构筑使用右侧「存档」手动保存，读取后按空格继续。三个槽位共用全局进度，覆盖前保留上一个有效备份。进度位于 %LOCALAPPDATA%\RoutineDemo\v03。规则或内容配置不匹配时拒绝读取，请先备份。调试参数在 configs/v03.toml，修改后重启。序章保留原有教学规则，不提供中途存档。

## 基础教程

1. 点底部「进食」，点击理智圈内的空格子，塔会落在格子中心。每格一座，红色框表示不可放置，预览圆环表示真实占用。按住日常圆环拖向进食，再松开。连上后能量每秒增加。
2. 在附近放下睡眠和锻炼，从进食拖向睡眠，再从睡眠拖向锻炼。睡眠扩大理智圈，锻炼自动攻击范围内的愤怒。点击塔可以查看效率和射程。
3. 选中锻炼按 X，再从日常拖向锻炼，把它插到队首。点锻炼查看输入与输出。断开不会拆除。普通连线会自动补上日常的回路。
4. 放下免费的想象。能量达到 30 时建计划，从日常连向计划。按 P，从计划拖向想象。运行时间后，紫色虚线输送投射动力。
5. 选中想象，点「闭合成日常」。空想象也可以按 C 后连续点它两次。新日常从零开始分配真实动力。
6. 教程里可以主动拆掉已接入的行为演示破缺，等倒计时结束。残骸消失后空出位置，已受伤害保留。教程完成时点「进入第一章 · 身材焦虑」会开始独立新局。

## 操作

| 操作 | 按键或手势 |
|---|---|
| 自定义快捷栏（默认进食、睡眠、锻炼、计划、想象） | 1 到 5 |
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

## 诊断记录

最近十局诊断记录优先写入 %LOCALAPPDATA%\RoutineDemo\logs，不可写时尝试游戏目录 logs。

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

lab.py 支持 --seed、--scenario、--config 和 --out。重放要求同版本、同配置。build.ps1 将重新生成 dist/ROUTINE-0.3.2-R2.1 与压缩包，修改过的发布配置请先备份。
