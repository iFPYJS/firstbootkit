# FirstBootKit

面向 Windows 10 / Windows 11 装机场景的自动化部署套件，本仓库同时包含两部分开源源码：

1. **首次启动自动化部署工具（FirstBootKit v5.58，仓库根目录）**：把「装驱动、烤机测试、补运行库、收尾清理」烤进系统镜像，装完系统第一次进桌面自动跑完。
2. **镜像烘焙便携版（v1.6，`portable-baker/` 子目录）**：把「烤镜像」做成薄壳 + 载荷的便携工具，换台机器不用重装 Python 环境，直接给现有 WIM 镜像注入 FirstBootKit。

- **作者主页**：[与雨（withrain）](https://withrain.com/)
- **FirstBootKit 部署教程**：[自动部署工具：装完系统自动装驱动、烤机、补运行库](https://withrain.com/posts/auto-deploy-windows-image/)
- **烘焙便携版教程**：[FirstBootKit 烘焙便携版：一个 exe 烤好自动部署镜像](https://withrain.com/posts/firstbootkit-bake-portable/)
- **配套 PE 自动装机工具**：[DeployPE（GitHub）](https://github.com/iFPYJS/deploype) / [使用教程](https://withrain.com/posts/deploype-auto-install/)

## 一、它解决什么问题

装完 Windows 后，通常还要手动找驱动、补运行库、跑稳定性测试、清理临时文件。单台机器凑合能忍，经常重装或批量装机就很耗时间。FirstBootKit 的做法是在装机前把脚本烤进 WIM 镜像，让系统第一次进桌面时自己把收尾活干完：

- 首次进桌面自动识别硬件并静默安装驱动
- 自动进行 CPU 与内存稳定性测试，汇总核心指标（含频率采样与异常降频判定）
- 自动补齐常用运行库（VC++、DirectX 等，需自行准备对应安装包）
- 收尾阶段自动执行清理，尽量做到无黑窗、无残留
- 内置防重入（`.running` PID 判活）与异常中断恢复提示，避免重复跑或卡死

## 二、项目界面展示

### FirstBootKit 主程序（v5.58）控制台真实输出回放

> 以下两张严格按 `FirstBootOrchestrator.ps1`（`v5.58`）真实的 `WindowTitle`、`Write-Host` 文案、ANSI 配色与框线逐字无副作用回放渲染（仅硬件参数为模拟值，无任何虚构进度条或状态栏）。

| 主运行界面（友情提醒 + 驱动安装 + 并行烤机日志） | 运行数据汇总框与收尾提示（`v5.58`） |
|---|---|
| ![FirstBootKit v5.58 真实控制台输出](https://img.withrain.com/i/2027/01/02/at3ak-0.webp) | ![FirstBootKit v5.58 运行数据汇总框](https://img.withrain.com/i/2027/01/02/at5jj-0.webp) |

### FirstBootKit 实机装机照片（历史实拍）

> 以下为真实装机环境实拍截图（拍摄于 `v5.27`，当前仓库源码已迭代至 `v5.58`）。

| 首次进桌面自动弹出并识别硬件 | 自动调用驱动总裁静默安装驱动 |
|---|---|
| ![FirstBootKit 进桌面自动弹出识别硬件](https://img.withrain.com/i/2026/09/07/vq4pp6-0.webp) | ![FirstBootKit 调用驱动总裁自动安装硬件驱动](https://img.withrain.com/i/2026/09/07/vxcz8u-0.webp) |

| AIDA64 + TM5 并行烤机实拍 | 部署完成与结果汇总实拍 |
|---|---|
| ![FirstBootKit 并行烤机测试实时温度](https://img.withrain.com/i/2026/09/07/vq6zpb-0.webp) | ![FirstBootKit 运行结果汇总框](https://img.withrain.com/i/2026/09/07/vq93k7-0.webp) |

### 烘焙便携版（`portable-baker/`，v1.6）真实界面

> 以下四张基于 `bake_portable_gui.py`（v1.6）真实 GUI 渲染，在纯内存模拟选中 Win11 24H2 镜像状态下截取。

| (1) 源与系统（已识别 Win11 24H2，预览完整） | (2) 模块开关（组件 / 优化项 / 烤机时长） |
|---|---|
| ![烘焙便携版 v1.6 源与系统界面](https://img.withrain.com/i/2027/01/01/12z0r8i-0.webp) | ![烘焙便携版 v1.6 模块开关界面](https://img.withrain.com/i/2027/01/01/12z11cp-0.webp) |

| (4) 确认烘焙（绿字就绪与操作按钮） | 烘焙进行中（72% 进度与组件写入状态） |
|---|---|
| ![烘焙便携版 v1.6 确认烘焙界面](https://img.withrain.com/i/2027/01/01/12z15qh-0.webp) | ![烘焙便携版 v1.6 进度 72% 界面](https://img.withrain.com/i/2027/01/01/12z1blt-0.webp) |

## 三、仓库目录结构

本仓库**仅包含核心源码、脚本与文档**，不包含 Windows 系统镜像（`*.wim` / `*.iso`）、编译后的 `.exe` / `.dll` 以及第三方闭源工具二进制文件（`wimlib`、`HWiNFO`、`LHM`、`VcAIO`、`DxSetup` 等）。

### 根目录：FirstBootKit 部署主线（v5.58）

| 文件 | 说明 |
|---|---|
| `FirstBootOrchestrator.ps1` | 首次启动自动化主调度脚本（版本号真相源 `$ToolVersion`） |
| `SetupComplete.cmd` | Windows OOBE 结束阶段的触发入口 |
| `manual_cleanup.cmd` | 手动清理脚本，用于中断恢复或收尾清理 |
| `popup_dismiss.ps1` | 部署过程中的常见弹窗处理辅助脚本 |
| `bake10.py` / `bake_win11.py` | Win10 / Win11 镜像烘焙脚本 |
| `set_meta5.py` / `set_meta_win11.py` | 镜像元数据写入脚本 |
| `slim_win11.py` | Win11 镜像精简辅助脚本 |
| `gen_cmd.py` | 命令脚本生成辅助工具 |
| `运行烘焙工具.cmd` | 烘焙入口批处理 |

### `portable-baker/`：FirstBootKit 烘焙便携版源码（v1.6）

把烘焙流程做成可携式工具，核心采用「薄壳启动器 + 载荷目录」结构，解决带 tkinter 的 PyInstaller 单文件启动过慢的问题。

| 文件 / 目录 | 说明 |
|---|---|
| `bake_portable_gui.py` | 便携版 GUI 主界面 |
| `portable_boot.py` / `portable_common.py` / `portable_ui.py` | 启动引导、公共逻辑与界面组件 |
| `pack.py` / `payload_MANIFEST.txt` | 载荷打包脚本与文件清单 |
| `assets_src/firpe_bake_tool_portable.py` | 便携版内置的镜像烘焙核心 |
| `assets_src/FirstBootLauncher.cmd` | 首次启动触发脚本源码 |
| `logo/` | 图标生成与调整脚本（`make_logo.py`、`make_logo2.py`、`tune_flame.py`） |
| `bench_compress.py` / `selftest_boot.py` / `verify_*.py` | 压缩基准、启动自检与各类功能校验脚本 |

## 四、编码与使用提醒

- `.cmd` 文件请保持 **GBK 无 BOM + CRLF** 行尾，裸 LF 在 Windows CMD 中可能直接闪退。
- `.ps1` 文件请保持 **UTF-8 BOM + CRLF** 行尾。
- 实际使用前请自备合规的 Windows 10 / 11 镜像以及所需的第三方运行库和检测工具，并先在虚拟机或备用机上验证。
- 遇到问题或想看更完整的图文步骤，可以去主站 **[https://withrain.com](https://withrain.com/)** 或 [留言板](https://withrain.com/guestbook/) 交流。

## 许可

本项目源码采用 MIT 许可证发布，见 `LICENSE`。
