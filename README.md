# ROUTINE 日常防线 · Windows Demo 0.1

完整解压 ROUTINE-Windows-x64.zip，打开 ROUTINE 文件夹，双击 ROUTINE.exe。请保留同目录的 _internal、configs 和 assets。使用 Windows 简体中文字体，建议桌面可用区域至少 1000 × 680。无需安装 Python。首次游玩选择「开始教程」。

## 第一局

1. 点底部「进食」，在绿色理智圈内空地放下。按住日常圆环拖向进食，再松开。连上后能量每秒增加。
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
| 平移、缩放、居中 | 中键拖动、滚轮、Home |
| 同种子重试、调试信息 | R、F3 |

## 生存规则与试跑参数

无尽模式默认第 20 秒生成第一只愤怒。敌人进入圈内会锁定目标，优先考虑圈外行为。愤怒存活期间每秒触发强化的概率暂设 4%，持续 5 秒，结束后冷却 6 秒。强化不叠加，速度和伤害乘 1.5，攻击间隔除以 1.5。切换状态不改已有攻击截止时间。带红环和感叹号的愤怒正在强化。

同一条链有多处破缺时仅计算一次伤害。枢纽损毁时按失效前的真实与投射动力之和计伤，其他行为使用当前链动力。默认伤害达到 100 才失败。没有日常时，可放置想象再闭合。能量不足且没有进食时可能无法恢复生产，可重新开始。免费建造不设数量上限。

在 configs/demo.toml 调参前建议备份。新局读取配置。只保存最近十局诊断记录，优先写入 %LOCALAPPDATA%\RoutineDemo\logs，不可写时尝试游戏目录 logs。没有中途存档。密集摆放时文字和连线可能重叠，可放大查看。

## 资源

愤怒图案由 OpenMoji 15.1.0 的 U+1F621 彩色 SVG 转为 PNG。署名和 CC BY-SA 4.0 许可见 assets/CREDITS.txt 与 assets/LICENSE.txt。Python 许可证见 assets/LICENSE_PYTHON.txt。渲染使用 Pygame 2.6.1，项目与源码见 https://www.pygame.org/ 和 https://pypi.org/project/pygame/2.6.1/ 。

## 源码开发

在源码根目录用 Python 3.12 建立 .venv 并安装 requirements.txt。以下命令使用虚拟环境中的 Python。发布目录仅含运行所需文件。

```powershell
.venv/Scripts/python.exe main.py
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe lab.py --seeds 30 --seconds 180
.venv/Scripts/python.exe lab.py --bench
.venv/Scripts/python.exe lab.py --replay <日志文件路径>
./build.ps1
```

lab.py 支持 --seed、--scenario、--config 和 --out。重放要求同版本、同配置。build.ps1 将重新生成 dist/ROUTINE 与压缩包，修改过的发布配置请先备份。
