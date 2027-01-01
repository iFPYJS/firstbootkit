# FirstBootKit

面向 Windows 10 / Windows 11 装机场景的首次启动自动化部署工具（当前版本：**v5.58**）。把「装驱动、烤机测试、补运行库、收尾清理」直接烤进系统镜像，机器装完系统第一次进桌面就自动跑完。

- **作者主页与完整教程**：[与雨（withrain）](https://withrain.com/)
- **配套使用文章**：[自动部署工具：装完系统自动装驱动、烤机、补运行库（FirstBootKit）](https://withrain.com/posts/auto-deploy-windows-image/)
- **便携烘焙工具介绍**：[FirstBootKit 烘焙便携版：一个 exe 烤好自动部署镜像](https://withrain.com/posts/firstbootkit-bake-portable/)
- **配套装机工具**：DeployPE（PE 下自动分区与释放镜像，见 [DeployPE 教程](https://withrain.com/posts/deploype-auto-install/)）

## 它解决什么问题

装完 Windows 之后，通常还要手动找驱动、补运行库、跑烤机测试、清理临时文件，单台机器还好，批量装机或者经常折腾系统就很耗时间。FirstBootKit 的做法是在装机前把脚本和配置烤进 WIM 镜像：

- 首次进桌面自动识别硬件并静默安装驱动
- 自动进行 CPU 与内存稳定性测试，汇总核心指标
- 自动补齐常用运行库（VC++、DirectX 等，需自行准备对应安装包）
- 部署结束后自动执行收尾清理，减少残留与黑窗干扰
- 内置防重入与异常中断检测，避免重复执行

## 仓库目录说明

本仓库**仅包含核心脚本与文档**，不包含 Windows 系统镜像（`*.wim` / `*.iso`）以及第三方闭源工具二进制文件（`wimlib`、`HWiNFO`、`LHM`、`VcAIO`、`DxSetup` 等）。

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

## 编码与环境提醒

- `.cmd` 文件请保持 **GBK 无 BOM + CRLF** 行尾，裸 LF 在 Windows CMD 中可能直接闪退。
- `.ps1` 文件请保持 **UTF-8 BOM + CRLF** 行尾。
- 使用前请自备合规的 Windows 10 / 11 镜像及所需第三方运行库/硬件检测工具，并在测试机或虚拟机上验证后再用于主力环境。

## 更多内容与交流

更多自托管、Windows 装机、远程唤醒与自动化折腾记录，见主站 **[https://withrain.com](https://withrain.com/)**，有问题也可以去 [留言板](https://withrain.com/guestbook/) 交流。

## 许可

本项目源码采用 MIT 许可证发布，见 `LICENSE`。
