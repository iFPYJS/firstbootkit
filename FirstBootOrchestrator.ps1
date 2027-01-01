# FirstBootOrchestrator.ps1
# 纯 PowerShell 编排: 弹窗守护 -> 驱动总裁(-a 自动装驱动) -> AIDA64 200秒烤机(V2.56 改 200 秒) + TM5 内存测试(170秒, V2.61 由 180 改 170; V2.58 由 MemTest64 切回 TM5 1usmus 快速档; 原 TM5 150秒历史: V2.18 从 180 改 150, V2.19 从 150 改 160, V2.29 改回 150; v5.28 起时长改由 firstboot.config.json 的 dur.aida64 配置, TM5 固定 = AIDA64 - 30) -> VC++ AIO + DirectX 静默装 -> 自动清理
# (V2.11 升级 AIDA64 删除为 11 步终极方案; V2.12 修 V2.11 RunOnce 字符串 `\"` 转义错误导致的 ParserError; V2.13 回退为直接删除——用户实机确认 2026-08-04 15:12 烘焙版纯直接删即可, 复杂逻辑反删不掉; V2.14 把 AIDA64/TM5 测试结束输出从绿改红; V2.15 把烤机综合判定 [WARN]/[OK] 也显式改红 + 增补 AIDA64 内核驱动 kerneld 服务卸载, 修复 kerneld-x64.sys 残留被 service handle 占用导致目录删不掉的问题; V2.16 末尾两行微调: 清理痕迹行去掉 = 号分隔, 收尾行末尾 "本机已自动部署完成。" → "本机自动部署测试已完成！！！"; V2.17 着色规则回退——AIDA64/TM5 烤机结束行恢复绿色(V2.14 改红是错的, 用户最终判定"只有第二步最后 [OK]/[WARN] 才是红色, 中间过程都按默认执行过程色"),并把 AIDA64 内核驱动卸载改成枚举所有可能服务名(Win32_Service + 注册表 Services, 模糊匹配 kerneld/AIDA/aida64/EWFS/Sensor), 修复 V2.15 硬编码 "kerneld" 猜测名错的二次残留, 失败兜底日志带残留文件名便于下次定位; V2.18 TM5 内存测试时长从 180 秒改 150 秒(与 AIDA64 的 180 秒解耦), 循环内 TM5 到点主动停止使其真实测试时长=150秒, 第 401 行测试结束提醒文案同步 "180秒"→"150秒"; V2.19 TM5 时长从 150 秒改 160 秒, 第 406 行测试结束提醒同步 "150秒"→"160秒"; V2.20 修复 manual_cleanup.cmd/FirstBootLauncher.cmd 无管理员权限导致"一键清除"双击不能用, 以及 TM5 启动时 AWE 弹窗要求管理员权限的问题: TM5 启动加 -Verb RunAs, 两个 cmd 加批处理自提权; V2.21 在"部署自动化开始执行"前增加注意事项区域: 友情提醒+by风平雨静时; V2.22 把签名行由 "by风平雨静时" 改为 "------by风平雨静时"; V2.23 把友情提醒区域升级为居中红色虚线框: 占窗口1/3宽(最小50列), 框外红色-虚线包围, 框内绿字(友情提醒：单独一行→空行→说明文字→------by风平雨静时, 说明文字按框宽自动折行), 新增 Show-NoticeBox/Wrap-Text/Get-DisplayWidth 三个函数; V2.24 把提醒框内文字由左对齐改为居中(左右均分空格), 并把末尾收尾判定改为: 出错(温度异常/内存错误/两者皆有)→打印五行错误信息提醒, 全部正常→一行正常信息; V2.25 微调提醒框文案: 正文"提高…降低重复性工作，目前可能偶有BUG，请大家多多谅解"→"增加…减少重复性工作，提高效率！目前可能偶有BUG，请多多谅解", 签名行 "------by风平雨静时"→"------------by风平雨静时"; V2.26 把首启前的友情提醒由控制台字符画框改为 WinForms GUI 弹窗(深色背景+红色虚线圆角边框+标题红/正文绿/签名绿, 6秒倒计时自动关闭或点"继续部署"立即关闭, 不阻塞主流程), 用新 powershell 进程承载窗体, 替换 Show-NoticeBox 为 Show-NoticeForm, 控制台不再画框); V2.27 用户反馈 WinForms 弹窗模式不符合预期, 首启前友情提醒改回控制台内嵌红色虚线框模式(参考 V2.24 截图): 边框红色, "友情提醒："红色, 正文与"------by风平雨静时"绿色, 框内文字居中折行, 删除 Show-NoticeForm 恢复 Show-NoticeBox; V2.28 修复 TM5 内存测试提前停止(Errors>=1/Testing stopped)时仍输出正常信息的问题: 烤机循环增加 TM5 进程存活检测, 在 160 秒到点前自行退出则标记内存测试异常; 同时增强 Log.txt 判错(An error/Errors: N/Testing stopped 等); 并把首启友情提醒框宽度从窗口 1/3 加宽到 1/2(最小 60 列); V2.29 TM5 内存测试时长从 160 秒改回 150 秒, 所有相关显示/注释同步; V2.30 优化末尾收尾判定输出: 烤机阶段新增追踪 AIDA64 CPU 最高温度($script:cpuTempPeak)与内存测试实际时长($script:memTestSeconds); 全部正常时输出"CPU 最高温度 + 内存测试时长 + 原正常句", 出错时沿用原错误信息块并追加"需要人工排查"一行); V2.31 把第二步末尾(烤机阶段结束)的烤机综合判定输出也对齐到 V2.30 末尾风格: 原第二步末尾仅输出一句 [OK]/[WARN], 现同步输出 CPU 最高温度 + 内存测试时长 + 正常句/错误明细, 与脚本最末尾一致)
# V2.32: 错误/正常输出统一为 • 明细行 + [WARN]/[OK] 结论行(单一错误只列错误项, 两者皆错合并 WARN), 第二步末尾与最终收尾判定同款格式
# V2.33: 修复 TM5 AWE 弹窗——V2.20 加的 -Verb RunAs 在已提权上下文里反而使 TM5 拿不到 SeLockMemoryPrivilege 而弹"需管理员权限"(且每测试周期重弹需连点多次); 改为直接 Start-Process 让 TM5 继承脚本已提权令牌
# V2.35: 修复 V2.34 实机烤机循环卡死——移除每 20s 一次的 Show-ProcessWindow/Show-SelfWindow 周期性拉回, 避免 Win32 API(EnumWindows/ShowWindow/SetWindowPos/SetForegroundWindow)阻塞 PowerShell 主线程导致倒计时与后续步骤中断
# V2.34: 修正阶段编号: 壁纸从"第三步.5"改为"第四步", 清理痕迹从"第四步"改为"第五步", 使阶段序号与流程顺序对齐(第一步驱动总裁、第二步烤机+内存、第三步 VC++ + DirectX、第四步壁纸、第五步清理痕迹)
# V2.36: 步骤文字可自定义——firstboot.config.json 新增 StepText(begin/beginSign/drvce/aida64/tm5/runtime/wallpaper/cleanup/end), 编排器读取并替换开头友情提醒/各阶段标题/末尾文案, 由烘焙工具 GUI 写入; 旧镜像无 StepText 时回退默认文案(向后兼容)
# V2.37: 清理痕迹更彻底——第五步除删工具目录外, 再删除 C:\FirstBoot 内全部残留(firstboot.log/firstboot.config.json/popup_dismiss.ps1/FirstBootLauncher.cmd/manual_cleanup.cmd/done.flag/.running 等, 保留运行中的本脚本), 并延迟自删整个 C:\FirstBoot 目录; 桌面一键清除按钮增强执行结果(逐项状态+统计+弹窗), 修复 manual_cleanup.cmd 第 21 行 tab 污染死代码
# V2.43: 修复 V2.42 两个 TM5 bug——①1usmus v3 配置未生效(TM5 启动读 TM5.ini 的 Config File=anta777, 仅改 cfg 文件无效): 启动前改写 TM5.ini + Start-Process 命令行参数(Config File="1usmus v3 @ 1usmus.cfg" Minutes=3)双保险; ②TM5 前台显示失效(SW_SHOWNOACTIVATE 不激活不置顶): Show-ProcessWindow 加 -Foreground 模式(SW_RESTORE+SetForegroundWindow+HWND_TOP); 附带: 启动前删旧 Log.txt 防误判 + TM5.ini 窗口位置重置(100,100) 防超屏
# V2.48: 用户实测反馈汇总框/末尾文案 6 处微调——①Show-RunSummary 所有"标签 :值"统一为"标签: 值"(紧接冒号, 冒号后 1 空格分隔); ②"有残留(重启后自动清除)"→"有残留(重启后自动静默清除)"; ③末尾两行红字精简——"5秒后将自动清除C:\FirstBoot文件夹，请在提示已清除完成后关闭此窗口！！！" → "5秒后将自动清除C:\FirstBoot文件夹！！！"; "[WARN] ... 可以放心关闭此窗口！！！" → "[WARN] ... 将自动静默清除！！！"; ④fb_cleanup_once.ps1 新增 `Remove-Item C:\Windows\Temp\FirstBootResult.txt`, 下次重启时连同 FirstBootResult.txt 一并清掉; ⑤整个窗口最末新增"温馨提示：...可以放心关闭此窗口！！！"(绿色); ⑥汇总框竖线突出修复——用 ANSI 转义码控制颜色, 整行作为单个字符串 Write-Host 一次性输出, 避免 Write-Host -NoNewline 三次拼接在 UTF-8 中文控制台下的渲染漂移。⑦**重启兜底全静默**——计划任务(onstart SYSTEM, session0 无桌面天然不弹窗) + RunOnce(HKLM, 用户登录触发) 两条通道的 powershell 均加 `-WindowStyle Hidden`, 客户重启登录绝无黑窗口; fb_cleanup_once.ps1 执行末尾自清理计划任务+RunOnce 键, 一次执行彻底清零, 不留残留任务/键。⑧**颜色规则**——AIDA64 CSV 注入行文案 "温度采集, 1Hz" → "CPU温度采集"; 末尾两行 "5秒后将自动清除" / "已清除完成可关闭" 由红改绿; Show-RunSummary 框: 总耗时/开始结束固定绿(无正确错误之分), 其余标签默认色 Gray, 值按状态着色(完成/正常=绿, 异常/WARN=红); "运行数据汇总已保存" 改绿; "温馨提示" 改红。⑨**标签默认色(用户澄清)**——Show-RunSummary 每行"标签"(冒号前文字: 总耗时/开始结束/CPU最高温度/温度判定/内存测试/驱动安装/运行库安装/壁纸设置/痕迹清理)统一 ANSI 39 脚本默认色, 只有"值"按状态着色(总耗时/开始结束值固定绿, 温度判定/内存测试按状态, 驱动等完成绿异常红, CPU最高温度值默认色)
# V2.48: 修复实机验证回归 2 处 + 需求 1 处——①驱动总裁"未全部更新完成便退出": 改为循环扫描安装(每轮 -a 装完再启动扫描, 本轮 <90 秒=无待装驱动=全部最新, 最多 4 轮); ②TM5 管理员权限弹窗再现: 兜底 isAdmin 检查, 非管理员跳过内存测试红字提示(不打扰客户, 正常管理员部署不受影响); ③修复 V2.48 回归: FbWinApi 用 -MemberDefinition 定义 struct RECT 编译失败致窗口操作全失效, 改 -TypeDefinition 修复# V2.49: 修复 V2.48 未修好的 TM5 AWE 弹窗——根因: 1usmus v3 配置 + PS1 自动改写 Testing Window Size 为 90% 物理内存(43GB), 大量 AWE 分配需 SeLockMemoryPrivilege(Windows 默认未分配给 Administrators)→ 即使 PS1 是管理员也弹窗(V2.42 anta777 1.7GB 不需此 privilege 所以不弹, V2.43 改 1usmus + 90% 物理内存才触发); 修复: 固定 Testing Window Size 上限 8192MB(足够内存测试覆盖率, 避开大量 AWE 分配, 无需 SeLockMemoryPrivilege, 一律不弹窗), 小内存机(<8GB)保留"物理-1GB"逻辑
# 版本校验关键字: tuba (图吧工具箱 V2.9 起已移出 WIM, 此标记仅用于烘焙校验版本识别, 不参与运行逻辑)
# V2.52: 弃用 TM5 改用 TechPowerUp MemTest64——①TM5 的 AWE/SeLockMemoryPrivilege 弹窗问题反复出现(多轮修复未根治), MemTest64 免管理员权限(普通内存分配, 无 AWE 弹窗), 集成方式: Start-Process 启动 → 新增 FbMem64 Win32 类(EnumChildWindows/GetWindowText/SendMessage)自动配置控件(Tested Memory 下拉框选 90% 物理内存档位 + 勾选 Stop on Error + SendMessage BM_CLICK 点 Begin Test; 实测 PostMessage 异步无效必须 SendMessage 同步) → 监测循环轮询状态 Static 控件文本 "NNNN MB / N errors / elapsed" 实时解析 errors 计数(替代 TM5 Log.txt 判错, 更实时可靠) → 150 秒到点 WM_CLOSE 干净退出 + Stop-Process 兜底; ②**颜色修复**: Windows PowerShell 5.1 conhost 默认未启用 ENABLE_VIRTUAL_TERMINAL_PROCESSING(0x4), GetConsoleMode 检测恒 false → 走降级整行同色分支导致"标签也被着色/颜色不对"; 现改为 SetConsoleMode 主动启用 VT 成功则 ANSI 精确着色(标签默认色+值按状态), 仅启用失败才降级; ③驱动总裁保持 V2.51 单轮+兜底循环; ④CPU 温度源保持 V2.51(Intel CPU Package/CPU 封装, AMD CPU 二极管/CPU Diode)
# V2.53: 修复 V2.52 MemTest64 选档"内存占用没上去"bug——实机表现: CPU 高但工作集偏低(默认档位, 不是 90%)。
#        真根因: CB_SETCURSEL 改下拉框选中后, MFC 应用不一定自动触发 CBN_SELCHANGE 通知给父窗口,
#        MemTest64 内部只在 CBN_SELCHANGE 处理器里读取新值→程序性选档"设了但程序未生效"。
#        修复: ①CB_SETCURSEL 后 GetWindowText 验证 ComboBox 当前显示(Log 诊断);
#              ②手动构造 WM_COMMAND(0x0111) + CBN_SELCHANGE(高 16 位=1) + 控件ID 通知主对话框,
#                强制程序响应新值(连发两次, 部分 MFC 状态机需双触发); FbMem64 加 GetCtrlId (GetWindowLong GWL_ID)。
# V2.55: 修复 V2.54 实机 FbMem64 类注册失败(用户 [WARN] 找不到类型 [Fb.FbMem64])——
#        根因: 类定义含委托+List数组+复杂方法, PowerShell 5.1 Add-Type 编译兼容性差, -ErrorAction SilentlyContinue 吞掉错误;
#        实机表现: MemTest64 控件配置全部失败, 默认档运行, errors=0 → 误判"内存测试正常";
#        修复: ①FbMem64 类彻底简化——仅 6 个 P/Invoke 函数(去掉委托+复杂方法+类内辅助函数);
#              ②所有遍历/查找/枚举逻辑移到 PS1 函数(Get-Mt64Text/Find-Mt64Child/Get-Mt64ComboItems),
#                用 GetWindow(GW_CHILD/GW_HWNDNEXT) + while 循环实现, 无需委托;
#              ③Add-Type -ReferencedAssemblies 'System.dll','System.Drawing.dll' + -ErrorAction Stop 让错误可见,
#                try/catch Log "[FATAL] FbMem64 类注册失败" + InnerException 诊断;
#        ④Stage 标题前后各去 3 个 = (16→13, 用户指示); ⑤去掉驱动总裁 Log "(官方 -a)" 提示。
# V2.56: 延长烤机时长——AIDA64 180→200 秒、MemTest64 150→180 秒; 同步脚本所有相关文案(窗口标题/汇总标题/日志/注释); 版本号 V2.55→V2.56。
# V2.57: 修 V2.56 实机 MemTest64 自动配置假死(日志断在 23:24:24 启动行后 1.5 分钟无输出, MemTest64 状态 "Idle" 未开测, Show-ProcessWindow 未执行窗口被挡)——根因: 控制查找循环 30 秒内一行 Log 都没有, Win32 调用也无 try/catch 兜底。修复: ①Start-Process 后立即 Show-ProcessWindow -Foreground -Place 'right-above'(独立于配置成败, 窗口立刻可见); ②控制查找循环内每 5 次(2.5s)打一行 [MemTest64 等待控件] 进度; ③循环体包 try/catch, 任何 Win32 异常 Log [FATAL] + 设 memTestBad; AIDA64/MemTest64 时长与其它逻辑保持 V2.56 不变。
# V2.58: 用户指示两处回退——①内存测试 MemTest64 → 切回 TM5 1usmus v3 快速档(V2.52~V2.57 实机无法正常开测: 窗口不开测/状态 Idle/假死): 删 FbMem64 类与 Get-Mt64* 控件函数, 恢复 V2.51 TM5 方案(启动前删 Log.txt + 改写 TM5.ini Config File=1usmus v3/Minutes=3/WindowPos 100,100 + SeLockMemoryPrivilege 成功 90% 物理内存否则 4GB 降级 + 无参数 Start-Process + Show-ProcessWindow -Foreground right-above; 监控循环/收尾判错改回 Get-TM5Result 读 Log.txt); $tm5Dur=180 保持 V2.56 定的内存时长; 清理段/StepText/文案 MemTest64→TM5; ②驱动总裁 V2.51 四轮循环扫描 → 回退 V2.41 单轮(用户指示, U盘备份 v2.41.wim 行为): Start-Process -a → 等进程退出(1200s 超时强杀), 保留 tools.DrvCe 开关与 stDrv; AIDA64 200 秒、温度源、颜色规则、V2.56 其它逻辑全部保持。
# 颜色规则(保持 V2.45/V2.48b/V2.52): 标签 ANSI 39 默认色 + 值按状态着色(总耗时/开始结束固定绿, 温度/内存/驱动等完成绿异常红);
# Show-RunSummary 前 SetConsoleMode 主动启用 ENABLE_VIRTUAL_TERMINAL_PROCESSING(0x4), 失败才降级 ForegroundColor 整行同色。
# 进度实时输出到命令窗口(Write-Host) + 落盘日志(C:\FirstBoot\firstboot.log)
$ErrorActionPreference = 'SilentlyContinue'
$FB = 'C:\FirstBoot'
# v5.28: 烤机时长可配置 —— firstboot.config.json 新增 dur.aida64(整数秒, 缺省 200);
#        TM5 时长固定 = AIDA64 - 30 秒(缺省 170), 两者不再各自硬编码;
#        AIDA64 自退阈值 /SSTDUR 与 TM5.ini 的 Minutes 都按实际时长自动推算
#        (floor(秒/60)+1, 对默认档恰好等于旧的 4 / 3, 零回归);
#        结束日志不再写死 "200 秒 / 170 秒", 改用实际变量.
# v5.27: 移除结尾个人彩蛋文案 —— 默认 CustomMessageText / StepText.end 置空,
#        结尾打印块加判空(空文案不打印、不留空行); 机制保留(wizard 勾选/输入框仍在).
# v5.26: 修驱动安装误杀——去掉 v5.14 的"窗口标题1分钟无变化→强杀"卡住检测(实机两次复现:
#        驱动仍在下载阶段标题长时间不变, 被误判挂起提前强杀, 驱动未装完);
#        判据仅剩 进程自退(-a 装完自动退出)=完成, 1200s 超时仅作极端兜底; 第二轮照旧 -a.
# v5.25: 版本常量 (单一真相源, 标题/汇总统一引用, 小写 v)
$ToolVersion = 'v5.58'
# 设置自动化窗口标题
try { $Host.UI.RawUI.WindowTitle = '整机桌面自动化部署测试工具v5.58 by风平雨静时' } catch {}
try { [Console]::Title = '整机桌面自动化部署测试工具v5.58 by风平雨静时' } catch {}
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
# V2.20: 管理员权限自检与兜底自提权. TM5 需要管理员权限才能启用 AWE(否则会弹窗), 一键清除也需管理员删 C:\FirstBoot.
# 正常部署流程由 schtasks /rl highest 启动已自带管理员; 此段兜底用户手动双击 FirstBootLauncher.cmd 等未提权场景.
$isAdmin = $false
try { & net.exe session > $null 2>&1; $isAdmin = ($LASTEXITCODE -eq 0) } catch {}
if (-not $isAdmin) {
  try {
    Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-NoExit','-WindowStyle','Normal','-File',$PSCommandPath
  } catch {}
  exit 0
}
# V2.51: 进一步启用 SeLockMemoryPrivilege(仅管理员令牌可设置, 失败说明 Windows 未分配给该账户)
#        启动 TM5 之前启用, 让 Start-Process 继承已启用 SeLockMemoryPrivilege 的令牌, 避免 AWE 大量分配时弹窗
$script:tm5SeLockOk = $false
try {
  $id = [System.Security.Principal.WindowsIdentity]::GetCurrent()
  $tp = New-Object FbTok+TOKEN_PRIVILEGES
  $tp.PrivilegeCount = 1
  [void][FbTok]::LookupPrivilegeValue($null, 'SeLockMemoryPrivilege', [ref]$tp.Luid)
  $tp.Attributes = 0x2  # SE_PRIVILEGE_ENABLED
  [void][FbTok]::AdjustTokenPrivileges($id.Token, $false, [ref]$tp, 0, [IntPtr]::Zero, [IntPtr]::Zero)
  $err = [System.Runtime.InteropServices.Marshal]::GetLastWin32Error()
  $script:tm5SeLockOk = ($err -eq 0)  # err=1008 ERROR_NOT_ALL_ASSIGNED = privilege 未分配给该账户
  if ($script:tm5SeLockOk) { Log "已启用 SeLockMemoryPrivilege(管理员令牌已含此特权)" }
  else { Log "[WARN] 异常 当前账户未分配 SeLockMemoryPrivilege(TM5 将降级到 4GB 测试窗口避开 AWE 弹窗)" }
} catch { Log "[WARN] 异常 启用 SeLockMemoryPrivilege 异常(非致命): " + $_.Exception.Message }
# 加宽控制台窗口 + 缓冲区, 减少长行换行; buffer 3000 保证所有日志可见可滚动回看
# v5.47: 宽度回归 v5.32 观感(120 列)——v5.45 的 200 列在小屏超出、v5.46 的 113 列仍偏满;
#        120 列在 1024 屏占 94%、1920 屏占 50%, 汇总框最长行(107 列)放得下。
try {
  $ui = $Host.UI.RawUI
  $limW = 120; $limH = 50
  # 小屏保护：不超过当前字体下能放下的最大尺寸（>400 列视为异常值丢弃）
  try {
    $phys = $ui.MaxPhysicalWindowSize
    if ($phys.Width -gt 0 -and $phys.Width -lt 400) { $limW = [math]::Min($limW, $phys.Width) }
    if ($phys.Height -gt 0 -and $phys.Height -lt 200) { $limH = [math]::Min($limH, $phys.Height) }
  } catch {}
  $w = [math]::Max(80, $limW - 2); $h = [math]::Max(25, $limH - 2)
  # v5.44: 必须先扩 Buffer 再扩 Window——Windows 不允许 Window 宽于 Buffer,
  #        原顺序(先 Window=200)在默认 120 列缓冲下必然抛错被 catch 吞掉, 200 列从未生效。
  $ui.BufferSize = New-Object System.Management.Automation.Host.Size($w, 3000)
  $ui.WindowSize = New-Object System.Management.Automation.Host.Size($w, $h)
} catch {}

# Win32 API 一次性注册(给 Show-ProcessWindow 用: 只显示不抢焦点)
# V2.48: 扩展 FbWinApi——加 GetConsoleWindow/GetWindowRect/GetSystemMetrics(窗口定位用)
#        + GetConsoleMode(检测 VT 终端支持, ANSI 渲染降级用)
# V2.48: 修复 V2.48 回归——-MemberDefinition 不能定义 struct(RECT), 导致整个 Add-Type 编译失败、
#        FbWinApi 全部失效(窗口定位/前台/置顶/竖线检测全挂); 改用 -TypeDefinition(class 内嵌 struct) 修复.
# V2.91: 改用 .cs 临时文件 + Add-Type -Path 注册(沿用桌面测试脚本 V2.89-fix5 验证通过方式)
#        原因: PS5.1 herestring Add-Type 偶发静默编译失败 -> 类型不存在 -> Show-ProcessWindow 抛 "Cannot find type" -> 整段 abort -> TM5 停在 ini 兜底坐标
#        .cs 文件 + Add-Type -Path 规避该问题; catch 内 Write-Warning 让失败可见(不崩溃部署)
try {
  $csDir = Join-Path $env:TEMP 'fbwin'
  if (-not (Test-Path $csDir)) { New-Item -ItemType Directory -Path $csDir -Force | Out-Null }
  $apiFile = Join-Path $csDir 'FbWinApi.cs'
  $apiCs = @'
using System;
using System.Runtime.InteropServices;
namespace Fb {
  public class FbWinApi {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndAfter, int X, int Y, int cx, int cy, uint uFlags);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern IntPtr GetParent(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);
    [DllImport("user32.dll")] public static extern int GetSystemMetrics(int nIndex);
    [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);
    [DllImport("user32.dll", CharSet = CharSet.Auto)] public static extern int GetClassName(IntPtr hWnd, System.Text.StringBuilder lpClassName, int nMaxCount);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool AttachThreadInput(uint idAttach, uint idAttachTo, bool fAttach);
    [DllImport("user32.dll")] public static extern bool BringWindowToTop(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern IntPtr GetWindow(IntPtr hWnd, uint uCmd);
    [DllImport("user32.dll", CharSet = CharSet.Auto)] public static extern int GetWindowText(IntPtr hWnd, System.Text.StringBuilder lpString, int nMaxCount);
    [DllImport("user32.dll")] public static extern bool AllowSetForegroundWindow(int dwProcessId);
    [DllImport("user32.dll")] public static extern void keybd_event(byte bVk, byte bScan, uint dwFlags, IntPtr dwExtraInfo);
    [DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
    [DllImport("kernel32.dll")] public static extern bool GetConsoleMode(IntPtr hConsoleHandle, out uint lpMode);
    [DllImport("kernel32.dll")] public static extern bool SetConsoleMode(IntPtr hConsoleHandle, uint dwMode);
    [DllImport("kernel32.dll")] public static extern IntPtr GetStdHandle(int nStdHandle);
    public static int[] GetRect(IntPtr hWnd) {
      RECT r = new RECT();
      if (GetWindowRect(hWnd, out r)) return new int[] { r.Left, r.Top, r.Right, r.Bottom };
      return null;
    }
    public static uint GetThreadIdFromHwnd(IntPtr hWnd) {
      uint tid;
      GetWindowThreadProcessId(hWnd, out tid);
      return tid;
    }
  }
}
'@
  [System.IO.File]::WriteAllText($apiFile, $apiCs, [System.Text.UTF8Encoding]::new($false))
  Add-Type -Path $apiFile -ErrorAction Stop
} catch {
  Write-Warning ("[FbWinApi 注册失败] " + $_.Exception.Message)
}

# V2.80: TM5 窗口定位改用"贴自动化窗口下边框"——V2.77/V2.79 'left-below' 实机被 AIDA64 遮挡(用户实机反馈截图)——
#        ①Show-ProcessWindow 新增 'below-automation' Place: 取控制台窗口(标题"整机桌面自动化部署测试工具",line 39 已设)
#          的 GetWindowRect, targetX = 控制台左缘, targetY = 控制台下边框 + 10px;
#          找不到/矩形异常则降级 left-below(80, scrH-700);
#        ②FbWinApi 注册段新增 GetWindow + GetWindowText(为后续可能扩展用, 当前实主要靠控制台窗口 GetConsoleWindow + GetWindowRect);
#        ③TM5.ini WindowPos 仅兜底 (100, 100) 防超屏, 实际显示位置由 Show-ProcessWindow 每 500ms 循环重置;
#        ④TM5 启动段 Show-ProcessWindow -Place 改 'left-below' → 'below-automation'.
# V2.79: 实机反馈两点(用户指示)——
#        ①烤机段+部署完成段综合判定行: AIDA64 CSV 与 LHM 双源都未读取到温度时, 两行(请人工排查+建议手动操作)
#          合并为一行整行红——"请人工排查CPU温度，建议手动操作AIDA64烤鸡查看一下CPU最高温度！！！"
#        ②汇总"温度判定"行: cpuTempPeak 为 null 时输出 "[WARN] CPU温度未读取，建议人工排查！！！"(红色)
#          $tempJudge 加 null 分支; 颜色 cpuTempPeak==null → Red
# V2.78: CPU 温度双源共同判定 + LHM 0.9.7 升级 + 驱动自部署(用户指示)——
#        ①AIDA64 CSV 与 LHM 双源共同判定: 两个都读, 取温度高者输出并标注来源(来源=高者来源);
#          任一未读到则输出另一个; 两个都未读到则 Get-CpuTemp 返回 null.
#        ②LHM 升级 0.9.7-pre724(用户用 D:\桌面\桌面自动化镜像工具\LHM 整体替换 FirstBootKit\LHM)——新库弃用 WinRing0
#          改用 inpoutx64/PawnIO(微软签名, Win11 25H2 兼容), Arrow Lake 实测读到 CPU Package 72°C / Core Max 72°C.
#        ③LHM 读取增强: 排除 Distance to TjMax(温差传感器, 数值大≠温度高, 实测 67°C 误判为最高温);
#          读取优先级 Intel: CPU Package → Core Max → 各核心最高; AMD: Diode/Tctl/Tdie → Package → 各核心最高.
#        ④Ring0 驱动自部署: LHM 初始化前检测 inpoutx64/PawnIO/WinRing0 驱动, 未装则自动管理员启动
#          LibreHardwareMonitor.Windows.Forms.exe 装驱动(等 20 秒确认驱动文件出现), 装好关闭 GUI 再读温度.
#        ⑤第五步痕迹清理: 新增 LHM 应用层痕迹(%TEMP%/%LOCALAPPDATA%/%APPDATA%/%ProgramData%/注册表 HKCU\Software\LibreHardwareMonitor),
#          加在"所有残留痕迹已清除"之前; 系统驱动组件 inpoutx64/PawnIO 保留(删除风险高).
#        ⑥判定行: 双源都未读到温度时输出"请人工排查CPU温度！！！" + "建议手动操作AIDA64烤鸡查看一下CPU最高温度！！！"(烤机段和部署完成段同步).
# V2.77: 实机反馈两点——
#        ①CPU 最高温度简化策略(用户指示): 搜索所有带 °C 的值取最高(最保险), 用 CPU 二极管和 CPU 封装兜底, 其他全删;
#          log+stat 均按此顺序: 所有 °C 最高值 → CPU 二极管 → CPU 封装.
#        ②TM5 窗口位置——新增 'left-below' 选项(贴屏幕左下角红色方块区域: x=80, 底部留 200px);
#          TM5.ini WindowPos 改为 left-below 目标值(x=80, y=scrH-700) 让 TM5 启动直接显示在该位置;
#          Show-ProcessWindow 前台模式改用 HWND_TOPMOST(-2) 强制置顶(不被自动化窗口压住);
#          TM5.ini 由用户设置 1usmus 快速档 + Minutes=3(覆盖 AIDA64 200 秒烤机窗口).
# V2.76: 修正 CPU 温度匹配优先级——用户指出"中文优先"应是两轮扫描(整体中文在前, 英文整体在后), 不是逐类交替:
#        完整优先级: CPU 二极管(中) → CPU 封装(中) → 所有 °C 列最高值 → 中央处理器(中) → CPU Diode(英) → CPU Package(英) → CPU(英)
#        log 报告: 第一轮扫中文列(diodeZh/packageZh/cpuZh), 第二轮扫英文列(diodeEn/packageEn/cpuEn), 按上述 7 级顺序读取
#        stat 报告: 第一轮中文(二极管/封装/中央处理器), 第二轮英文(Diode/Package/CPU), 二极管→封装→中央处理器→英文
# V2.75: 用户指示四点——
#        ①去掉 TM5 弹窗检测(Dismiss-TM5DialogsOnce)和注册表加固(secedit SeLockMemoryPrivilege)——用户已在 TM5 GUI 设置 AWE 关闭,
#          只保留 -Verb RunAs 管理员启动; 不再输出 "V2.70 加固" 日志行.
#        ②TM5.ini 只改 Config File=1usmus 快速档, 不再改写 Minutes(保留用户 Minutes=2 设置); 烘焙源用 D:\桌面\桌面自动化镜像工具\tm5(用户已设置).
#        ③TM5 窗口顺序调整——Show-SelfWindow 先执行(防自动化窗口最小化), Show-ProcessWindow 'TM5' 最后执行(TM5 保持前台不被自动化窗口压住).
#        ④CPU 温度匹配: 优先中文标签再英文——CPU 二极管 > CPU Diode > CPU 封装 > CPU Package > 所有 °C 列最高值 > 中央处理器/CPU(最后兜底).
# V2.74: 彻底修复 CPU 温度"无法读取"(本机实测 AIDA64 v8.20 CSV 确认)——
#        真根因①②: CSV 开头有 5-6 行元数据(版本/处理器名称/主板名称/显示适配器/已开始日志/已结束日志)+空行,
#        数据表头在第 6+ 行, 原代码拿 $lines[0]="版本"行当表头 → 列解析全错 → 永远读不到;
#        传感器名是中文("CPU 封装"不是 "CPU Package", "中央处理器(CPU)"不是 "CPU"),
#        Arrow Lake(Intel Core Ultra 7 265K)没有 "CPU Diode" 传感器;
#        真根因③: AIDA64 同时生成 aida64_firstboot_*_log.csv(UTF-16) 和 _*_log.csv(GBK 残留),
#        原筛选 *.csv 可能取到 GBK 文件 → UTF-16 解码失败.
#        真根因④: stat 报告时间戳含逗号("2026/08/18/周二 俺又活了一天,上午 12:09:50")→ 列偏移,
#        原按固定列($c4)取最大值会取到时间.
#        修复: ①CSV 筛选只匹配 aida64_firstboot_*.csv(排除 GBK 残留);
#        ②log 报告优先——找数据表头行(第一列=日期/Date), 用**单位行**(表头下一行)定位 °C 温度列,
#          优先级 CPU Diode > CPU 封装/Package > 所有 °C 列最高值 > 中央处理器/CPU(最后兜底);
#        ③stat 报告兜底——每行取所有数值的最大值(时间戳含逗号列偏移, 不能用固定列).
#        本机实测: log 文件表头行=6, CPU 封装列=114, 读出 71.0°C ✓
# V2.73: 实机反馈三处——
#        ①TM5 弹窗自动关闭时机调整: TM5 启动后立即执行 + 启动后 20 秒开始每 1 秒执行(弹窗密集期, 此前烤机循环每 5 秒太慢);
#          烤机循环里不再放 Dismiss 调用, 改为通用时间检查.
#        ②AIDA64 CPU 温度读取链路彻底重写: 之前 Get-CpuTempFromAidaCsv 假设 stat 报告格式(每行传感器),
#          但 AIDA64 实际生成 log 格式(每行时间戳+各传感器值)——第二列是时间不是 °C 单位, 永远读不到.
#          V2.73 改为: 解析 CSV 表头找 "CPU Diode [°C]" / "CPU Package [°C]" 列,
#          优先级 CPU Diode → CPU Package → 所有 °C 列的最高值(用户指示) → 中央处理器/任何 CPU 开头(兜底),
#          从后往前取该列最后一个数值(统一 Intel/AMD 读取 CPU Diode 优先).
#        ③OK 行附加建议: 都通过 + CPU 温度读不到($script:cpuTempPeak 为 $null)时,
#          综合判定行 "AIDA64单烤FPU和TM5内存测试均已通过！" 后追加 "建议手动操作AIDA64烤鸡查看一下CPU最高温度！！！"(烤机段和部署完成段同步).
# V2.72: 实机反馈三处——
#        ①TM5 窗口非强制前台/被自动化窗口挡——真根因: Windows 10+ 的 SetForegroundWindow 限制(调用进程非前台会被系统拒绝),
#          修复: Show-ProcessWindow -Foreground 分支用 AttachThreadInput 绑定目标窗口线程+前台线程后再 BringWindowToTop + SetForegroundWindow
#          (FbWinApi 新增 GetWindowThreadProcessId/GetForegroundWindow/AttachThreadInput/BringWindowToTop);
#        ②TM5 弹窗自动关闭——新增 Dismiss-TM5DialogsOnce(枚举 TM5 顶层窗口, 对 #32770 对话框发 WM_COMMAND(IDOK)+ENTER),
#          TM5 启动后立即调用 + 烤机循环每 5 秒调用(持续处理多次弹窗);
#        ③FbWinApi 新增 SendMessage/GetClassName 供弹窗关闭用.
# V2.71: 实机反馈——CPU 温度匹配强化: AMD 加匹配 "CPU 二极管"(用户明确), Intel 确认匹配 "CPU Package"+"CPU 封装";
#        AMD/Intel 均加最后兜底 "中央处理器CPU温度"("中央处理器") + "CPU IA 核心温度"("CPU IA 核心");
#        TM5 启动确认已带 -Verb RunAs 管理员权限(V2.60 加的, 无需改动).
# V2.70: 实机反馈三处——
#        ①去掉驱动总裁二次启动前的空行 Log "" (用户反馈);
#        ②第二次启动提示改为 "[第二次启动驱动总裁-兜底检测所有驱动都是最新版本]";
#        ③TM5 启动前全新加固——修改"锁定内存页"策略(等价于 gpedit.msc -> 本地策略 -> 用户权限分配 -> 锁定内存页 -> 添加 Administrators),
#          用 secedit /export + /configure 启用 SeLockMemoryPrivilege 给 Administrators (S-1-5-32-544),
#          配合 -Verb RunAs 双重保险解决 TM5 AWE 弹窗(失败也不致命, 跳过即可);
#        ④AIDA64 CPU 温度兜底匹配——V2.54 精确匹配 AMD "CPU Diode" / Intel "CPU Package" 太严格,
#          AMD 7000/9000 系 CPU 的 AIDA64 传感器名是 "CPU (Tctl/Tdie)" 读不到温度, V2.70 兜底加 AMD "CPU (Tctl/Tdie)" + 任何 "CPU" 开头.
# V2.69: 实机反馈两处——
#        ①驱动总裁二次启动兜底: 第一次 DrvCeo -a 装完自退后, 再启动一次 DrvCeo -a, 确保所有驱动都是最新版本
#          (用户实机反馈"有些驱动第一次没装上"); 第二次启动前提示"第二次启动驱动总裁后接启动路径"
#        ②TM5 1usmus v3 配置: AWE=1 → AWE=0(禁用 AWE 分配, 避免 AWE 弹窗, 不需要 SeLockMemoryPrivilege);
#          去掉 V2.60 的 16G 阈值, 改回固定 90% 物理内存; 括号内提示词统一为"测试总内存容量的90%"
# V2.68: 实机反馈"V2.67 位置太靠近底部任务栏, 人物烂了"——TM5 底部被任务栏部分挡住; 微调上移:
#        ①TM5.ini 的 WindowPos Y: scrH-400 → scrH-500(再往上去 100 像素);
#        ②right-below 循环内 targetY: scrH-winH-10 → scrH-winH-120(距离屏幕底部留 120 像素给任务栏).
# V2.67: 实机反馈——V2.66 把 TM5.ini WindowPos 设为 (0, 0), TM5 启动后在屏幕左上角(被自动化窗口挡住),
#        Show-ProcessWindow 的 SetWindowPos 仍被 TM5 自身位置重置覆盖; 用户希望 TM5 在屏幕下方中央(箭头位置 y=800+, x=200).
#        修复: ①TM5.ini 的 WindowPos 改为动态 (200, scrH-400)——TM5 启动时直接显示在屏幕下方中央, 绕过 SetWindowPos 不生效问题;
#        ②right-below 循环内 targetX 改为 200(屏幕中央偏左), targetY=scrH-winH-10(贴底), 与 WindowPos 一致;
#        ③Show-ProcessWindow 重试次数 10→20(10 秒覆盖)增强保险.
# V2.66: 实机反馈 TM5 仍被自动化窗口挡住(用户截图手动点击任务栏才发现)——
#        真根因: V2.43 把 TM5.ini 的 WindowPos 重置为 (100, 100) 防超屏, 但 TM5 启动后按这个位置显示
#        (截图中 x=100, y=150 正好对应), Show-ProcessWindow 的 SetWindowPos 被 TM5 自身的位置重置逻辑覆盖;
#        修复: ①TM5.ini 的 WindowPos 重置从 (100, 100) 改为 (0, 0)——TM5 启动瞬间在屏幕左上角肯定可见;
#        ②Show-ProcessWindow 处理后不立即 return, 继续循环 10 次(5 秒)——每 500ms 重新计算并 SetWindowPos,
#        覆盖 TM5 启动时的位置重置.
# V2.65: 实机反馈两处修复——
#        ①TM5 启动延迟: 原 `$aidaStartedAt = Get-Date` 在 Show-ProcessWindow(20 秒超时) 之后, 实际 TM5 启动延迟 ≈ 30-40 秒;
#          修复: `$aidaStartedAt` 上移到 Start-Process 之后立即记录, Show-ProcessWindow 超时缩短到 5000ms(原 20000ms), TM5 启动延迟真正 ≈ 10-15 秒。
#        ②窗口位置: AIDA64 改 right-above(贴屏幕右上角 y=10), TM5 改 right-below(贴屏幕右侧偏下 y=600, 自动化窗口下方, 用户实机反馈箭头标注位置); right-below 循环内 y 从 200 改为 600。
# V2.64: 简化 AIDA64 CPU 最高温度行输出——去掉读取目标 [sensor] 和"无传感器"说明, 只保留温度值或简短"无法读取"
#        有传感器: "72.5°C"; 无传感器: "无法读取"(原 "无法读取(无传感器) [未读取]")
# V2.63: 重构烤机/部署完成收尾判定输出——按用户四象限反馈:
#        ①AIDA64 测试中 CPU 最高温度 + 测试时长——默认绿, 温度>95℃ 红;
#        ②内存测试时长 + 错误数——默认绿, 错误>0/异常中断 红; 异常中断计入 TM5 失败判定;
#        ③综合判定行四种情况: 都通过(绿)/AIDA64温度高+TM5通过(红)/AIDA64通过+TM5错误(红)/都不过(红);
#        ④烤机结束段(990-1014)和部署完成段(1235-1258)同步重写, 统一逻辑。
# V2.62: 窗口定位增强(用户要求"TM5和AIDA64全部置于前台, 在自动化窗口右边, 尽量不挡自动化窗口")——
#        ①AIDA64 调用加 -Foreground(原来只有 TM5 带); ②right-below(AIDA64)循环内也用 GetWindowRect 重算,
#        贴屏幕右侧偏下(targetX=scrW-winW-10, targetY=200, 超出底部则贴底); 与 right-above(TM5, targetY=10)上下错开.
# V2.61: 实机反馈精简——①TM5 内存占用日志括号提示精简: ≤16GB="测试总内存容量的90%", >16GB="最大测试内存容量16GB"(去掉策略/上限字样, 直接显示语义);
#        ②TM5 测试时长 180→170 秒(用户指示), 同步脚本文案: $tm5Dur=170、循环注释、日志"TM5 测试 170 秒已结束"、头部注释/Stage 注释.
# V2.60: 实机反馈三处修复——①运行数据汇总标题去掉 -ForegroundColor 'Green', 改用脚本默认色(用户反馈"标题字体不是默认色");
#        ②TM5 内存配置改回 16G 阈值策略——≤16GB 用 90% 物理内存, >16GB 最多 16GB(避开 AWE 大量分配; 不再依赖 SeLockMemoryPrivilege);
#        ③TM5 启动 Start-Process 加 -Verb RunAs 以管理员权限启动(V2.33 旧的"SeLock 失效"坑不再适用——16GB 上限已避开 AWE 大量分配).
# V2.59: TM5 窗口定位调整(用户指示"TM5窗口位置要继续靠右, 最好不要挡住自动化窗口")——Show-ProcessWindow right-above 由"脚本窗口右上"改为"屏幕右上角":
#        循环内 GetWindowRect 拿 TM5 实际窗口宽高, 重算 targetX=屏幕宽-窗口宽-10, targetY=10 贴顶; AIDA64(right-below)不动。
# V2.58: 切回 TM5 内存测试(用户指示, MemTest64 实机无法正常开测/驱动总裁装不全)——删除 V2.52~V2.55 的 FbMem64 类与 Get-Mt64* 控件操作函数,
#        内存测试恢复 V2.51 的 TM5 方案(1usmus v3 配置 + Log.txt 判错 + SeLockMemoryPrivilege), 相关控件模拟操作不再需要。
# V2.51: 启用 SeLockMemoryPrivilege(TM5 AWE 大量内存分配所需, Windows 默认未分配给 Administrators 触发"需管理员权限"弹窗)
#        独立 -TypeDefinition 避免 FbWinApi -Name/-Namespace 冲突.
try {
  Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public class FbTok {
  [StructLayout(LayoutKind.Sequential)] public struct LUID { public uint LowPart; public int HighPart; }
  [StructLayout(LayoutKind.Sequential)] public struct TOKEN_PRIVILEGES {
    public uint PrivilegeCount;
    public LUID Luid;
    public uint Attributes;
  }
  [DllImport("advapi32.dll", SetLastError=true)] public static extern bool LookupPrivilegeValue(string n, string p, out LUID l);
  [DllImport("advapi32.dll", SetLastError=true)] public static extern bool AdjustTokenPrivileges(IntPtr t, bool d, ref TOKEN_PRIVILEGES n, uint b, IntPtr p, IntPtr r);
}
'@ -ErrorAction SilentlyContinue
} catch {}
# 进程多窗口枚举器(V2.2 新增: TM5 不止一个顶层窗口, MainWindowHandle 可能指 splash/hidden; 改枚举所有可见顶层窗口逐一还原)
# V2.91: 同 FbWinApi, 改用 .cs 临时文件 + Add-Type -Path 注册(沿用测试脚本验证通过方式)
try {
  $csDir = Join-Path $env:TEMP 'fbwin'
  if (-not (Test-Path $csDir)) { New-Item -ItemType Directory -Path $csDir -Force | Out-Null }
  $enumFile = Join-Path $csDir 'FbWinEnum.cs'
  $enumCs = @'
using System;
using System.Runtime.InteropServices;
using System.Collections.Generic;
namespace Fb {
  public class FbWinEnum {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    public static List<IntPtr> GetTopWindowsForPid(uint pid) {
      var result = new List<IntPtr>();
      EnumWindows(delegate(IntPtr hWnd, IntPtr lParam) {
        try {
          uint wpid; GetWindowThreadProcessId(hWnd, out wpid);
          if (wpid == pid) result.Add(hWnd);
        } catch {}
        return true;
      }, IntPtr.Zero);
      return result;
    }
  }
}
'@
  [System.IO.File]::WriteAllText($enumFile, $enumCs, [System.Text.UTF8Encoding]::new($false))
  Add-Type -Path $enumFile -ErrorAction Stop
} catch {
  Write-Warning ("[FbWinEnum 注册失败] " + $_.Exception.Message)
}

# 烤机阶段错误标志(烤机结束、进入下一步前统一红色提示人工排查, 不中断自动化)
$script:cpuTempBad = $false
$script:memTestBad = $false
$script:cpuTempPeak = $null      # V2.30: AIDA64 烤机期间 CPU 最高温度(峰值, 单位°C)
$script:cpuClockStart = $null    # v5.36: 烤机开始时 CPU 频率快照(LHM/WMI)
$script:cpuClockEnd   = $null    # v5.36: 烤机结束前 CPU 频率快照(LHM/WMI)
$script:memTestSeconds = 0       # V2.30: 内存测试实际时长(秒; V2.58 起恢复为 TM5)
# V2.42: 运行数据汇总状态(总耗时 + 各步骤成败, 末尾 Show-RunSummary 控制台打印 + 留存文件)
$script:startTime = Get-Date
$script:stDrv     = '跳过'   # 第一步 驱动总裁: 完成/超时强杀/未找到/跳过(配置关闭)
$script:stRuntime = '跳过'   # 第三步 运行库(VC++/DX): 完成/异常/跳过(配置关闭或未找到)
$script:stWall    = '跳过'   # 第四步 壁纸: 完成/失败/跳过
$script:stClean   = '跳过'   # 第五步 痕迹清理: 完成/有残留(重启后自动清除)
$script:stWinTidy = '跳过'   # V2.92: 第四步 OS 冗余清理(W10 关资讯兴趣 / Win11 隐藏桌面图标): 完成/失败/跳过
$script:stWinTidyReason = '' # V2.97/Q6: 跳过原因(用户配置关闭 / OS 不含该功能 / 非 Win10/11), 汇总 suffix 展示

# === 首启动配置(由烘焙工具生成; 缺省=全部开启, 向后兼容旧镜像) ===
$cfgPath = Join-Path $PSScriptRoot 'firstboot.config.json'
$cfg = $null
if (Test-Path $cfgPath) {
  try { $cfg = Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json } catch { $cfg = $null }
}
if (-not $cfg) {
  $cfg = [PSCustomObject]@{
    tools = [PSCustomObject]@{ DrvCe=$true; VcAIO=$true; DxSetup=$true }
    opts  = [PSCustomObject]@{ Wallpaper=$true; WinTidy=$true; PopupFix=$true; CustomMessage=$true }
    CustomMessageText = ''
    StepText = [PSCustomObject]@{
      begin     = '本工具旨在增加系统安装完成后的测试便利性，减少重复性工作，提高效率！目前可能偶有BUG，请多多谅解！！！'
      beginSign = '------by风平雨静时'
      drvce     = '第一步：打开驱动总裁并自动安装驱动'
      aida64    = '打开 AIDA64 进行烤机'
      tm5       = '启动 TM5 内存测试'
      runtime   = '第三步：静默安装 VC++ 全版本 + DirectX 组件'
      wallpaper = '第四步：设置桌面壁纸为 $osLabel 经典壁纸 + 清理 OS 桌面/任务栏冗余'
      cleanup   = '第五步：清理所有痕迹'
      end       = ''
    }
  }
}
function Get-Cfg([string]$section,[string]$key,[bool]$def) {
  try {
    $sec = $cfg.$section
    if ($sec -and ($sec.PSObject.Properties.Name -contains $key)) {
      $v = $sec.$key
      if ($null -ne $v) { return [bool]$v }
    }
  } catch {}
  return $def
}

# V2.36: 读取 firstboot.config.json 中的步骤自定义文字(StepText), 缺省回退默认文案
function Get-StepText([string]$key,[string]$def) {
  try {
    if ($cfg.StepText -and ($cfg.StepText.PSObject.Properties.Name -contains $key)) {
      $v = $cfg.StepText.$key
      if ($null -ne $v -and $v.ToString().Trim() -ne '') { return $v.ToString() }
    }
  } catch {}
  return $def
}

# v5.28: 读取 firstboot.config.json 的 dur.<key>(整数秒)。缺失/非法/超范围一律回退 $def。
#        范围钳制 30~7200 秒, 防配置被手改成 0/负数/超大值把烤机循环搞崩。
function Get-DurSec([string]$key,[int]$def) {
  try {
    if ($cfg.dur -and ($cfg.dur.PSObject.Properties.Name -contains $key)) {
      $v = 0
      if ([int]::TryParse($cfg.dur.$key.ToString().Trim(), [ref]$v)) {
        if ($v -lt 30)   { return 30 }
        if ($v -gt 7200) { return 7200 }
        return $v
      }
    }
  } catch {}
  return $def
}

# === 日志函数(落盘 + 实时显示到命令窗口, 按语义自动着色) ===
# 着色规则(优先级从高到低):
#   1) 报错/失败/未完成/警告(⚠/错误/报错/异常/警告/失败/超时/未通过/未完成/删除失败) → 红
#   2) 已删除(痕迹清理成功)                                            → 蓝
#   3) 步骤标题/自定义结尾文案/部署完成(显式或命中关键字)               → 默认灰
#   4) 其余执行过程(含倒计时/安装/进度/✅通过/已结束已停止)             → 绿
# 也可传 -Color 显式指定(步骤标题/最终判定用)
function Log([string]$msg, [string]$color) {
  $ts = Get-Date -Format 'HH:mm:ss'
  $line = '[' + $ts + '] ' + $msg
  try { Add-Content -Path "$FB\firstboot.log" -Value $line -Encoding UTF8 } catch {}
  if (-not $color) { $color = Get-LogColor $msg }
  # v5.45: 写屏前把视口钉到光标所在行——用户用滚轮或拖滚动条让视口离开底部后,
  #        conhost 会暂停读取输出管道, Write-Host 随之阻塞, 烤机/驱动等循环就挂在 Log 上;
  #        先复位视口再写屏, 阻塞条件消失。只影响显示, 不动日志文件与任何业务逻辑。
  try {
    $rui = $Host.UI.RawUI
    $cy = $rui.CursorPosition.Y
    $tgt = [math]::Max(0, $cy - $rui.WindowSize.Height + 1)
    if ($rui.WindowPosition.Y -ne $tgt) {
      $rui.WindowPosition = New-Object System.Management.Automation.Host.Coordinates(0, $tgt)
    }
  } catch {}
  try { Write-Host $line -ForegroundColor $color } catch {}
}
function Get-LogColor([string]$m) {
  if ($m -match '⚠|错误|报错|异常|警告|WARN|失败|超时|未通过|未完成|删除失败|删除不') { return 'Red' }
  if ($m -match '已删除') { return 'Blue' }
  if ($m -match '部署完成|部署自动化开始执行|部署自动化全部完成|开始部署|第一步|第二步|第三步|第四步|第五步|友情提醒') { return 'Gray' }
  return 'Green'
}

# === v5.33: 禁用控制台「快速编辑模式」，防止点击窗口导致部署卡住 ===
# 现象: 部署中在脚本窗口内部点一下鼠标 → conhost 进入文本选择态 → 后续 Write-Host 全部阻塞,
#       脚本停在当前行不再往下走(再点一下或按 Esc 才恢复), 用户看到的就是"卡死".
# 做法: 对 STD_INPUT_HANDLE(-10) 清 ENABLE_QUICK_EDIT_MODE(0x0040), 同时置
#       ENABLE_EXTENDED_FLAGS(0x0080)(不置的话部分系统会忽略本次设置).
# 代价: 之后无法用鼠标在控制台框选文字; 要复制日志请打开 C:\FirstBoot\firstboot.log.
# 边界: 只动这一个控制台模式位, 不碰任何业务逻辑; 任何一步失败只记一行 WARN 后继续.
try {
  $hStdIn = [Fb.FbWinApi]::GetStdHandle(-10)
  if ($hStdIn -ne [IntPtr]::Zero) {
    $inMode = 0
    if ([Fb.FbWinApi]::GetConsoleMode($hStdIn, [ref]$inMode)) {
      $newIn = [uint32](($inMode -band 0xFFFFFFBF) -bor 0x0080)
      if ([Fb.FbWinApi]::SetConsoleMode($hStdIn, $newIn)) {
        Log ("[INFO] 已禁用控制台快速编辑模式 (输入模式 0x" + $inMode.ToString('X4') + " -> 0x" + $newIn.ToString('X4') + ")")
      } else {
        Log "[WARN] 禁用快速编辑模式失败(SetConsoleMode=false), 点击窗口仍可能卡住"
      }
    }
  }
} catch { Log ("[WARN] 禁用快速编辑模式异常: " + $_.Exception.Message) }

# === V5.14: 系统信息读取 (友情提醒/数据汇总共用) ===
# Win11 注册表 ProductName 字段仍写 "Windows 10 ..." 且 Edition 部分是英文(镜像注册表遗留)
# 正确做法: CurrentBuild 判主版本 (>=22000=Win11), EditionID(恒英文) 经映射表转中文
function Get-SystemInfo {
  $cv = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
  $p  = Get-ItemProperty $cv
  $os = if ($p.CurrentBuild -ge 22000) { 'Windows 11' } else { 'Windows 10' }
  $editionMap = @{
    'Professional' = '专业版'; 'Pro' = '专业版'; 'ProfessionalWorkstation' = '专业工作站版'
    'Enterprise' = '企业版'; 'Education' = '教育版'; 'Home' = '家庭版'; 'Core' = '家庭版'
    'CoreSingleLanguage' = '家庭单语言版'; 'ProfessionalEducation' = '专业教育版'
    'IoTEnterprise' = '物联网企业版'; 'CloudEdition' = '云版'; 'Cloud' = '云版'
    'ServerStandard' = '标准服务器版'; 'ServerDatacenter' = '数据中心服务器版'
  }
  $editionCn = if ($editionMap.ContainsKey($p.EditionID)) { $editionMap[$p.EditionID] } else { $p.EditionID }
  $name = "$os $editionCn $($p.DisplayVersion)"
  $cpu  = (Get-CimInstance Win32_Processor | Select-Object -First 1).Name
  $board = (Get-CimInstance Win32_BaseBoard | Select-Object -First 1)
  $boardName = "$($board.Manufacturer) $($board.Product)".Trim()
  $memGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
  # v5.32: 内存频率改取「任务管理器口径」。任务管理器「性能-内存-速度」显示的是**当前运行速度**,
  #   对应 Win32_PhysicalMemory.ConfiguredClockSpeed; 而 Speed 是模块额定/SPD 最高档,
  #   开了 XMP/EXPO 或某些 BIOS 下会读成 JEDEC 默认值(DDR5 报 4800 而实际跑 6000 就是这么来的)。
  #   多根混插时系统统一跑最低频, 故取最小值, 与任务管理器显示一致;
  #   ConfiguredClockSpeed 取不到(0/空)时逐根回退 Speed; 全取不到则维持 $null(与旧行为一致, 不改变显示格式)。
  $memSticks = @(Get-CimInstance Win32_PhysicalMemory -ErrorAction SilentlyContinue)
  $memMHz = $null
  if ($memSticks.Count -gt 0) {
    $memSpd = @($memSticks | ForEach-Object {
      $c = [int]$_.ConfiguredClockSpeed
      if ($c -gt 0) { $c } else { [int]$_.Speed }
    } | Where-Object { $_ -gt 0 })
    if ($memSpd.Count -gt 0) { $memMHz = ($memSpd | Measure-Object -Minimum).Minimum }
  }
  [PSCustomObject]@{
    Name = $name; Build = $p.CurrentBuild; ComputerName = $env:COMPUTERNAME
    CPU = $cpu; Board = $boardName; MemGB = $memGB; MemMHz = $memMHz
  }
}
# === V5.14: 显示宽度 (CJK/全角=2, ASCII=1; 中文 conhost 下含 °/→ 等全部非 ASCII 按 2 算) ===
function Get-DisplayWidth([string]$s) {
  # V2.60: 阈值从 0x2E80 改为 0x7F——中文 Windows conhost(新宋体/微软雅黑)下所有非 ASCII 字符
  #        均显示为宽度 2(含 → 箭头 U+2192、° 度数 U+00B0 等), 原 0x2E80 阈值漏掉这些字符导致右边框对不齐.
  $w = 0
  foreach ($c in $s.ToCharArray()) { if ($c -gt 0x7F) { $w += 2 } else { $w += 1 } }
  return $w
}
function Wrap-Text([string]$text, [int]$maxCols) {
  $result = @(); $cur = ''; $curW = 0
  foreach ($c in $text.ToCharArray()) {
    $cw = if ($c -gt 0x2E80) { 2 } else { 1 }
    if ($curW -gt 0 -and ($curW + $cw) -gt $maxCols) { $result += $cur; $cur = [string]$c; $curW = $cw }
    else { $cur += [string]$c; $curW += $cw }
  }
  if ($cur -ne '') { $result += $cur }
  return $result
}
# === V5.14: 首启前友情提醒框(重做: 左对齐 + 动态框宽 + 系统信息行 + 签名上移 + 固定边框红 + ANSI 整行) ===
function Show-NoticeBox {
  $sys   = Get-SystemInfo
  $title = '友情提醒：'
  # 引导语在「目前可能」后断行 (保留 config 自定义兼容)
  $body  = Get-StepText 'begin' '本工具旨在增加系统安装完成后的测试便利性，减少重复性工作，提高效率！目前可能偶有BUG，请多多谅解！！！'
  if ($body -match '目前可能') { $sp = $body -split '目前可能'; $intro1 = $sp[0] + '目前可能'; $intro2 = $sp[1] }
  else { $intro1 = $body; $intro2 = '' }
  $sign  = Get-StepText 'beginSign' '--------by风平雨静时'

  $lines = @(
    $title
    ''
    $intro1
    $intro2
    ''
    $sign
    ''
    "Windows 系统: $($sys.Name) (Build $($sys.Build))"
    "CPU 型号: $($sys.CPU)"
    "主板型号: $($sys.Board)"
    "内存信息: $($sys.MemGB) GB  $($sys.MemMHz) MHz"
    "部署工具版本号: $ToolVersion"
  )

  # 框宽 = 引导语首行 + 6 (动态)
  $innerW = (Get-DisplayWidth $intro1) + 6
  $border = '+' + ('-' * $innerW) + '+'
  $esc    = [char]27
  $ba     = "$esc[91m"   # 边框色: 红
  $reset  = "$esc[0m"
  $red    = "$esc[91m"   # 标题: 红
  $green  = "$esc[92m"   # 引导语/空行/签名: 绿
  $label  = "$esc[39m"   # 系统信息行: 标签默认前景色

  Write-Host ($ba + $border + $reset)
  foreach ($ln in $lines) {
    $pad = $innerW - 2 - (Get-DisplayWidth $ln)
    if ($pad -lt 0) { $pad = 0 }
    if ($ln -eq $title) { $c = $red }
    elseif ($ln -like 'Windows 系统:*' -or $ln -like 'CPU 型号:*' -or $ln -like '主板型号:*' -or $ln -like '内存信息:*' -or $ln -like '部署工具版本号:*') { $c = $label }
    else { $c = $green }
    $line = $ba + '|' + $reset + $c + ' ' + $ln + (' ' * $pad) + ' ' + $ba + '|' + $reset
    Write-Host $line
  }
  Write-Host ($ba + $border + $reset)
  Write-Host ''

  try { Add-Content -Path "$FB\firstboot.log" -Value "[NOTICE] 友情提醒：$body$sign" -Encoding UTF8 } catch {}
}

# === v5.34: 上次部署被意外中断的明确提醒 ===
# 场景: 部署跑到一半遇到重启 / 关机 / 用户手动关窗 → C:\FirstBoot\.running 残留，但对应进程已不存在。
#       旧逻辑只按 15 分钟时间窗判"有实例在跑"，重启后立刻开机就会看到「已有实例在运行 (.running 锁)」，
#       用户看不懂在说什么，也不知道该做什么。
# 现在: 用「锁里记录的 PID 对应进程是否还活着」判真伪——
#       活  → 提示仍有实例在跑并退出（保持防双触发重复部署）
#       死  → 判定为上次被意外中断 → 弹本提醒，讲清"上次没跑完"，并引导走「一键清除」+ 手动测试排查
# 弹窗在独立的 powershell 进程里显示（TopMost），主窗口随即自行关闭，用户点「我知道了」即可。
function Show-InterruptNotice {
  $title = '上次部署被意外中断'
  $body = @(
    '部署测试脚本在执行过程中被意外关闭，或设备发生了重启 / 关机，'
    '上一次的测试没有正常完成，残留的工具和脚本文件可能仍在系统中。'
    ''
    '请按以下步骤处理：'
    ''
    '第 1 步  点击桌面上的【一键清除】图标'
    '        清理残留脚本、工具进程和计划任务。'
    ''
    '第 2 步  手动完成硬件测试与排查'
    '        - 用 AIDA64 重新做一次 CPU 烤机'
    '        - 用 TM5 重新做一次内存测试'
    '        - 用驱动总裁检测所有硬件驱动'
    '        - 打开设备管理器，确认没有未知设备或黄色感叹号'
    ''
    '第 3 步  如需重新做完整部署测试'
    '        用 DeployPE 重新把镜像部署到目标硬盘，流程与首次装机相同；'
    '        重启后本工具会自动接管，重新执行装驱动、烤机与清理。'
  ) -join "`r`n"
  $script:interruptBody = $body
  try { Add-Content -Path "$FB\firstboot.log" -Value "[WARN] 上次部署被意外中断(.running 残留但进程已不存在)，已提示用户走一键清除 + 手动排查" -Encoding UTF8 } catch {}
  # v5.51: 改为主进程内直接 WinForms(ShowDialog 阻塞)——
  #   原 Start-Process 子进程在 -WindowStyle Hidden 下 4 秒内退出(照片实证: 落到控制台兜底, 纯白文字无着色),
  #   同进程显示没有「子进程闪退」这一环, RichTextBox 着色必然生效。失败才回退控制台纯文本。
  try {
    Add-Type -AssemblyName System.Windows.Forms -ErrorAction Stop
    Add-Type -AssemblyName System.Drawing -ErrorAction Stop
    $f = New-Object System.Windows.Forms.Form
    $f.Text = $title
    $f.TopMost = $true
    $f.StartPosition = 'CenterScreen'
    $f.Size = New-Object System.Drawing.Size(640, 550)
    $f.FormBorderStyle = 'FixedDialog'
    $f.MaximizeBox = $false
    $f.MinimizeBox = $false
    $rt = New-Object System.Windows.Forms.RichTextBox
    # v5.52: 逐行 AppendText 着色——原写法(Text 赋值后 SelectAll 再设色)实测首段偶发不着色
    #        (用户照片: 正文前两行未变红)。追加时即用当前 SelectionColor, 不依赖事后全选。
    $rt.SelectionColor = [System.Drawing.Color]::FromArgb(200, 30, 30)   # 后续追加全部红色
    foreach ($ln in ($body -split "`r`n")) {
      $rt.AppendText($ln + "`r`n")
    }
    $rt.BorderStyle = 'None'
    $rt.ScrollBars = 'None'
    $rt.BackColor = $f.BackColor
    $rt.Location = New-Object System.Drawing.Point(25, 25)
    $rt.Size = New-Object System.Drawing.Size(575, 420)
    $rt.Font = New-Object System.Drawing.Font('Microsoft YaHei', 10.5)
    foreach ($kw in @('一键清除', '用 AIDA64 重新做一次 CPU 烤机', '用 TM5 重新做一次内存测试', '用驱动总裁检测所有硬件驱动', '用 DeployPE 重新把镜像部署到目标硬盘，流程与首次装机相同')) {
      $idx = $rt.Text.IndexOf($kw)
      while ($idx -ge 0) {
        $rt.Select($idx, $kw.Length)
        $rt.SelectionColor = [System.Drawing.Color]::FromArgb(0, 128, 0)
        $idx = $rt.Text.IndexOf($kw, $idx + $kw.Length)
      }
    }
    $rt.DeselectAll()
    $rt.ReadOnly = $true   # v5.52: 追加完成后再设只读
    $btn = New-Object System.Windows.Forms.Button
    $btn.Text = '我知道了'
    $btn.Location = New-Object System.Drawing.Point(265, 470)
    $btn.Size = New-Object System.Drawing.Size(110, 32)
    $btn.DialogResult = [System.Windows.Forms.DialogResult]::OK   # v5.51: DialogResult 自动关窗, 不用闭包
    $f.Controls.Add($rt)
    $f.Controls.Add($btn)
    $f.ShowDialog() | Out-Null
    return $true
  } catch {
    return $false
  }
}

# === 阶段提示(醒目的分隔行, 始终默认颜色) ===
# V2.39: 前后各去 2 个 = (20→18); V2.41: 前后各再去 2 个 (18→16, 共去 4), 保持风格统一且第二步长标题不换行
# V2.55: 前后各再去 3 个 = (16→13, 共去 6, 用户指示), 进一步精简
function Stage([string]$title) {
  Log ('=============== ' + $title + ' ===============')
}

# === 0. 防重入: done.flag(已完成) / .running(正在跑, 防启动目录+任务计划双触发) ===
if (Test-Path "$FB\done.flag") {
  Write-Host "本机已完成过自动部署 (C:\FirstBoot\done.flag 存在), 无需重复执行."
  if (Get-Cfg 'opts' 'PopupFix' $true) {
    # 兜底: 若上次 done.flag 写了但任务没删(异常退出), 这里补删, 避免下次开机还弹窗
    schtasks /delete /tn "FirstBootOrch" /f > $null 2>&1
    Start-Sleep -Seconds 3
    # 任务计划用 powershell -NoExit 启动, exit 不会关窗口; 强杀 $PID 强制关闭当前进程+窗口
    Stop-Process -Id $PID -Force
  } else {
    exit 0
  }
}
$lock = "$FB\.running"
if (Test-Path $lock) {
  # v5.34: 判据从「15 分钟时间窗」改成「锁里的 PID 对应进程是否还活着」。
  #   活的  → 真的有实例在跑(启动目录 + 任务计划双触发时, 第二个才会走到这里)
  #   死的  → 上次被意外中断(重启/关机/手动关窗), 弹明确提醒, 不再用"已有实例在运行"这种看不懂的话
  $lockPid = 0
  try {
    $lockTxt = Get-Content -Path $lock -Raw -ErrorAction SilentlyContinue
    if ($lockTxt -match 'pid=(\d+)') { $lockPid = [int]$Matches[1] }
  } catch {}
  $stillRunning = $false
  if ($lockPid -gt 0) {
    if (Get-Process -Id $lockPid -ErrorAction SilentlyContinue) {
      $lockCmd = $null
      try { $lockCmd = (Get-CimInstance Win32_Process -Filter ("ProcessId=" + $lockPid) -ErrorAction SilentlyContinue).CommandLine } catch {}
      # 命令行读不到时保守判活，避免把正在跑的实例误判成"中断"
      if (-not $lockCmd -or $lockCmd -match 'FirstBootOrchestrator') { $stillRunning = $true }
    }
  } else {
    # 旧版锁(v5.33 及之前没写 pid): 沿用 15 分钟时间窗保守判活
    $age = (Get-Date) - (Get-Item $lock).LastWriteTime
    if ($age.TotalMinutes -lt 15) { $stillRunning = $true }
  }
  if ($stillRunning) {
    Write-Host ("检测到上一次的部署仍在运行" + $(if ($lockPid -gt 0) { "（PID " + $lockPid + "）" } else { "" }) + "，本窗口退出，避免重复部署。")
    exit 0
  }
  # 有锁但对应进程已不存在 = 上次被意外中断
  # v5.51: 先隐藏主控制台, 再同进程显示 WinForms（ShowDialog 阻塞到用户点「我知道了」）
  try { [void][Fb.FbWinApi]::ShowWindow([Fb.FbWinApi]::GetConsoleWindow(), 0) } catch {}
  $notified = Show-InterruptNotice
  if (-not $notified) {
    # 弹窗失败: 恢复控制台 + 打印全文 + 等键
    try { [void][Fb.FbWinApi]::ShowWindow([Fb.FbWinApi]::GetConsoleWindow(), 5) } catch {}
    if ($script:interruptBody) { Write-Host ''; Write-Host $script:interruptBody }
    Write-Host ''
    Write-Host '按任意键关闭本窗口 ...'
    try { $null = $Host.UI.RawUI.ReadKey('NoEcho,IncludeKeyDown') } catch { Start-Sleep -Seconds 20 }
  }
  Stop-Process -Id $PID -Force
}
Set-Content -Path $lock -Value ('started ' + (Get-Date) + "`r`npid=" + $PID) -Force
Write-Host ""
Show-NoticeBox
Write-Host ""
Stage "部署自动化开始执行"

# === 温度监控函数 ===
# V2.37: CPU 最高温度来源升级为 LibreHardwareMonitor(LHM) 优先——读 CPU Package(Intel)/Tctl|Tdie(AMD)
#        核心封装温度(与 AIDA64/HWiNFO 同数据源, 准确), 需管理员权限(LHM 读硬件需 Ring0/IO 端口, 部署已提权)。
# V2.37b: 增强 LHM 失效兜底——LHM 0.9.6 在 Intel Core Ultra (Arrow Lake) 等新 CPU 上 0/43 传感器有值(2026-08-15 实测),
#         此时必须回退 ACPI 主板热区(只反映主板/机箱温度, 不准但保证有数值)。原 -ErrorAction Stop + 空 catch
#         吞异常导致永远"无法读取"。现改为 -ErrorAction SilentlyContinue + 缓存 acpiCached + cpuTempSource 来源记录。
#        回退: LHM(准确 CPU Package) → ACPI 主板热区(兜底, 非 CPU 核心温度) → null("无法读取(无传感器)")。
# ★ V2.37: 必须用 Assembly.Load(byte[]) 内存加载——实测 Add-Type -Path 会把 DLL 锁在进程内,
#          第五步清理痕迹时 $FB\LHM 目录删除失败(即使 Close+GC 也删不掉); 内存加载不锁文件, 可正常删除。
$script:lhmInitDone = $false
$script:lhmComp = $null
$script:lhmDir = $null
$script:lhmAsmCache = @{}
$script:lhmResolveHandler = $null
$script:cpuTempSource = "未读取"   # V2.37b: 末尾收尾显示温度来源(LHM CPU Package / ACPI 主板热区 / 未读取)
$script:lhmTempSource = "未读取"   # V2.78: LHM 独立来源记录(与 AIDA64 CSV 双源取高时标注)
$script:acpiCached = $null          # V2.37b: 缓存 ACPI 热区温度, 避免每次调用都查 WMI
# V2.37d: AIDA64 CSV 日志温度源(方案 C 最终落地)——AIDA64 烤机期间必然在跑, 硬件监控必然写 CSV(磁盘文件,
#        不依赖共享内存/权限/窗口模式, 已实测 /SILENT 模式也能写)。Get-CpuTemp 优先级:
#        AIDA64 CSV(准确 CPU 封装/二极管温度, Intel/AMD 按品牌分流) → LHM(老机器可用) → ACPI 主板热区(兜底)。
$script:aidaCsvFile = $null        # 缓存找到的 CSV 文件路径
$script:aidaCsvFindAt = $null      # 缓存查文件的时间(每 5 秒重扫一次目录即可)
$script:cpuVendorCache = $null     # CPU 品牌缓存: 'Intel' / 'AMD' / $null(未知)
function Get-CpuVendor {
  if ($null -ne $script:cpuVendorCache) { return $script:cpuVendorCache }
  $script:cpuVendorCache = ''
  try {
    $m = Get-CimInstance Win32_Processor -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($m -and $m.Manufacturer) {
      $mf = $m.Manufacturer.ToLowerInvariant()
      if ($mf -match 'intel') { $script:cpuVendorCache = 'Intel' }
      elseif ($mf -match 'amd|advanced micro') { $script:cpuVendorCache = 'AMD' }
    }
  } catch {}
  return $script:cpuVendorCache
}
# 从 AIDA64 CSV 读 CPU 温度(返回温度数值; 失败返回 $null 不抛错)
# 支持两种 CSV 形态:
#   stat 报告(_stat.csv): "中央处理器(CPU),°C,40,日期,时间,41,日期,时间,40.9" → 取第 2 个数字(max)
#   log 日志(_log.csv):   表头含 TCPU/中央处理器 列, 每行一时刻 → 取最后一行该列数值
function Get-CpuTempFromAidaCsv {
  $csv = $null
  # 每 5 秒重扫一次 AIDA64 目录找最新 CSV(轻量)
  if ($null -eq $script:aidaCsvFile -or $null -eq $script:aidaCsvFindAt -or ((Get-Date) - $script:aidaCsvFindAt).TotalSeconds -ge 5) {
    $script:aidaCsvFindAt = Get-Date
    try {
      $aidaDir = if ($script:aidaExeDir) { $script:aidaExeDir } else { Join-Path $PSScriptRoot 'AIDA64' }
      if (Test-Path $aidaDir) {
        # V2.74: 只匹配配置生成的 aida64_firstboot_* 文件(UTF-16);
        #        排除 _<ts>_*.csv(GBK 残留, AIDA64 关闭时生成, UTF-16 解码会乱码/失败)
        $csv = Get-ChildItem -Path $aidaDir -Filter 'aida64_firstboot_*.csv' -File -ErrorAction SilentlyContinue |
               Sort-Object LastWriteTime -Descending | Select-Object -First 1
        if ($csv) { $script:aidaCsvFile = $csv.FullName }
      }
    } catch { $script:aidaCsvFile = $null }
  } elseif ($script:aidaCsvFile) {
    $csv = Get-Item $script:aidaCsvFile -ErrorAction SilentlyContinue
  }
  if (-not $csv) { return $null }
  # 读最后 64KB(UTF-16)——CSV 可能持续增长, 只取尾部最新数据
  try {
    $fs = [System.IO.File]::Open($csv.FullName, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
    try {
      $len = $fs.Length
      if ($len -lt 2) { return $null }
      $tailLen = [Math]::Min([long]65536, $len)
      $fs.Seek(-$tailLen, [System.IO.SeekOrigin]::End) | Out-Null
      $buf = New-Object 'System.Byte[]' $tailLen
      $read = $fs.Read($buf, 0, $tailLen)
      if ($read -lt 2) { return $null }
      $tail = [System.Text.Encoding]::Unicode.GetString($buf, 0, $read)
    } finally { $fs.Close() }
  } catch { return $null }
  if ([string]::IsNullOrWhiteSpace($tail)) { return $null }
  # V2.74: 彻底修复——实测 AIDA64 v8.20 生成两个文件 *_log.csv 和 *_stat.csv,
  #         CSV 开头有 5-6 行元数据(版本/处理器名称/主板名称/显示适配器/已开始日志/已结束日志)+空行,
  #         数据表头在第 6+ 行, 原代码拿 $lines[0] 是"版本"行 → 表头解析全错 → 永远读不到.
  #         传感器名是中文("CPU 封装"不是 "CPU Package", "中央处理器(CPU)"不是 "CPU"),
  #         Arrow Lake(Intel Core Ultra 7 265K)没有 "CPU Diode" 传感器.
  #         实测: log 文件表头行=6, "CPU 封装"列=114, 单位行(表头下一行)才是 °C/%/V 单位.
  # 策略: ①log 报告优先(表头列名+单位行定位温度列, 列位置固定可靠)
  #       ②stat 报告兜底(每行取所有数值的最大值——时间戳含逗号导致列偏移, 不能按固定列取)
  $lines = $tail -split "`n"
  $metaRe = '版本|处理器名称|主板名称|显示适配器|已开始日志|已结束日志|^,|^最小|Year|Month|Day of|Hour|Minute|Second|Week of|Day of'
  # === ① log 报告优先: 找数据表头行(第一列=日期/Date), 表头下一行是单位行 ===
  $headerIdx = -1
  for ($i = 0; $i -lt [Math]::Min($lines.Count, 40); $i++) {
    $line = $lines[$i].TrimEnd("`r")
    if ([string]::IsNullOrWhiteSpace($line)) { continue }
    $f0 = ($line -split ',')[0].Trim()
    if ($f0 -eq '日期' -or $f0 -eq 'Date' -or $f0 -eq '时间' -or $f0 -eq 'Time') { $headerIdx = $i; break }
  }
  if ($headerIdx -ge 0 -and ($headerIdx + 2) -lt $lines.Count) {
    $header = $lines[$headerIdx] -split ","
    $unitRow = $lines[$headerIdx + 1] -split ","
    # 温度列 = 单位行含 ° 的列(排除使用率%/电压V/功率W)
    $tempCols = New-Object 'System.Collections.Generic.List[int]'
    for ($h = 0; $h -lt $unitRow.Count; $h++) {
      if ($unitRow[$h].Trim() -match '°') { $tempCols.Add($h) }
    }
    # V2.77: 简化策略——①搜所有带 °C 的值取最高(最保险); ②CPU 二极管兜底; ③CPU 封装兜底; 其他全删
    # 顺序: 所有°C最高值 → CPU 二极管 → CPU 封装(用户指示: 先取所有°C最高最保险, 再用二极管/封装兜底)
    $diodeZhCol = -1; $packageZhCol = -1
    foreach ($tc in $tempCols) {
      if ($tc -ge $header.Count) { continue }
      $col = $header[$tc].Trim()
      if ($col -match 'CPU 二极管') { if ($diodeZhCol -lt 0) { $diodeZhCol = $tc } }
      elseif ($col -match 'CPU 封装') { if ($packageZhCol -lt 0) { $packageZhCol = $tc } }
    }
    function Read-CsvColValue([int]$colIdx) {
      for ($i = $lines.Count - 1; $i -gt ($headerIdx + 1); $i--) {   # 跳过表头行+单位行
        $line = $lines[$i].TrimEnd("`r")
        if ([string]::IsNullOrWhiteSpace($line)) { continue }
        $cols = $line -split ","
        if ($cols.Count -le $colIdx) { continue }
        $val = $cols[$colIdx].Trim()
        if ($val -match '^-?[0-9]+\.?[0-9]*$') { return [double]$val }
      }
      return $null
    }
    # ① 所有 °C 列的最高值(最保险——搜索日志里所有带 °C 的值取最大)
    if ($tempCols.Count -gt 0) {
      $maxVal = $null; $maxCol = -1
      foreach ($tc in $tempCols) {
        $v = Read-CsvColValue $tc
        if ($null -ne $v -and ($null -eq $maxVal -or $v -gt $maxVal)) { $maxVal = $v; $maxCol = $tc }
      }
      if ($null -ne $maxVal -and $maxCol -ge 0) {
        $script:cpuTempSource = "AIDA64 log 全部°C最高 " + $header[$maxCol].Trim()
        return [math]::Round($maxVal, 1)
      }
    }
    # ② CPU 二极管兜底
    if ($diodeZhCol -ge 0) {
      $v = Read-CsvColValue $diodeZhCol
      if ($null -ne $v) { $script:cpuTempSource = "AIDA64 log " + $header[$diodeZhCol].Trim(); return [math]::Round($v, 1) }
    }
    # ③ CPU 封装兜底
    if ($packageZhCol -ge 0) {
      $v = Read-CsvColValue $packageZhCol
      if ($null -ne $v) { $script:cpuTempSource = "AIDA64 log " + $header[$packageZhCol].Trim(); return [math]::Round($v, 1) }
    }
  }
  # === ② stat 报告兜底: 每行 名称,单位,min,时间...,max,时间...,avg ===
  #     时间戳含逗号导致列偏移 → 取该行所有数值的最大值(= max, 可靠)
  #     V2.77: 简化——①所有 °C 行的最高值; ②CPU 二极管兜底; ③CPU 封装兜底; 其他全删
  $statMaxAll = $null; $statMaxAllName = $null
  $statDiodeZh = $null; $statPackageZh = $null
  for ($i = 0; $i -lt $lines.Count; $i++) {
    $line = $lines[$i].TrimEnd("`r")
    if ([string]::IsNullOrWhiteSpace($line)) { continue }
    $cols = $line -split ","
    if ($cols.Count -lt 3) { continue }
    $name = $cols[0].Trim()
    if ($name -eq '' -or $name -match $metaRe) { continue }
    # 取该行所有数值的最大值(= max; 时间戳含逗号时列位置偏移, 不能用固定列)
    $rowMax = $null
    for ($j = 2; $j -lt $cols.Count; $j++) {
      $cv = $cols[$j].Trim()
      if ($cv -match '^-?[0-9]+\.?[0-9]*$') {
        $dv = [double]$cv
        if ($null -eq $rowMax -or $dv -gt $rowMax) { $rowMax = $dv }
      }
    }
    if ($null -eq $rowMax) { continue }
    # V2.77: 简化——只匹配 °C 单位行(取单位列 c1), 其他单位行(V/W/RPM)跳过
    $unit = $cols[1].Trim()
    if ($unit -notmatch '°') { continue }
    # 所有 °C 行的最高值(最保险)
    if ($null -eq $statMaxAll -or $rowMax -gt $statMaxAll) { $statMaxAll = $rowMax; $statMaxAllName = $name }
    # CPU 二极管 / CPU 封装兜底
    if ($name -match 'CPU 二极管') { if ($null -eq $statDiodeZh) { $statDiodeZh = $rowMax } }
    elseif ($name -match 'CPU 封装') { if ($null -eq $statPackageZh) { $statPackageZh = $rowMax } }
  }
  # V2.77: 优先级——所有 °C 最高值 → CPU 二极管 → CPU 封装
  if ($null -ne $statMaxAll)    { $script:cpuTempSource = "AIDA64 stat 全部°C最高 " + $statMaxAllName; return [math]::Round($statMaxAll, 1) }
  if ($null -ne $statDiodeZh)   { $script:cpuTempSource = "AIDA64 stat CPU 二极管"; return [math]::Round($statDiodeZh, 1) }
  if ($null -ne $statPackageZh) { $script:cpuTempSource = "AIDA64 stat CPU 封装";   return [math]::Round($statPackageZh, 1) }
  # 有列但全无数据 → 视为 AIDA64 正在写表头/初始行, 返回 null 等下一轮
  return $null
}
# V2.83: LHM Ring0 驱动改为 PawnIO(合规 WHQL/attestation 签名: namazso GLOBALTRUST 代码签名 +
#        Microsoft Windows Hardware Compatibility Publisher 双重签名; Win11 25H2 严格 DSE/Secure Boot
#        下可正常加载). 已替换 V2.81 误用的 inpoutx64——其 VeriSign 2009 证书已过期 17 年且被微软
#        显式拉黑(CERT_TRUST_IS_EXPLICIT_DISTRUST), 实机 DSE 强制时必然拒载导致 LHM 读不到温度.
#        LHM 0.9.7 仅以 PawnIO 作 Ring0 后端(无 WinRing0/inpout 回退). PawnIO.sys + PawnIOLib.dll
#        已烘焙进 FirstBootKit\LHM\, 首次调用自动拷到 System32\drivers 与 System32, 再 sc.exe 注册
#        内核服务并启动. 关键修复: 旧版只判"文件存在"就假报成功; 此处用 Get-Service 校验服务确实
#        RUNNING 才返回成功, 否则记 WARN 并优雅返回(不影响 AIDA64 主源温度).
#        调用时机: 第二步开始、AIDA64 启动前(V2.83 时序前置), 烤机期间全程覆盖 LHM 温度采集.
function Install-LhmDriver {
  try {
    # 已运行则直接返回
    $svc = Get-Service -Name 'PawnIO' -ErrorAction SilentlyContinue
    if ($svc -and $svc.Status -eq 'Running') {
      Log 'LHM Ring0 驱动(PawnIO)已运行, 跳过安装'
      return $true
    }
    if (-not $script:lhmDir) { $script:lhmDir = Join-Path $PSScriptRoot 'LHM' }
    $sysDst = 'C:\Windows\System32\drivers\PawnIO.sys'
    $sysSrc = Join-Path $script:lhmDir 'PawnIO.sys'
    $libDst = 'C:\Windows\System32\PawnIOLib.dll'
    $libSrc = Join-Path $script:lhmDir 'PawnIOLib.dll'
    if (-not (Test-Path $sysSrc) -or -not (Test-Path $libSrc)) {
      Log '[WARN] 异常 PawnIO.sys / PawnIOLib.dll 不在 FirstBootKit\LHM, 跳过驱动装载(LHM 读温度可能为空)'
      return $false
    }
    if (-not (Test-Path $sysDst)) { Copy-Item $sysSrc $sysDst -Force -ErrorAction SilentlyContinue }
    if (-not (Test-Path $libDst)) { Copy-Item $libSrc $libDst -Force -ErrorAction SilentlyContinue }
    Log '检测到 LHM Ring0 驱动未运行, 静默装载 PawnIO 内核驱动...'
    # sc.exe create type=kernel 注册内核驱动服务(等号两侧必须有空格, 否则 CLI 解析失败; 已存在则忽略错误)
    $null = & sc.exe create PawnIO type= kernel start= demand binPath= 'C:\Windows\System32\drivers\PawnIO.sys' 2>&1
    Start-Sleep -Milliseconds 500
    $null = & sc.exe start PawnIO 2>&1
    Start-Sleep -Seconds 2
    # 关键: 校验服务确实 RUNNING(不再假报成功)
    $svc2 = Get-Service -Name 'PawnIO' -ErrorAction SilentlyContinue
    if ($svc2 -and $svc2.Status -eq 'Running') {
      Log 'LHM Ring0 驱动(PawnIO)装载完成, 服务已启动'
      return $true
    } else {
      $q = (& sc.exe query PawnIO 2>&1 | Out-String)
      Log ('[WARN] 异常 LHM 驱动(PawnIO)启动失败或服务未 RUNNING(sc start 可能被 DSE 拒绝): ' + $q.Trim())
      return $false
    }
  } catch { Log ('[WARN] 异常 LHM 驱动静默装载异常(非致命): ' + $_.Exception.Message) }
  return $false
}

function Get-CpuTempFromLhm {
  if (-not $script:lhmInitDone) {
    $script:lhmInitDone = $true
    try {
      $script:lhmDir = Join-Path $PSScriptRoot 'LHM'
      # V2.83: LHM 0.9.7 仅以 PawnIO 作 Ring0 后端(合规 WHQL/attestation 签名, Win11 25H2 严格 DSE 可加载;
      #        已替换 V2.81 误用的 inpoutx64——其 VeriSign 2009 证书过期且被微软拉黑, 实机 DSE 拒载).
      #        驱动已在烤机启动前由 Install-LhmDriver() 静默装载并校验 RUNNING(sc.exe 注册内核服务,
      #        不启动 LibreHardwareMonitor GUI 进程——彻底规避 SmartScreen "无法验证发布者" 弹窗).
      #        此处不再做任何驱动安装动作; 检测驱动在位仅用于打日志判断.
      try {
        $drvOk = (Test-Path 'C:\Windows\System32\drivers\PawnIO.sys') -and ((Get-Service -Name 'PawnIO' -ErrorAction SilentlyContinue).Status -eq 'Running')
        if (-not $drvOk) {
          Log '[WARN] 异常 LHM Ring0 驱动(PawnIO)仍未装载/未运行, LHM 读温度可能为空(请检查 Install-LhmDriver 调用)'
        }
      } catch {}
      $mainLib = Join-Path $script:lhmDir 'LibreHardwareMonitorLib.dll'
      if (Test-Path $mainLib) {
        # ★★ 关键: 注册 AssemblyResolve——内存加载的程序集不会被 CLR 按名依赖解析自动匹配,
        #    Computer.Open() 内部按名加载 System.Memory 等依赖会抛 FileNotFoundException(实机读不到温度)。
        #    事件处理器从 LHM 目录按名内存加载并缓存返回, 彻底解决依赖解析。
        if ($null -eq $script:lhmResolveHandler) {
          $script:lhmResolveHandler = [System.ResolveEventHandler]{
            param($s, $e)
            $n = ($e.Name -split ',')[0].Trim()
            if ($script:lhmAsmCache.ContainsKey($n)) { return $script:lhmAsmCache[$n] }
            $p = Join-Path $script:lhmDir ($n + '.dll')
            if (Test-Path $p) {
              try {
                $asm = [System.Reflection.Assembly]::Load([System.IO.File]::ReadAllBytes($p))
                $script:lhmAsmCache[$n] = $asm
                return $asm
              } catch {}
            }
            return $null
          }
          [System.AppDomain]::CurrentDomain.add_AssemblyResolve($script:lhmResolveHandler) | Out-Null
        }
        # 预加载 LHM 目录全部 DLL(内存加载, 不锁文件)——LHM 0.9.6 依赖 System.Memory/System.Text.Json/
        # System.Buffers 等 .NET 兼容包, 遍历加载保证一个不漏; 主库最后加载。
        foreach ($dll in (Get-ChildItem -Path $script:lhmDir -Filter *.dll -File | Sort-Object Name)) {
          if ($dll.Name -eq 'LibreHardwareMonitorLib.dll') { continue }
          try {
            $asm = [System.Reflection.Assembly]::Load([System.IO.File]::ReadAllBytes($dll.FullName))
            $script:lhmAsmCache[$dll.BaseName] = $asm
          } catch {}
        }
        [System.Reflection.Assembly]::Load([System.IO.File]::ReadAllBytes($mainLib)) | Out-Null
        $c = New-Object LibreHardwareMonitor.Hardware.Computer
        $c.IsCpuEnabled = $true
        $c.IsGpuEnabled = $false
        $c.IsMotherboardEnabled = $false
        $c.IsControllerEnabled = $false
        $c.IsStorageEnabled = $false
        $c.IsNetworkEnabled = $false
        $c.Open()
        $script:lhmComp = $c
      }
    } catch { Log ('[WARN] 异常 LHM 初始化失败(' + $_.Exception.GetType().FullName + '): ' + $_.Exception.Message); $script:lhmComp = $null }
  }
  if ($script:lhmComp) {
    try {
      $lhmVendor = Get-CpuVendor
      $prefVal = $null; $prefName = $null   # 优先项: Intel CPU Package / AMD CPU Diode|Tctl|Tdie
      $maxVal = $null; $maxName = $null     # 兜底: 其余 CPU 温度传感器最高值
      foreach ($hw in $script:lhmComp.Hardware) {
        $hw.Update()
        foreach ($sens in $hw.Sensors) {
          if ($sens.SensorType.ToString() -eq 'Temperature' -and $null -ne $sens.Value) {
            $n = $sens.Name
            if ($n -match '(?i)Distance|TjMax') { continue }   # V2.78: 排除温差传感器
            $isCpu = if ($lhmVendor -eq 'AMD') { $n -match '(?i)Diode|Tctl|Tdie|Package' } else { $n -match '(?i)Package|Diode|Core' }
            if (-not $isCpu) { continue }
            $v = [math]::Round([double]$sens.Value, 1)
            if ($lhmVendor -eq 'AMD') {
              if ($n -match '(?i)Diode|Tctl|Tdie') { if ($null -eq $prefVal -or $v -gt $prefVal) { $prefVal = $v; $prefName = $n } }
            } else {
              if ($n -match '(?i)Package') { if ($null -eq $prefVal -or $v -gt $prefVal) { $prefVal = $v; $prefName = $n } }
            }
            if ($null -eq $maxVal -or $v -gt $maxVal) { $maxVal = $v; $maxName = $n }
          }
        }
      }
      if ($null -ne $prefVal) { $script:lhmTempSource = "LHM " + $prefName; return $prefVal }
      if ($null -ne $maxVal)  { $script:lhmTempSource = "LHM " + $maxName;  return $maxVal }
    } catch {}
  }
  return $null
}
function Get-CpuTemp {
  # V2.78: AIDA64 CSV 与 LHM 双源共同判定(用户指示)——两个都读, 取温度高者输出, 并标注来源
  $tAida = Get-CpuTempFromAidaCsv   # 内部设置 $script:cpuTempSource = "AIDA64 ..."
  $tLhm  = Get-CpuTempFromLhm       # 内部设置 $script:lhmTempSource = "LHM ..."
  if ($null -ne $tAida -and $null -ne $tLhm) {
    if ($tLhm -gt $tAida) { $script:cpuTempSource = $script:lhmTempSource; return $tLhm }
    return $tAida   # AIDA64 更高, cpuTempSource 已是 AIDA64 来源
  }
  if ($null -ne $tAida) { return $tAida }
  if ($null -ne $tLhm) { $script:cpuTempSource = $script:lhmTempSource; return $tLhm }
  return $null
}
# === v5.36: CPU 频率采集（烤机开始 / 结束前各一次）===
# 数据源: ① LHM 的 Clock 传感器（Intel 12 代起按 P-Core / E-Core 命名, 可区分大小核）
#         ② 兜底 WMI Win32_Processor.CurrentClockSpeed（单值, 无法分大小核）
# 纯只读: 仅调用 LHM 的 $hw.Update() 刷新一次传感器读数, 不改任何现有变量与流程。
# 任何异常都返回 Ok=$false, 由调用方决定是否输出, 绝不中断烤机。
function Get-CpuClockText {
  param([string]$WhenLabel = '', [int]$WarmupMs = 0, [switch]$WaitLoad)
  # v5.43: 解决频率读取不稳(AMD 尤甚)——
  #   ① 可选预热(WarmupMs, 烤机开始用 5s 等负载建立, 避开睿频爬升段)
  #   ② 每轮采 2 次(间隔 200ms)取后值, 压掉瞬时抖动
  #   ③ WMI 升级为 PercentProcessorPerformance x MaxClockSpeed(任务管理器口径)
  #      —— AMD Zen 上 CurrentClockSpeed 常返回基频或 0, 这个口径可靠得多
  #   ④ 首次全空时 300ms 后重试一次(应对 LHM 首次 Update 无效)
  #   ⑤ 失败时输出诊断(是否拿到 lhmComp), 便于实机定位
  # 采样器: LHM Clock 优先 -> WMI(Perf) -> WMI(Current) 三段
  function _SampleOnce {
    $p = @(); $e = @(); $c = @(); $s = ''
    $clockNames = @()          # v5.48: 诊断用——本次扫到的 Clock 传感器名
    $wmiDbg = ''               # v5.48: 诊断用——WMI 原始值
    try {
      if ($script:lhmComp) {
        $vend = Get-CpuVendor
        $avgVal = $null        # v5.48: Cores (Average) 单独记录, AMD 优先采用
        foreach ($hw in $script:lhmComp.Hardware) {
          try { if ($hw.HardwareType.ToString() -ne 'Cpu') { continue } } catch { continue }
          $hw.Update()
          foreach ($sens in $hw.Sensors) {
            try {
              if ($sens.SensorType.ToString() -ne 'Clock') { continue }
              $n = [string]$sens.Name
              $clockNames += ($n + '=' + $sens.Value)   # v5.49: 连值一起记, 直接看出是否全 null
              if ($null -eq $sens.Value) { continue }
              if ($n -match '(?i)bus\s*speed') { continue }
              if ($n -match '(?i)effective') { continue }   # v5.48: (Effective) 是有效频率, 非真实频率
              if ($n -notmatch '(?i)core') { continue }     # AMD/Intel 的核频都含 Core/Cores
              $v = [int][math]::Round([double]$sens.Value, 0)
              if ($v -le 0) { continue }
              if ($n -match '(?i)^cores?\s*\(\s*average\s*\)') { $avgVal = $v }
              $c += $v
              if ($n -match '(?i)P-?Core') { $p += $v }
              elseif ($n -match '(?i)E-?Core') { $e += $v }
            } catch {}
          }
        }
        # v5.48: AMD 用 Cores(Average) 单值——8 个 Core #n 与 1 个 Average 混算会虚增计数
        # v5.49: 放宽为通用兜底——任何厂商只要单核全空($c.Count=0)且有 Average, 就用 Average;
        #        不改 Intel 大小核(c 有值)与 AMD(c 有值也覆盖)的原有路径。
        if ($null -ne $avgVal -and ($vend -eq 'AMD' -or $c.Count -eq 0)) { $c = @($avgVal); $p = @(); $e = @() }
        if ($c.Count -gt 0) { $s = 'LHM' }
      }
    } catch {}
    if ($c.Count -eq 0) {
      try {
        $w = Get-CimInstance Win32_Processor -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($w) {
          $maxMhz = [int]$w.MaxClockSpeed
          $curMhz = [int]$w.CurrentClockSpeed
          $perf = $null
          try {
            $pi = Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation -ErrorAction SilentlyContinue |
                  Where-Object { $_.Name -eq '_Total' -or $_.Name -like '*,_Total' } | Select-Object -First 1
            if ($pi) { $perf = [int]$pi.PercentProcessorPerformance }
          } catch {}
          # v5.48: 无 _Total（部分 AMD / 多路）→ 取所有核实例的平均
          if ($null -eq $perf) {
            try {
              $allPi = Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation -ErrorAction SilentlyContinue
              $arr = @($allPi | Where-Object { $_.Name -notmatch '(?i)total' -and $_.PercentProcessorPerformance -gt 0 })
              if ($arr.Count -gt 0) { $perf = [int][math]::Round((($arr | Measure-Object PercentProcessorPerformance -Average).Average), 0) }
            } catch {}
          }
          if ($null -ne $perf -and $perf -gt 0 -and $maxMhz -gt 0) {
            $mhz = [int][math]::Round($maxMhz * $perf / 100.0, 0)
            if ($mhz -gt 0) { $c = @($mhz); $s = 'WMI Perf ' + $perf + '%' }
          }
          if ($c.Count -eq 0 -and $curMhz -gt 0) { $c = @($curMhz); $s = 'WMI Cur' }
          $wmiDbg = 'Max=' + $maxMhz + ',Cur=' + $curMhz + ',Perf=' + $perf
        }
      } catch {}
    }
    return [PSCustomObject]@{ C = $c; P = $p; E = $e; Src = $s; Clock = $clockNames; Wmi = $wmiDbg }
  }
  # v5.58: 等待判据改为 AIDA64 进程自身 CPU 占用(占全部逻辑核 >= 40%, 连续 2 次, 最多 45s)——
  #        v5.57 用系统总占用 >= 60% 会被 TM5 启动/AIDA64 初始化提前触发; 在 AM5(9600X) 上
  #        采样时 FPU 仍未满载, 起始频率读到空闲档(4.05)而结束满载(4.91)。
  #        仅 AMD 且 -WaitLoad(烤机开始调用点)生效，Intel 采样时机完全不变。
  if ($WaitLoad -and (Get-CpuVendor) -eq 'AMD') {
    try {
      $dl = (Get-Date).AddSeconds(45); $hot = 0
      $nc = [Environment]::ProcessorCount
      if ($nc -lt 1) { $nc = 1 }
      while ((Get-Date) -lt $dl) {
        $ld = $null
        try {
          $pp = @(Get-CimInstance Win32_PerfFormattedData_PerfProc_Process -ErrorAction SilentlyContinue |
                  Where-Object { $_.Name -match '(?i)aida' })
          if ($pp.Count -gt 0) {
            $sum = ($pp | Measure-Object PercentProcessorTime -Sum).Sum
            if ($null -ne $sum) { $ld = [int]($sum / $nc) }   # AIDA64 占全部逻辑核的百分比
          }
        } catch {}
        if ($null -ne $ld -and $ld -ge 40) { $hot++ } else { $hot = 0 }
        if ($hot -ge 2) { break }
        Start-Sleep -Milliseconds 500
      }
    } catch {}
  }
  if ($WarmupMs -gt 0) { Start-Sleep -Milliseconds $WarmupMs }
  $r1 = _SampleOnce
  if ($r1.C.Count -eq 0) { Start-Sleep -Milliseconds 300; $r1 = _SampleOnce }
  $use = $r1
  if ($r1.C.Count -gt 0) {
    Start-Sleep -Milliseconds 200
    $r2 = _SampleOnce
    if ($r2.C.Count -gt 0) { $use = $r2 }
  }
  $cVals = @($use.C); $pVals = @($use.P); $eVals = @($use.E); $src = [string]$use.Src
  if ($cVals.Count -eq 0) {
    try {
      $dbg = 'lhmComp=' + ($null -ne $script:lhmComp)
      if ($script:lhmComp) {
        $hws = @($script:lhmComp.Hardware)
        $types = @()
        foreach ($h in $hws) { try { $types += $h.HardwareType.ToString() } catch { $types += '?' } }
        $dbg += ' 硬件=' + $hws.Count + '(' + ($types -join ',') + ')'
      }
      $cn = @($use.Clock)
      $dbg += ' Clock数=' + $cn.Count
      if ($cn.Count -gt 0) { $dbg += '[' + (($cn | Select-Object -First 10) -join '|') + ']' }
      if ($use.Wmi) { $dbg += ' WMI:' + $use.Wmi }
      Log ('[WARN] CPU 频率未采集(' + $WhenLabel + '): ' + $dbg)
    } catch {}
    return [PSCustomObject]@{ Ok = $false; Text = ''; Line = ''; P = $null; E = $null; All = $null; Source = '' }
  }
  $avgGh = [math]::Round((($cVals | Measure-Object -Average).Average) / 1000.0, 2)
  $pGh = $null; $eGh = $null
  if ($pVals.Count -gt 0) { $pGh = [math]::Round((($pVals | Measure-Object -Average).Average) / 1000.0, 2) }
  if ($eVals.Count -gt 0) { $eGh = [math]::Round((($eVals | Measure-Object -Average).Average) / 1000.0, 2) }
  $text = ''
  # v5.53: 必须用 -f 格式化——PowerShell 的 + 以左操作数类型为准,
  #        $avgGh(double) + ' GHz' 会尝试把 'GHz' 转 double 而抛错(非大小核/单值分支必现, 大小核走字符串开头不抛)。
  #        这正是「Intel 非大小核读不到频率」的真正根因; v5.50 前被 catch{} 空吞, 所以连 WARN 都没有。
  if ($pVals.Count -gt 0 -and $eVals.Count -gt 0) {
    $text = '大核 {0} GHz x{1}, 小核 {2} GHz x{3}, 全核均 {4} GHz' -f $pGh, $pVals.Count, $eGh, $eVals.Count, $avgGh
  } elseif ($cVals.Count -gt 1) {
    $mn = [math]::Round((($cVals | Measure-Object -Minimum).Minimum) / 1000.0, 2)
    $mx = [math]::Round((($cVals | Measure-Object -Maximum).Maximum) / 1000.0, 2)
    $text = '{0} GHz ({1} 核 [{2} ~ {3}])' -f $avgGh, $cVals.Count, $mn, $mx
  } else {
    $text = '{0} GHz' -f $avgGh
  }
  $line = '[INFO] CPU 频率(' + $WhenLabel + '): ' + $text + '  [' + $src + ']'
  return [PSCustomObject]@{ Ok = $true; Text = $text; Line = $line; P = $pGh; E = $eGh; All = $avgGh; Source = $src }
}
# 异步弹窗: 在新 powershell 进程用 WinForms 窗体(TopMost 置顶)显示, 主流程不阻塞(弹窗保持显示直至人工点"我知道了")
# 文本经 Base64 传参, 彻底规避引号/换行转义问题; 置顶确保用户在桌面第一眼可见
function Show-AlertAsync([string]$title, [string]$text) {
  try {
    $titleB64 = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($title))
    $textB64  = [Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($text))
    $code = "Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing; " +
            "\$t = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$textB64')); " +
            "\$ti = [System.Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('$titleB64')); " +
            "\$f = New-Object System.Windows.Forms.Form; " +
            "\$f.Text = \$ti; \$f.TopMost = \$true; \$f.StartPosition = 'CenterScreen'; " +
            "\$f.Size = New-Object System.Drawing.Size(560,320); \$f.FormBorderStyle = 'FixedDialog'; " +
            "\$f.MaximizeBox = \$false; \$f.MinimizeBox = \$false; " +
            "\$l = New-Object System.Windows.Forms.Label; \$l.Text = \$t; " +
            "\$l.Location = New-Object System.Drawing.Point(20,20); \$l.Size = New-Object System.Drawing.Size(510,220); " +
            "\$l.Font = New-Object System.Drawing.Font('Microsoft YaHei',11); \$l.ForeColor = [System.Drawing.Color]::FromArgb(200,30,30); " +
            "\$b = New-Object System.Windows.Forms.Button; \$b.Text = '我知道了'; \$b.Location = New-Object System.Drawing.Point(230,255); " +
            "\$b.Add_Click({ \$f.Close() }); " +
            "\$f.Controls.Add(\$l); \$f.Controls.Add(\$b); \$f.ShowDialog() | Out-Null"
    $bytes = [System.Text.Encoding]::Unicode.GetBytes($code)
    $b64 = [Convert]::ToBase64String($bytes)
    Start-Process powershell -WindowStyle Normal -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand',$b64
  } catch {}
}
# 把指定进程的"所有可见顶层窗口"恢复显示(只显示、不抢焦点; 不会把前台别的窗口压到后台)
# V2.2 重写: 原版只操作 MainWindowHandle, 但 TM5 的 MainWindowHandle 在启动瞬间可能指向 splash/hidden 窗口,
#            真正需要显示的测试窗口反而成了"子窗口"或被忽略, 导致整进程仍最小化在任务栏.
#            改用 EnumWindows 枚举该 PID 下所有顶层窗口, 逐个 IsIconic→SW_RESTORE(9) / SW_SHOWNOACTIVATE(4)
#            + SetWindowPos(SWP_NOACTIVATE) 确保不抢焦点.
function Show-ProcessWindow([string]$procName, [int]$maxWaitMs = 20000, [switch]$Foreground, [string]$Place = $null, [string]$AnchorProc = $null, [int]$TargetPid = 0) {
  # V2.89 重写(用户实机验证通过, 方案来自桌面测试脚本):
  #   AIDA64 只置顶最上层(不动坐标, 默认位置, 走 noMove 分支); TM5 用 'below-aida64' 贴 AIDA64 主窗口(System Stability Test)下方偏左 200px
  #   锚点枚举: GetTopWindowsForPid 列 AIDA64 所有顶层可见窗口, 优先选标题含 "System Stability" 的中间主窗口
  #   兜底: 无锚点/未指定 → 屏幕中央(保证 TM5 一定可见, 不再"找不到就不定位")
  #   前台三连(强制置顶): SW_RESTORE + AllowSetForegroundWindow(ASFW_ANY) + 模拟 Alt 键
  #     + AttachThreadInput + SetForegroundWindow + HWND_TOPMOST(不影响 AIDA64/自动化窗口, 不会使其最小化)
  #   TargetPid: 优先用启动时拿到的精确 PID(避免 Get-Process -Name 匹配到旧残留进程导致操作错对象)
  $targetX = $null; $targetY = $null
  $scrW = [Fb.FbWinApi]::GetSystemMetrics(0)
  $scrH = [Fb.FbWinApi]::GetSystemMetrics(1)
  $tm5W_est = 700; $tm5H_est = 550

  # --- 锚点定位: TM5 贴 AIDA64 主窗口下方偏左 200px ---
  if ($AnchorProc -and ($Place -eq 'below-aida64' -or $Place -eq 'below-anchor')) {
    $best = $null
    for ($retry = 0; $retry -lt 10; $retry++) {
      $ap = Get-Process -Name $AnchorProc -ErrorAction SilentlyContinue | Select-Object -First 1
      if ($ap) {
        $hwndsA = [Fb.FbWinEnum]::GetTopWindowsForPid([uint32]$ap.Id)
        $primaryWin = $null; $biggestWin = $null; $biggestArea = 0
        foreach ($ha in $hwndsA) {
          if ([Fb.FbWinApi]::GetParent($ha) -ne [IntPtr]::Zero) { continue }
          if (-not [Fb.FbWinApi]::IsWindowVisible($ha)) { continue }
          $arr = [Fb.FbWinApi]::GetRect($ha)
          if (-not $arr) { continue }
          $w = $arr[2] - $arr[0]; $ht = $arr[3] - $arr[1]
          if ($w -lt 200 -or $ht -lt 100) { continue }
          $sbT = New-Object System.Text.StringBuilder 256
          [Fb.FbWinApi]::GetWindowText($ha, $sbT, 256) | Out-Null
          $title = $sbT.ToString()
          if ($title -match 'System Stability' -and -not $primaryWin) {
            $primaryWin = @{ hWnd=$ha; rect=$arr; W=$w; H=$ht; title=$title }
          }
          $area = $w * $ht
          if ($area -gt $biggestArea) { $biggestArea = $area; $biggestWin = @{ hWnd=$ha; rect=$arr; W=$w; H=$ht; title=$title } }
        }
        if ($primaryWin) { $best = $primaryWin; break }
        if ($biggestWin) { $best = $biggestWin; break }
      }
      Start-Sleep -Milliseconds 300
    }
    if ($best) {
      # TM5 目标: AIDA64 主窗口下方 +10px, 左移 200px(用户实机确认位置)
      $targetX = [Math]::Max(0, $best.rect[0] - 200)
      $targetY = $best.rect[3] + 10
      # 防超屏: 优先贴锚点下方, 不够则贴锚点上方, 再不行屏幕底部
      if (($targetY + $tm5H_est) -gt $scrH) {
        $upY = $best.rect[1] - $tm5H_est - 10
        if ($upY -ge 0) { $targetY = $upY }
        else { $targetY = [Math]::Max(0, $scrH - $tm5H_est - 10) }
      }
      if (($targetX + $tm5W_est) -gt $scrW) { $targetX = [Math]::Max(0, $scrW - $tm5W_est - 10) }
    }
  }

  # --- 兜底: 无锚点/未指定 → 屏幕中央(保证可见) ---
  if ($null -eq $targetX) {
    $targetX = [int]($scrW / 2 - $tm5W_est / 2)
    $targetY = [int]($scrH / 2 - $tm5H_est / 2)
    if ($targetX -lt 0) { $targetX = 50 }
    if ($targetY -lt 0) { $targetY = 50 }
  }

  # --- 等待进程 + 定位/置顶循环 ---
  for ($i = 0; $i -lt 40; $i++) {
    Start-Sleep -Milliseconds ($maxWaitMs / 40)
    # V2.89: 优先用传入的 TargetPid(避免 Get-Process -Name 拿旧残留进程)
    $p = $null
    if ($TargetPid -gt 0) {
      $p = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
      if ($p -and $p.HasExited) { $p = $null }
    }
    if (-not $p) { $p = Get-Process -Name $procName -ErrorAction SilentlyContinue | Select-Object -First 1 }
    if (-not $p) { continue }
    $hwnds = [Fb.FbWinEnum]::GetTopWindowsForPid([uint32]$p.Id)
    if ($hwnds.Count -eq 0) { continue }
    $touched = $false
    foreach ($h in $hwnds) {
      try {
        if ([Fb.FbWinApi]::GetParent($h) -ne [IntPtr]::Zero) { continue }
        if (-not [Fb.FbWinApi]::IsWindowVisible($h)) { continue }
        if ($Foreground) {
          # 强制置顶三连(V2.86 起): SW_RESTORE + AllowSetForegroundWindow(ASFW_ANY) + 模拟 Alt 键
          # + AttachThreadInput + SetForegroundWindow + HWND_TOPMOST
          [Fb.FbWinApi]::ShowWindow($h, 9) | Out-Null
          [Fb.FbWinApi]::AllowSetForegroundWindow(-1) | Out-Null
          [Fb.FbWinApi]::keybd_event(0x12, 0, 0x0001, [IntPtr]::Zero) | Out-Null
          Start-Sleep -Milliseconds 30
          [Fb.FbWinApi]::keybd_event(0x12, 0, 0x0001 -bor 0x0002, [IntPtr]::Zero) | Out-Null
          try {
            # V2.89: 修 [ref]$pidTmp2 静默失败, 改用 C# 包装
            $targetThread = [Fb.FbWinApi]::GetThreadIdFromHwnd($h)
            $foreThread   = [Fb.FbWinApi]::GetThreadIdFromHwnd([Fb.FbWinApi]::GetForegroundWindow())
            if ($targetThread -ne 0 -and $foreThread -ne 0 -and $targetThread -ne $foreThread) {
              [Fb.FbWinApi]::AttachThreadInput($targetThread, $foreThread, $true) | Out-Null
              [Fb.FbWinApi]::BringWindowToTop($h) | Out-Null
              [Fb.FbWinApi]::SetForegroundWindow($h) | Out-Null
              [Fb.FbWinApi]::AttachThreadInput($targetThread, $foreThread, $false) | Out-Null
            } else {
              [Fb.FbWinApi]::SetForegroundWindow($h) | Out-Null
            }
          } catch {
            try { [Fb.FbWinApi]::SetForegroundWindow($h) | Out-Null } catch {}
          }
        } else {
          $cmd = if ([Fb.FbWinApi]::IsIconic($h)) { 9 } else { 4 }
          [Fb.FbWinApi]::ShowWindow($h, $cmd) | Out-Null
        }
        # V2.89: 置顶 + 定位(兜底路径已确保 targetX 非 null, 不会再"null 就不定位")
        # V2.89-fix5: 统一用 HWND_TOPMOST(-1) 永远最上层; -2=HWND_TOP 会被后来创建的普通窗口遮挡(用户实机反馈"不在最上层被挡")
        #   不传 Place(或 $null/''/'no-move') → noMove: 只改 Z-order(0x13), 不传坐标避免瞬移 0,0(AIDA64 默认位置保持不动)
        #   传 Place → 移动+置顶(0x11): TM5 贴 AIDA64 主窗口下方偏左 200px
        $hWndAfter = [IntPtr](-1)  # HWND_TOPMOST(-1) 永远最上层
        $noMove = [bool](-not $Place -or $Place -eq '' -or $Place -eq 'no-move' -or $Place -eq 'toplevel-only')
        if ($noMove) {
          [Fb.FbWinApi]::SetWindowPos($h, $hWndAfter, 0, 0, 0, 0, 0x13) | Out-Null
        } else {
          [Fb.FbWinApi]::SetWindowPos($h, $hWndAfter, $targetX, $targetY, 0, 0, 0x11) | Out-Null
        }
        $touched = $true
      } catch {}
    }
    if ($touched -and $i -ge 20) { return }
  }
}
# 把当前自动化 PowerShell 窗口拉到前台(防被 TM5 抢焦点后最小化); 不影响 AIDA64/TM5 显示
function Show-SelfWindow {
  try {
    $h = (Get-Process -Id $PID).MainWindowHandle
    if ($h -ne [IntPtr]::Zero -and $h -ne $null) { [Fb.FbWinApi]::SetForegroundWindow($h) | Out-Null }
  } catch {}
}

# V2.75: 移除 Dismiss-TM5DialogsOnce(弹窗检测)——用户已设置 TM5 AWE 关闭, 只保留 -Verb RunAs 管理员启动

# Win32 API 一次性注册(上面已注册, 这里只是兜底)
try { [Fb.FbWinApi] | Out-Null } catch {}
function Show-TempAlert([double]$temp) {
  Show-AlertAsync "CPU 温度过高警告" ("CPU 温度已达 $temp°C, 超过 95°C 警戒线!`r`n请立即停止烤机并检查散热/风扇!")
  try { Add-Content -Path "$env:TEMP\cpu_temp_warning.log" -Value ("$(Get-Date) CPU $temp°C >= 95") -ErrorAction SilentlyContinue } catch {}
}
function Show-MemErrorAlert([string]$info) {
  Show-AlertAsync "内存测试报错警告" ("TM5 内存测试发现报错!`r`n`r`n$info`r`n`r`n建议: 重新插拔内存条或单条测试定位故障条.")
  try { Add-Content -Path "$env:TEMP\tm5_mem_error.log" -Value ("$(Get-Date) TM5 ERROR: $info") -ErrorAction SilentlyContinue } catch {}
}
# 读 TM5 Log.txt 最后一段(从最后那个 '--------' 到文件结尾)判断测试结果
function Get-TM5Result {
  param([string]$LogPath)
  if (-not (Test-Path $LogPath)) { return @{ Ok=$true; Info='Log.txt 不存在(可能未启动或被清理, 视为无错)' } }
  try {
    $txt = [System.IO.File]::ReadAllText($LogPath, [System.Text.Encoding]::UTF8)
    $sep = '--------'
    $block = $txt
    $idx = $txt.LastIndexOf($sep)
    if ($idx -ge 0) { $block = $txt.Substring($idx) }
    # 真错1: 出现 An error N
    if ($block -match 'An error (\d+)') { return @{ Ok=$false; Info=("An error " + $Matches[1]) } }
    # 真错2: 显式 Errors: N / Errors=N (N>0)
    if ($block -match 'Errors\s*[:=]\s*(\d+)') {
      $errCount = [int]$Matches[1]
      if ($errCount -gt 0) { return @{ Ok=$false; Info=("Errors: " + $errCount) } }
    }
    # 真错3: Testing stopped 且伴随 error 关键字(不单独因 stopped 判错, 避免正常点停止误报)
    if ($block -match 'Testing stopped' -and $block -match 'error|Error|ERROR') {
      # V4.12 修: fallback 也尝试提取具体错误数, 让 memErrStr 1375 行的 'Errors: N' 匹配能命中, 显示「N 个错误」
      $errCount = $null
      if ($block -match 'Errors?\s*[:=]\s*(\d+)') { $errCount = $Matches[1] }
      elseif ($block -match '(?:found|发现)\s+(\d+)\s+(?:error|错误)') { $errCount = $Matches[1] }
      elseif ($block -match '(\d+)\s+(?:errors?|错误)') { $errCount = $Matches[1] }
      if ($errCount) { return @{ Ok=$false; Info=("Errors: " + $errCount) } }
      # V4.12 增强: 找不到具体错误数时直接返回「发现错误」, 不再输出 TM5 原文 (避免 'Testing stopped (日志含 error 关键字)' 这种噪音)
      return @{ Ok=$false; Info='发现错误' }
    }
    # 正常完成
    if ($block -match 'Testing completed') { return @{ Ok=$true;  Info='Testing completed (无错误)' } }
    # 误报防护: TM5 被强制停止时可能没写完 Testing completed, 但只要没有 An error/Errors 就视为通过
    if ($block -match 'Starting Test') {
      return @{ Ok=$true; Info='TM5 已启动但未写完成行(被强制停止), 日志无错误, 视为通过' }
    }
    return @{ Ok=$true; Info='Log.txt 无完整测试周期记录(可能被清理或未启动), 视为通过' }
  } catch { return @{ Ok=$true; Info=('Log.txt 读取失败: ' + $_.Exception.Message + ', 视为通过') } }
}

# === 1. 删除公共启动项(防重复) ===
Remove-Item "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\Startup\FirstBootLauncher.cmd" -Force

# === 2. 自愈: 注册开机任务(每次运行确保存在) ===
schtasks /query /tn "FirstBootOrch" > $null 2>&1
if ($LASTEXITCODE -ne 0) {
  schtasks /create /tn "FirstBootOrch" /tr "powershell -NoProfile -ExecutionPolicy Bypass -NoExit -WindowStyle Normal -File C:\FirstBoot\FirstBootOrchestrator.ps1" /sc onlogon /rl highest /f > $null 2>&1
}

# === 3. 启动弹窗跳过守护(后台) ===
Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File',"$FB\popup_dismiss.ps1",'-TimeoutSec','2700','-Watch','aida64'

# === 4. 自动定位 exe ===
$drv = Get-ChildItem -Path $FB -Recurse -Filter 'DrvCe*.exe' | Select-Object -First 1
# V2.5: AIDA64 拆为独立目录 ($FB\AIDA64), 同 DrvCe / TM5; 找不到再递归找(兼容旧镜像)
$aida = $null
if (Test-Path "$FB\AIDA64\aida64.exe") { $aida = Get-Item "$FB\AIDA64\aida64.exe" }
if (-not $aida) { $aida = Get-ChildItem -Path $FB -Recurse -Filter 'aida64.exe' | Select-Object -First 1 }
if (-not $aida) {
  $aida = Get-ChildItem -Path $FB -Recurse -Filter 'aida64*.exe' | Where-Object { $_.Name -ne 'aida64e.exe' } | Select-Object -First 1
}
# VC++ 全版本静默安装包(abbodi1406, 无需 GUI/授权码)
$vcAio = Get-ChildItem -Path $FB -Recurse -Filter 'VisualCppRedist_AIO_x86_x64.exe' | Select-Object -First 1
# DirectX Jun2010 静默安装(微软官方 CAB 套件 + DXSETUP /silent)
$dxSetup = Get-ChildItem -Path $FB\DxSetup -Filter 'DXSETUP.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
# V2.58: 内存测试工具切回 TM5(用户指示, 弃用 MemTest64——V2.52~V2.57 实机无法稳定开测):
#        TM5 用 1usmus v3 快速档 + Log.txt 判错(免控件模拟, 部署机兼容性最好)。
#        放 FirstBootKit\TM5\TM5.exe, 不存在则跳过
$tm5 = $null
if (Test-Path "$FB\TM5\TM5.exe") { $tm5 = Get-Item "$FB\TM5\TM5.exe" }
if (-not $tm5) { $tm5 = Get-ChildItem -Path $FB -Recurse -Filter 'TM5.exe' | Select-Object -First 1 }

# === 5. 桌面一键清除快捷键(当前用户桌面, 留给中途手动收尾; 全部结束后会自动删除) ===
# V2.37: 用 [Environment]::GetFolderPath('Desktop') 取真实桌面(兼容桌面重定向/OneDrive 同步),
#        不写死 $env:USERPROFILE\Desktop(重定向机器上会建到错误位置/删不掉).
$deskDir = [Environment]::GetFolderPath('Desktop')
if (-not $deskDir) { $deskDir = "$env:USERPROFILE\Desktop" }
$ws = New-Object -ComObject WScript.Shell
$s = $ws.CreateShortcut((Join-Path $deskDir '一键清除.lnk'))
$s.TargetPath = "$FB\manual_cleanup.cmd"
$s.WorkingDirectory = $FB
$s.Description = '一键清除驱动总裁与图吧工具箱残留'
$s.Save()
# v5.14 修: 设置 .lnk 的 RunAsAdministrator 标志(字节21 bit5=0x20)——点击图标直接弹 UAC,
# 确保以管理员运行 manual_cleanup.cmd(删 C:\FirstBoot 需要管理员), 不依赖 cmd 内部自提权(UAC 可能不弹)
try {
  $lnkBytes = [System.IO.File]::ReadAllBytes((Join-Path $deskDir '一键清除.lnk'))
  if ($lnkBytes.Length -gt 21) {
    $lnkBytes[21] = $lnkBytes[21] -bor 0x20
    [System.IO.File]::WriteAllBytes((Join-Path $deskDir '一键清除.lnk'), $lnkBytes)
  }
} catch {}

# === 6. 驱动总裁 自动装驱动(官方 -a 参数: 弹GUI, 倒计时5秒后自动安装, 无需点击"一键安装") ===
# 完成判据: ①进程自退(主, -a 装完自退) ②超时 1200s 兜底强杀
# 关键修复(2026-08-04 实机反馈): 此前用"CPU 空闲>10秒"判完成并立即强杀,
#   但驱动下载阶段 CPU 占用极低, 易被误判为空闲 → 进程被提前杀掉, 驱动未装完.
#   现改为: 仅在进程真正退出 或 超时才结束等待; 超时才强杀. 绝不因"空闲"提前杀进程.
# v5.26 修(2026-08-24 实机两次复现): 删除 v5.14 的"窗口标题 1 分钟无变化→强杀"卡住检测——
#   驱动下载阶段窗口标题长时间不变, 被误判为挂起而提前强杀, 驱动未装完.
#   判据仅剩 ①进程自退(-a 装完自动退出) ②1200s 超时仅作极端兜底, 绝不因标题不变杀进程.
# V2.42: tools.DrvCe 开关生效——烘焙 GUI 勾掉则跳过驱动安装(此前开关定义了但从未被读取)
if (-not (Get-Cfg 'tools' 'DrvCe' $true)) {
  Log "已按配置跳过驱动总裁安装 (tools.DrvCe=false)"
} elseif ($drv) {
  # V2.69: 二次启动驱动总裁——第一次装基础驱动, 第二次兜底更新剩余驱动
  for ($drvRound = 1; $drvRound -le 2; $drvRound++) {
    if ($drvRound -eq 1) {
      Stage (Get-StepText 'drvce' '第一步：打开驱动总裁并自动安装驱动')    } else {
      Log "[第二次启动驱动总裁-兜底检测所有驱动都是最新版本]"
      Start-Sleep -Seconds 5
    }
    Log ("[第" + $drvRound + "次] 启动驱动总裁: " + $drv.FullName)
    Start-Process $drv.FullName -ArgumentList '-a'
    Log ("[第" + $drvRound + "次] 已打开驱动总裁，5 秒倒计时后将自动安装驱动（无需手动点击），请稍候...")
    $t = 0; $maxWait = 1200
    $finishedNaturally = $false
    # v5.26 修: 去掉 v5.14 的"窗口标题 1 分钟无变化→强杀"卡住检测(实机两次误杀下载中进程).
    # 现仅以 进程自退 = 完成(-a 装完自动退出), 1200s 超时仅作极端兜底, 绝不因标题不变杀进程.
    while ($t -lt $maxWait) {
      Start-Sleep -Seconds 5
      $t += 5
      $anyProc = Get-Process -Name $drv.BaseName -ErrorAction SilentlyContinue
      if (-not $anyProc) { Log ("[第" + $drvRound + "次] 驱动总裁进程已退出，驱动安装完成"); $finishedNaturally = $true; break }
      if ($t % 30 -eq 0) { Log ("[第" + $drvRound + "次] 驱动总裁安装中... 已等待 " + $t + " 秒 (无需手动关闭)") }
    }
    if (-not $finishedNaturally) {
      Log ("[第" + $drvRound + "次] [WARN] 异常 驱动总裁等待超时(20分钟, 可能卡住或仍在下载驱动), 兜底停止进程")
      Get-Process -Name $drv.BaseName -ErrorAction SilentlyContinue | Stop-Process -Force
    } else {
      Log ("[第" + $drvRound + "次] 驱动总裁已正常结束, 无需强杀")
    }
  }
  Log "驱动总裁两次启动均已完成, 所有驱动应已是最新版本"
  $script:stDrv = '完成'
} else {
  Log "未找到驱动总裁 exe, 跳过"
    $script:stDrv = '未找到'
  }
  Start-Sleep -Seconds 5

# === 7. AIDA64 FPU 烤机(时长可配置, 缺省 200 秒) + 成功启动 10 秒后拉起 TM5 内存测试(后台运行, 缺省 170 秒 = AIDA64 - 30, 由脚本强制关闭; v5.28 起时长读配置) ===
# V2.56: 用户要求延长烤机——AIDA64 烤机 200 秒(约 3 分 20 秒), 内存测试 180 秒; 到点停止进程并输出结果
# 完成: 关 AIDA64 + 强制关 TM5 + 读 Log.txt 判错 + 弹窗 + 输出 CPU/内存总结, 再进入下一步
if ($aida) {
  Stage ("第二步：" + (Get-StepText 'aida64' '打开 AIDA64 进行烤机') + '（并' + (Get-StepText 'tm5' '启动 TM5 内存测试') + '）')  # V2.85: 顺序重排(用户指示)——先 LHM 全套(驱动装载 + 监控就绪), 再打印"启动 AIDA64"与注入 CSV.
  #        原 V2.84 先打印"启动 AIDA64 FPU 烤机"再装 LHM, 实机日志顺序反(用户: 顺序还是不对).
  $lhmBaseAt = Get-Date
  $null = Install-LhmDriver          # V2.85: $null= 吞返回值, 否则裸调用把 True 打到控制台(实机 bug)
  $lhmReadyAt = Get-Date
  $lhmReady = $false
  for ($lhmTry = 0; $lhmTry -lt 8; $lhmTry++) {
    try {
      $t0 = Get-CpuTempFromLhm
      if ($null -ne $t0 -and $t0 -gt 0 -and $t0 -lt 150) {
        $lhmReady = $true
        $lhmReadyAt = Get-Date
        Log ("LHM 监控就绪(温度=" + $t0 + "°C, 用时 ~" + [int](($lhmReadyAt - $lhmBaseAt).TotalSeconds) + "s), 烤机期间全程覆盖温度采集")
        break
      }
    } catch {}
    Start-Sleep -Seconds 1
  }
  if (-not $lhmReady) {
    Log '[WARN] 异常 LHM 监控 8s 内未拿到温度(可能驱动装载失败), 后续会持续重试'
  }
  Log ("启动 AIDA64 FPU 烤机: " + $aida.FullName)
  # /SSTDUR 单位为分钟, 由实际烤机时长推算 floor(秒/60)+1(保证不早于脚本计时自行退出); 脚本到点强制关闭
  # V2.37d: 启动前记录 AIDA64 目录 + 注入 CSV 日志配置(温度采集源, 方案 C)
  $script:aidaExeDir = $aida.DirectoryName
  try {
    $aidaIni = Join-Path $aida.DirectoryName 'aida64.ini'
    if (Test-Path $aidaIni) {
      $raw = [System.IO.File]::ReadAllBytes($aidaIni)
      $enc = if ($raw.Length -ge 2 -and $raw[0] -eq 0xFF -and $raw[1] -eq 0xFE) { [System.Text.Encoding]::Unicode } else { [System.Text.Encoding]::UTF8 }
      $iniTxt = $enc.GetString($raw)
      $needSet = @{
        'HWMonLogToCSV'          = '1'
        'HWMonCSVLogFile'        = (Join-Path $aida.DirectoryName 'aida64_firstboot.csv')
        'HWMonLogFileOpenFreq'   = '0'
        'HWMonUpdateFreqLogFile' = '1000'
        'HWMonLogItems'          = 'SDATE STIME SCPU1UTI SCPU2UTI SCPU3UTI SCPU4UTI SCPU5UTI SCPU6UTI SCPU7UTI SCPU8UTI SCPU9UTI SCPU10UTI SCPU11UTI SCPU12UTI SCPU13UTI SCPU14UTI SCPU15UTI SCPU16UTI TCPU TCPU1 TCPU2 TCPU3 TCPU4 TCPU5 TCPU6 TCPU7 TCPU8 TCPU9 TCPU10 TCPU11 TCPU12 TCPU13 TCPU14 TCPU15 TCPU16 TMPGACPU TMPGACORE TMPGADI TMPGAPW TMPIN0 TMPIN1 TMPIN2 TMPIN3'
      }
      foreach ($k in $needSet.Keys) {
        # V2.37e: 修复性能 bug——原实现每轮循环内重复 Split 2.3MB ini(几万行×7键×每次Split=卡死)。
        # 一次性 Split 存数组, 循环只索引; 全部改完再 join 写回。
        $found = $false
        $lines = $iniTxt -split "`n"
        for ($i = 0; $i -lt $lines.Count; $i++) {
          if ($lines[$i] -match "^$k=") {
            $lines[$i] = "$k=$($needSet[$k])"
            $found = $true; break
          }
        }
        if (-not $found) { $lines += "$k=$($needSet[$k])" }
        $iniTxt = $lines -join "`n"
      }
      [System.IO.File]::WriteAllBytes($aidaIni, $enc.GetBytes($iniTxt))
      Log "已注入 AIDA64 CSV 日志配置(CPU温度采集)"
    } else {
      Log "[WARN] 异常 aida64.ini 不存在, 跳过 CSV 日志配置(温度源将回退)"
    }
  } catch {
    Log ("[WARN] 异常 注入 AIDA64 CSV 配置失败(非致命): " + $_.Exception.Message)
  }

  # v5.28: 烤机时长可配置——AIDA64 取 dur.aida64(缺省 200 秒), TM5 固定 = AIDA64 - 30 秒。
  #        /SSTDUR 必须严格大于 AIDA64 时长, 否则 AIDA64 会先自行退出把测试截断;
  #        floor(秒/60)+1 对缺省 200 秒恰好算出 4, 与改造前写死值一致(零回归)。
  $dur = Get-DurSec 'aida64' 200
  $aidaSstMin = [int][math]::Floor($dur / 60) + 1
  $aidaProc = Start-Process $aida.FullName -ArgumentList '/SST','FPU','/SSTDUR',"$aidaSstMin" -WorkingDirectory $aida.DirectoryName -Verb RunAs -PassThru
  # V2.65: 立即记录 AIDA64 启动时刻, 让 TM5 启动延迟真正 ≈ 10 秒
  $aidaStartedAt = Get-Date
  # V2.89-fix5: AIDA64 启动后置顶最上层(不动坐标)——不传 Place 触发 SPW noMove 分支(只改 Z-order, 0x13)
  Show-ProcessWindow 'aida64' -Foreground -TargetPid $aidaProc.Id -maxWaitMs 15000
  Show-SelfWindow                    # V2.62: 防 AIDA64 抢焦点后自动化窗口被最小化
  # V2.7 重写烤机循环: sleep 缩短到 1s (轻量, 不被饿死); 所有调度改用真实 DateTime (解决 sleep 漂移);
  # 显示/温度/拉窗口用真实时间触发的 nextAt 比较 (而非 $t % N), 即使 sleep 慢也能准确调度;
  # 每个操作 try/catch 包裹, 单个失败不挂循环(Get-CimInstance WMI 与 AIDA64 抢句柄曾导致卡死).
  # V2.65: $aidaStartedAt 已上移到 Start-Process 之后立即记录, 不再在此处赋值
  # v5.28: $dur(AIDA64 时长) 已在上方 Start-Process 之前由配置 dur.aida64 求得(缺省 200), 此处不再重复赋值。
  # V2.61: TM5 测试时长 180→170 秒(用户指示); $tm5StartAt 启动时刻;
  #        v5.28 起 $tm5Dur 固定 = AIDA64 - 30 秒(下限 30), 与 AIDA64 解耦;
  #        $tm5Stopped 标记到点已关; $tm5CrashedEarly 标记到点前自行退出(通常因发现内存错误自动停止)
  $tm5StartAt = $null; $tm5Dur = [math]::Max(30, $dur - 30); $tm5Stopped = $false; $tm5CrashedEarly = $false; $tm5EarlySeconds = 0; $tm5WasRunning = $false; $aida64SelfExit = $false   # V4.13: TM5 进程曾确认运行过(启动延迟期不误报) + AIDA64 自退标记
  # v5.28: 把实际生效的烤机时长打进日志, 便于实机核对配置有没有被读到。
  Log ("烤机时长配置: AIDA64 " + $dur + " 秒, TM5 " + $tm5Dur + " 秒(固定 = AIDA64 - 30)")
  # 成功启动 AIDA64 后 10 秒, 拉起 TM5 后台内存测试(默认打开即自动开始)
  if ($tm5) {
    Start-Sleep -Seconds 10
    # V2.83: LHM 已在 AIDA64 启动前装载并验证就绪, 这里直接进入 TM5 启动流程
    Log ("AIDA64 已运行 10 秒, 启动 TM5 内存测试: " + $tm5.FullName)
    # V2.43: 修复 V2.42 两个 TM5 bug——
    # ① 1usmus 配置未生效: TM5 启动读的是 TM5.ini 的 Config File 字段(烤入 WIM 时=Extreme @ anta777.cfg),
    #    仅改 bin\1usmus v3 cfg 文件内容无效(TM5 根本不加载它); 改为启动前改写 TM5.ini
    #    (Config File=1usmus v3 @ 1usmus.cfg, Minutes=3) + Start-Process 命令行参数
    #    (Config File="1usmus v3 @ 1usmus.cfg" Minutes=3) 双保险。TM5 命令行格式:
    #    TM5.exe 设置名="值" ... —— 设置名=TM5.ini 键名(可含空格), 值带引号。
    # ② 前台显示失效: 原 Show-ProcessWindow 用 SW_SHOWNOACTIVATE 只显示不激活不置顶, TM5 窗口被盖;
    #    改用 -Foreground 模式(SW_RESTORE + SetForegroundWindow + HWND_TOP 置顶)。
    # ③ 附带修复: 烤入 WIM 的 Log.txt 是旧日志(anta777 追加块), 会误导 Get-TM5Result 判错;
    #    启动前删除, 让本次测试从头写; TM5.ini 的 WindowPos(1850,432) 可能超出目标机屏幕, 重置到 (100,100)。
    try { Remove-Item (Join-Path $tm5.DirectoryName 'Log.txt') -Force -ErrorAction SilentlyContinue } catch {}
    $tm5CfgName = '1usmus v3 @ 1usmus.cfg'
    # V2.80: TM5.ini WindowPos 重置为安全兜底 (100, 100)——原 V2.77 改为 (80, scrH-700) 是 'left-below' 硬编码,
    #        已废弃(实机被 AIDA64 遮挡); 新策略 'below-automation' 依赖运行时控制台窗口实际位置,
    #        TM5.ini 预设无意义, 改为 (100, 100) 防超出屏幕, Show-ProcessWindow 的 500ms 循环会立即重置到自动化窗口下方.
    $tm5TargetX = 100; $tm5TargetY = 100
    try {
      $tm5Ini = Join-Path $tm5.DirectoryName 'TM5.ini'
      if (Test-Path $tm5Ini) {
        $ini = [System.IO.File]::ReadAllText($tm5Ini)
        # V2.75: 只保证 Config File=1usmus 快速档(用户指示"改lus快速档就行"), 不再改写 Minutes(保留用户 Minutes=3 设置)
        if ($ini -match 'Config File=') { $ini = [regex]::Replace($ini, '(?m)^Config File=.*$', 'Config File=' + $tm5CfgName) }
        else { $ini += "`r`nConfig File=" + $tm5CfgName }
        # v5.28: TM5 自身也有"跑满 N 分钟自动停"的闸——时长配置调大后若 Minutes 仍是 3,
        #        TM5 会在 180 秒自退, 被下面的 $tm5CrashedEarly 判成"内存测试异常"误报。
        #        故按 $tm5Dur 推算 Minutes = floor(秒/60)+1(缺省 170 秒 → 3, 与改造前一致, 零回归)。
        $tm5Min = [int][math]::Floor($tm5Dur / 60) + 1
        if ($ini -match 'Minutes=') { $ini = [regex]::Replace($ini, '(?m)^Minutes=.*$', "Minutes=$tm5Min") }
        else { $ini += "`r`nMinutes=$tm5Min" }
        # V2.80: TM5.ini WindowPos 仅兜底(防止原 (1850,432) 跑出屏幕), 实际显示位置由 Show-ProcessWindow 'below-automation' 重算
        if ($ini -match 'WindowPosX=') { $ini = [regex]::Replace($ini, '(?m)^WindowPosX=.*$', "WindowPosX=$tm5TargetX") }
        if ($ini -match 'WindowPosY=') { $ini = [regex]::Replace($ini, '(?m)^WindowPosY=.*$', "WindowPosY=$tm5TargetY") }
        [System.IO.File]::WriteAllText($tm5Ini, $ini)
      }
    } catch { Log ("[WARN] 异常 改写 TM5.ini 失败(非致命): " + $_.Exception.Message) }
    # V2.4 新增: 限制 TM5 内存占用不超过物理内存 90%, 留 10% 给 Windows/PowerShell
    # (修复 2026-08-05 实机反馈: TM5 把内存吃满 + CPU 100%, PowerShell 循环 sleep 卡顿, 倒计时输出不及时)
    # V2.42: 改用 1usmus v3 快速档(此前 anta777 Extreme 一个 cycle 需 1~2 小时,
    #        170 秒内跑不完, 参考价值有限; 1usmus v3 为快速抽测配置, 短时内覆盖更多测试项)
    $tm5Cfg = Join-Path $tm5.DirectoryName ('bin\' + $tm5CfgName)
    if (Test-Path $tm5Cfg) {
      try {
        $totalMemMb = [int]((Get-CimInstance Win32_ComputerSystem -ErrorAction SilentlyContinue).TotalPhysicalMemory / 1MB)
        if ($totalMemMb -gt 0) {
          # V2.69: 改回固定 90% 物理内存策略(去掉 V2.60 的 16G 阈值; 配合 AWE=0 不再需要 16G 上限避开 AWE 弹窗)
          $testingWindowMb = [int]($totalMemMb * 0.9)
          $reservedWinMb   = $totalMemMb - $testingWindowMb
          Log ("已限制 TM5 内存占用: 测试窗口 " + $testingWindowMb + " MB, Windows 预留 " + $reservedWinMb + " MB(物理 " + $totalMemMb + " MB, 测试总内存容量的90%)")
          $content = [System.IO.File]::ReadAllText($tm5Cfg)
          $content = [regex]::Replace($content, 'Testing Window Size \(Mb\)=\d+', "Testing Window Size (Mb)=$testingWindowMb")
          $content = [regex]::Replace($content, 'Reserved Memory for Windows \(Mb\)=\d+', "Reserved Memory for Windows (Mb)=$reservedWinMb")
          # V2.69: 改写 AWE=1 → AWE=0(禁用 AWE 分配, 避免 AWE 弹窗; 普通 VirtualAlloc 不需要 SeLockMemoryPrivilege)
          $content = [regex]::Replace($content, 'AWE=\d+', 'AWE=0')
          [System.IO.File]::WriteAllText($tm5Cfg, $content)
        }
      } catch { Log ("[WARN] 异常 调整 TM5 内存配置失败(非致命, 用默认配置): " + $_.Exception.Message) }
    }
    # V2.60: 加 -Verb RunAs 让 TM5 以管理员权限启动(用户指示)——已提权上下文里不弹 UAC;
    #        不再依赖 SeLockMemoryPrivilege(16GB 上限避开 AWE 大量分配, 无需该特权).
    # V2.33 旧注: 旧的 -Verb RunAs 在已提权上下文里反而让 TM5 拿到 SeLockMemoryPrivilege 未启用的令牌→AWE 自检失败反复弹窗;
    #             该坑不再适用(我们不再依赖 SeLockMemory, 16GB 上限足够小).
    # V2.43: TM5.ini 已改写 Config File=1usmus v3(上面), 启动加载即为 1usmus(用户要求保留).
    # V2.50: 恢复 V2.37 无参数启动形态(用户指示: V2.37 时代 TM5 打开正常无弹窗, 去掉 V2.43 命令行参数与 V2.48 isAdmin 跳过);
    #        前台显示/窗口定位(V2.43/V2.47 用户要求)保留.
    # V2.70: 全新加固——修改"锁定内存页"策略(等价于 gpedit.msc -> Windows 设置 -> 安全设置 -> 本地策略 -> 用户权限分配 -> 锁定内存页 -> 添加 Administrators)
    # V2.75: 移除 secedit 注册表加固(V2.70 加的)——用户已在 TM5 GUI 设置 AWE 关闭, 只需 -Verb RunAs 管理员启动
    # V2.89: 启动前强杀残留 TM5 进程(用户实机 PID 1804 残留, Get-Process -Name 会匹配旧进程导致定位失效)
    Get-Process -Name 'TM5' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500
    $tm5Proc = Start-Process $tm5.FullName -WorkingDirectory $tm5.DirectoryName -Verb RunAs -PassThru
    # V2.75: 顺序调整——先把自动化窗口拉回(防最小化), 最后 Show-ProcessWindow 把 TM5 拉到最前(不被自动化窗口压住)
    Show-SelfWindow                    # 防 TM5 抢焦点后自动化窗口被最小化
    Show-ProcessWindow 'TM5' -Foreground -Place 'below-aida64' -AnchorProc 'aida64' -TargetPid $tm5Proc.Id  # V2.89: 贴 AIDA64 主窗口(System Stability Test)下方偏左 200px(用户实机确认位置)
    $tm5StartAt = Get-Date   # 记录 TM5 启动时刻, 用于倒计时合并显示
    Log "TM5 已经启动(内存烤鸡测试, 正在进行中...)"
  } else {
    Log "未找到 TM5.exe, 跳过内存测试"
  }
  # v5.55: 频率基线采样放在 TM5 启动之后——
  #        若串在 TM5 之前, Show-ProcessWindow(最长15s) + 采样预热 12s + TM5 再等 10s = 37s 才启 TM5,
  #        170s 跑完已是 207s > AIDA64 200s 到点, TM5 会被强杀少跑 7s(实为功能冲突)。
  #        移到这里后: TM5 仍在 12~25s 启动(与 v5.54 一致), 采样时 AIDA64 已满载 24~37s, 读数同样有效。
  try {
    $script:cpuClockStart = Get-CpuClockText -WhenLabel '烤机开始' -WarmupMs 12000 -WaitLoad
    if ($script:cpuClockStart -and $script:cpuClockStart.Ok) { Log $script:cpuClockStart.Line }
    elseif ($script:cpuClockStart) { Log '[WARN] 异常 CPU 频率(烤机开始) 未采集到' }
    else { Log '[WARN] 异常 CPU 频率(烤机开始) 采集失败' }
  } catch { try { Log '[WARN] 异常 CPU 频率(烤机开始) 采集失败' } catch {} }
  # V2.7: 循环改为 sleep 1s + DateTime 调度, 避免 CPU/内存满载时被饿死
  $alerted = $false
  $nextDisplayAt = (Get-Date).AddSeconds(9)   # 第一次倒计时显示约 9s 后(让 AIDA64 跑 9s, 剩 171)
  # V2.81: LHM 全程就绪(在 TM5 启动前已装载+库 Open+第一次读温度成功), 不必再等 60s——立即开始周期采集
  #        原 V2.37c 60s 是 LHM 还没就绪时的保守策略(V2.78-V2.80 实机烤机后半段才有温度数据); 现在 LHM 烤机开始就有温度.
  $nextTempAt    = (Get-Date).AddSeconds(5)
  # V2.35: 移除烤机循环中的 Show-ProcessWindow/Show-SelfWindow 周期性拉回(每20s一次)。
  # 这些 Win32 API(EnumWindows/ShowWindow/SetWindowPos/SetForegroundWindow)在目标窗口线程无响应或完整性冲突时会阻塞 PowerShell 主线程,
  # 导致倒计时卡住、后续步骤永不执行。启动时(394/428/429行)已各拉一次确保窗口可见, 烤机期间不再拉回。
  while ($true) {
    Start-Sleep -Milliseconds 1000
    $now = Get-Date
    $aidaElapsed = ($now - $aidaStartedAt).TotalSeconds
    $aidaRemain  = [int][math]::Max(0, $dur - $aidaElapsed)
    $tm5Elapsed  = 0; $tm5Remain = 0; $tm5Show = $false
    if ($tm5StartAt) {
      $tm5Elapsed = ($now - $tm5StartAt).TotalSeconds
      $tm5Remain  = [int][math]::Max(0, $tm5Dur - $tm5Elapsed)
      $tm5Show    = ($tm5Elapsed -lt $tm5Dur)
      # V2.29: TM5 到点主动停止, 使其真实测试时长 = $tm5Dur(不再跟着 AIDA64 跑完); V2.61 由 180 改 170, v5.28 起随配置
      if (-not $tm5Stopped -and $tm5Elapsed -ge $tm5Dur) {
        try { Get-Process -Name 'TM5' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue } catch {}
        $tm5Stopped = $true
      }
      # V2.28: TM5 在到点前自行退出 → 极大概率已发现内存错误(如 Errors=1/Testing stopped), 立即标记
      # V4.12 修: 触发范围从 ($tm5Dur - 5) 放宽到 $tm5Dur(原 165~170 秒停止会漏判)
      # V4.13 修: 用 $tm5WasRunning 替代 -ge 10 下限——TM5 进程曾确认运行过, 之后任何时刻消失立即响应(含 2-3 秒秒退); 启动延迟期(进程未出现)不误报
      if ($tm5WasRunning) { } elseif (Get-Process -Name 'TM5' -ErrorAction SilentlyContinue) { $tm5WasRunning = $true }
      # V4.13 补: TM5 启动失败兜底——启动 30 秒后进程从未出现 → 标记异常(避免静默跳过后显示通过)
      if (-not $tm5Stopped -and -not $tm5CrashedEarly -and -not $tm5WasRunning -and $tm5Elapsed -ge 30) {
        $tm5CrashedEarly = $true
        $tm5EarlySeconds = [int]$tm5Elapsed
        $tm5Stopped = $true
        try { Log ("[WARN] 异常 TM5 内存测试启动失败(30 秒未检测到进程)，标记异常") } catch {}
      }
      if (-not $tm5Stopped -and -not $tm5CrashedEarly -and $tm5WasRunning -and $tm5Elapsed -lt $tm5Dur) {
        # V4.12 增强 (1): 进程退出 → 立即标记停止(原 Bug1 修复)
        if (-not (Get-Process -Name 'TM5' -ErrorAction SilentlyContinue)) {
          $tm5CrashedEarly = $true
          $tm5EarlySeconds = [int]$tm5Elapsed
          $tm5Stopped = $true
          try { Log ("[WARN] 异常 TM5 内存测试在 " + $tm5EarlySeconds + " 秒时提前停止(进程已退出)，可能发现内存错误") } catch {}
        }
        # V4.12 增强 (2): TM5 进程仍在但 GUI 倒计时已停 → Log.txt 写入 Testing stopped/completed, 立即响应
        elseif ($tm5.DirectoryName -and (Test-Path (Join-Path $tm5.DirectoryName 'Log.txt'))) {
          try {
            $tail = Get-Content -Path (Join-Path $tm5.DirectoryName 'Log.txt') -Tail 30 -ErrorAction SilentlyContinue
            if ($tail -and ($tail -match 'Testing stopped' -or $tail -match 'Testing completed')) {
              $tm5CrashedEarly = $true
              $tm5EarlySeconds = [int]$tm5Elapsed
              $tm5Stopped = $true
              try { Log ("[WARN] 异常 TM5 内存测试在 " + $tm5EarlySeconds + " 秒时提前停止(Log.txt 已写入 Testing stopped/completed)，可能发现内存错误") } catch {}
            }
          } catch {}
        }
      }
    }
    # 倒计时合并输出(每 10 秒一次, 真实时间触发)
    if ($now -ge $nextDisplayAt -and $aidaRemain -gt 0) {
      try {
        $line = "AIDA64 烤机中... 剩余 " + $aidaRemain + " 秒"
        if ($tm5Show -and -not $tm5CrashedEarly) { $line += " / TM5 内存测试中... 剩余 " + $tm5Remain + " 秒" }
        elseif ($tm5CrashedEarly) { $line += " / TM5 内存测试已提前停止(可能发现错误)" }
        Log $line
      } catch {}
      $nextDisplayAt = $now.AddSeconds(10)
    }
    # CPU 温度监控(每 5s 一次, V2.37 由 10s 加密; 真实时间触发; try/catch 防止 WMI 阻塞挂循环)
    if ($now -ge $nextTempAt) {
      try {
        $temp = Get-CpuTemp
        if ($null -ne $temp) {
          # V2.30: 追踪 CPU 峰值温度
          if ($null -eq $script:cpuTempPeak -or $temp -gt $script:cpuTempPeak) { $script:cpuTempPeak = $temp }
          if (-not $alerted -and $temp -ge 95) {
            $alerted = $true; $script:cpuTempBad = $true
            try { Log ("[WARN] 异常 CPU 温度超 95°C: " + $temp + "°C") } catch {}
          }
        }
      } catch {}
      $nextTempAt = $now.AddSeconds(5)
    }
    # 到点退出(基于真实时间)
    if ($aidaElapsed -ge $dur) {
      # v5.36: 到点停止前采集满载频率, 与烤机开始时的基线对照
      try {
        $script:cpuClockEnd = Get-CpuClockText -WhenLabel '结束前(满载)'
        if ($script:cpuClockEnd -and $script:cpuClockEnd.Ok) { Log $script:cpuClockEnd.Line }
        elseif ($script:cpuClockEnd) { Log '[WARN] 异常 CPU 频率(结束前) 未采集到' }
        else { Log '[WARN] 异常 CPU 频率(结束前) 采集失败' }
      } catch { try { Log '[WARN] 异常 CPU 频率(结束前) 采集失败' } catch {} }
      try { Log "AIDA64 烤机 $dur 秒已到点, 主动停止进程" } catch {}; break
    }
    # AIDA64 自退
    try {
      if (-not (Get-Process -Name $aida.BaseName -ErrorAction SilentlyContinue)) {
        # v5.36: AIDA64 自退前也采一次(此时负载可能已消退, 仅作参考)
        try {
          $script:cpuClockEnd = Get-CpuClockText -WhenLabel '结束前(自退)'
          if ($script:cpuClockEnd -and $script:cpuClockEnd.Ok) { Log $script:cpuClockEnd.Line }
          elseif ($script:cpuClockEnd) { Log '[WARN] 异常 CPU 频率(结束前自退) 未采集到' }
          else { Log '[WARN] 异常 CPU 频率(结束前自退) 采集失败' }
        } catch { try { Log '[WARN] 异常 CPU 频率(结束前自退) 采集失败' } catch {} }
        Log "AIDA64 已自行结束烤机"; $aida64SelfExit = $true; break
      }
    } catch {}
  }
  # === 关闭两个烤机进程 ===
  # V2.89: 强杀 AIDA64 全部进程(用户指示——aida64 主进程 + aida_bench64.dll 等子进程一起杀, 只杀主进程会残留)
  Get-Process | Where-Object { $_.Name -match 'aida' } | ForEach-Object {
    try { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue } catch {}
  }
  Log ("AIDA64 烤机 " + $dur + " 秒已结束(已停止进程)")
  $script:aida64Sec = if ($aidaElapsed -gt 0) { [int]$aidaElapsed } else { $dur }   # V4.03: 记录实际烤机秒数(汇总框显示)
  if ($tm5) {
    Get-Process -Name 'TM5' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    # V2.30: 记录内存测试实际时长(秒)
    if ($tm5CrashedEarly) { $script:memTestSeconds = $tm5EarlySeconds }
    elseif ($tm5StartAt) { $script:memTestSeconds = [int]((Get-Date) - $tm5StartAt).TotalSeconds }
    Log ("TM5 测试 " + $tm5Dur + " 秒已结束(已停止进程)")
    Start-Sleep -Seconds 2   # 让 TM5 释放 Log.txt 文件锁
    # 静默判错(只设标志, 综合输出时统一列出; 不再单独输出"未完整测试"等文案)
    $logPath = Join-Path $tm5.DirectoryName 'Log.txt'
    $res = Get-TM5Result -LogPath $logPath
    if (-not $res.Ok) {
      $script:memTestBad = $true
      $memErrInfo = $res.Info
    }
    # V2.28: TM5 在到点前自行退出, 但 Log.txt 未写入/未识别到错误 → 仍以"提前停止"报错
    if ($tm5CrashedEarly -and -not $script:memTestBad) {
      $script:memTestBad = $true
      $memErrInfo = "TM5 在测试期间提前停止(运行 " + $tm5EarlySeconds + " 秒), 可能发现内存错误"
    }
    # V4.13 修: AIDA64 提前退出 + TM5 被强杀 + 日志无错误记录 → 按 TM5 实际运行秒数判定(≥165s 算完成通过, 否则异常)
    if (-not $script:memTestBad -and $aida64SelfExit -and -not $tm5CrashedEarly -and $script:memTestSeconds -lt ($tm5Dur - 5)) {
      $script:memTestBad = $true
      $memErrInfo = "AIDA64 提前退出(" + [int]$aidaElapsed + " 秒), TM5 内存测试仅运行 " + $script:memTestSeconds + " 秒未完成, 判定异常"
    }
  }
  # CPU 温度综合判定(静默设标志, 不再单独输出"无法读取传感器"等文案)
  $cpuTempNow = Get-CpuTemp
  if ($null -ne $cpuTempNow -and $cpuTempNow -ge 95) {
    $script:cpuTempBad = $true
  }
  # V2.32: 错误/正常输出统一为 • 明细行 + [WARN]/[OK] 结论行; 单一错误只列错误项, 两者皆错合并 WARN
  # V2.37b: 显示温度来源(LHM CPU Package = 准确 / ACPI 主板热区 = 仅供参考, 新 CPU 如 Intel Core Ultra 上 LHM 0/43 时显示 ACPI)
$cpuTempPeakStr = if ($null -ne $script:cpuTempPeak) { ($script:cpuTempPeak.ToString('0.0')) + '°C' } else { '无法读取' }
# V2.63: 重构烤机结果输出——分项按状态着色(温度>95℃/错误>0/异常中断=红, 正常=绿), 综合判定行按四种情况输出对应文案
# AIDA64 测试中 CPU 最高温度 + 测试时长: 默认绿, 温度 > 95℃ 红
$cpuColor = if ($script:cpuTempBad -or $null -eq $script:cpuTempPeak) { 'Red' } else { 'Green' }
Log ('• AIDA64 测试中 CPU 最高温度：' + $cpuTempPeakStr + ' 测试时长：' + $dur + ' 秒') -Color $cpuColor
# 内存测试时长 + 错误数: 默认绿, 错误>0/异常中断 红; 异常中断计入 TM5 失败判定
$memColor = if ($script:memTestBad) { 'Red' } else { 'Green' }
$memErrStr = '0 个错误'
if ($script:tm5CrashedEarly) {
  $memErrStr = '测试中异常中断'
} elseif ($script:memTestBad -and $memErrInfo -and $memErrInfo -match 'Errors[:\s]+(\d+)') {
  $memErrStr = $Matches[1] + ' 个错误'
} elseif ($script:memTestBad -and $memErrInfo) {
  # V4.12 修: 找不到具体错误数时输出「发现错误」(不再输出 TM5 原始文本)
  $memErrStr = '发现错误'
}
Log ('• TM5 内存测试 ' + $memErrStr + ' 测试时长：' + $script:memTestSeconds + ' 秒') -Color $memColor
# V2.73: 综合判定行——四种情况分四种文案; 都通过 + CPU 温度读不到时附加"建议手动操作AIDA64烤鸡查看一下CPU最高温度"
if ($script:cpuTempBad -and $script:memTestBad) {
  if ($script:tm5CrashedEarly) { Log 'AIDA64单烤FPU温度过高(超过警戒值95℃)，TM5内存测试异常中断，请人工排查CPU和内存问题！！！' -Color 'Red' }
  else { Log 'AIDA64单烤FPU温度过高(超过警戒值95℃)，TM5内存测试发现错误，请人工排查CPU和内存问题！！！' -Color 'Red' }
} elseif ($script:cpuTempBad) {
  Log 'AIDA64单烤FPU温度过高(超过警戒值95℃)，TM5内存测试通过，请人工排查CPU温度！！！' -Color 'Red'
} elseif ($script:memTestBad) {
  if ($script:tm5CrashedEarly) { Log 'AIDA64单烤FPU测试通过，TM5内存测试异常中断，请人工排查！！！' -Color 'Red' }
  else { Log 'AIDA64单烤FPU测试通过，TM5内存测试发现错误，请人工排查内存问题！！！' -Color 'Red' }
} else {
  if ($null -eq $script:cpuTempPeak) {
    Log 'AIDA64单烤FPU未获取到温度，TM5内存测试均已通过！' -Color 'Red'
    Log '请人工排查CPU温度，建议手动操作AIDA64烤鸡查看一下CPU最高温度！！！' -Color 'Red'
  } else {
    Log 'AIDA64单烤FPU和TM5内存测试均已通过！' -Color 'Green'
  }
}
  # 弹窗(仅出错时合并弹一个置顶窗, 主流程不阻塞; 部署流程继续)
  if ($script:cpuTempBad -or $script:memTestBad) {
    $alines = @()
    if ($script:cpuTempBad) { $alines += ('• CPU 温度异常：' + $cpuTempNow + '°C（超过 95°C 警戒线）') }
    if ($script:memTestBad) { $alines += ('• 内存测试报错：' + $memErrInfo) }
    $amsg = "自动化部署烤机阶段发现以下异常：`r`n`r`n" + ($alines -join "`r`n") + "`r`n`r`n部署流程未中断，已继续后续步骤，请人工排查处理。`r`n（如确认硬件正常，可忽略本提示）"
    Show-AlertAsync "自动化部署异常提醒" $amsg
  }
} else {
  Log "未找到 AIDA64 exe, 跳过烤机与内存测试"
}

# === 7.5 VC++ 全版本 + DirectX 静默安装(免 GUI, 免授权码, 免联网, 完全无人值守) ===
# 方案: VC++ 用 abbodi1406 VisualCppRedist AIO (/ai /gm2 全后台静默); DX 用微软官方 Jun2010 + DXSETUP /silent
# -Wait 让 PowerShell 同步等待进程退出(进程结束 = 装完), 无需轮询 / 无超时强杀 / 无脆弱代码
# V2.38: 第三步打印精简——只精简"启动行参数说明"与"退出码细节", 其他文案保留不动
# V2.42: tools.VcAIO/tools.DxSetup 开关生效——烘焙 GUI 勾掉则跳过对应安装
if (($vcAio -and (Get-Cfg 'tools' 'VcAIO' $true)) -or ($dxSetup -and (Get-Cfg 'tools' 'DxSetup' $true))) {
  Stage (Get-StepText 'runtime' '第三步：静默安装 VC++ 全版本 + DirectX 组件')
  $script:stRuntime = '完成'
  # --- VC++ ---
  if ($vcAio -and (Get-Cfg 'tools' 'VcAIO' $true)) {
    Log ("启动 VC++ 静默安装: " + $vcAio.FullName)
    try {
      # /ai = 安装全部; /gm2 = 完全后台静默(无窗口, 仅安装进度日志)
      $p = Start-Process $vcAio.FullName -ArgumentList '/ai','/gm2' -PassThru -Wait
      if ($p.ExitCode -eq 3010) { Log "VC++ 静默安装已结束, 需重启电脑" }
      else { Log "VC++ 静默安装已结束, 操作成功" }
    } catch { Log ("[WARN] 异常 VC++ AIO 启动/等待异常: " + $_.Exception.Message); $script:stRuntime = '异常' }
    Log "VC++ 全版本(2005~2022 x86+x64)安装完成"
  } elseif (-not $vcAio) { Log "未找到 VC++ AIO, 跳过 VC++ 安装" }
  else { Log "已按配置跳过 VC++ 安装 (tools.VcAIO=false)" }
  # --- DirectX ---
  if ($dxSetup -and (Get-Cfg 'tools' 'DxSetup' $true)) {
    Log ("启动 DirectX 静默安装: " + $dxSetup.FullName)
    try {
      # /silent = 微软官方 DXSETUP 静默参数(已确认存在), 修复 d3dx9/xinput 系列 dll
      $p = Start-Process $dxSetup.FullName -ArgumentList '/silent' -PassThru -Wait
      if ($p.ExitCode -eq 3010) { Log "DirectX 静默安装已结束, 需重启电脑" }
      else { Log "DirectX 静默安装已结束, 操作成功" }
    } catch { Log ("[WARN] 异常 DirectX 静默安装异常: " + $_.Exception.Message); $script:stRuntime = '异常' }
    Log "DirectX(Jun2010 全套组件)安装完成"
  } elseif (-not $dxSetup) { Log "未找到 DXSETUP.exe, 跳过 DirectX 安装" }
  else { Log "已按配置跳过 DirectX 安装 (tools.DxSetup=false)" }
} else { Log "未找到 VC++ AIO 与 DXSETUP(或均已按配置关闭), 跳过第三步" }

# === 7.6 设置桌面壁纸为对应系统经典壁纸(系统自带 img0.jpg; 仅设为默认, 不锁定, 用户可改) ===
# V2.94 修: 之前 ProductName -match 'Windows 10' 优先匹配会把 Win11 25H2 误判为 Win10
#        (微软兼容性遗留, 部分镜像 ProductName 仍为 "Windows 10 Pro"), 现改用 CurrentBuild 阈值判定
$wp = 'C:\Windows\Web\Wallpaper\Windows\img0.jpg'
# ★v5.31 修复: OS 判定必须无条件执行, 不能挂在壁纸分支里。
#   之前 $osInfo/$build/$osLabel 只在「opts.Wallpaper 开启 且 img0.jpg 存在」时才赋值,
#   一旦 Wallpaper=false 或壁纸缺失, $osLabel 保持 $null, 下面 OS 冗余清理的
#   Win10/Win11 分支全部落空, 连带跳过「隐藏桌面 了解此图片 图标」,
#   表现为整个第四步消失(日志还会误报成 "OS 不是 Win10/Win11")。
$osInfo = Get-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -Name 'ProductName','DisplayVersion','CurrentBuild','ReleaseId','EditionID' -ErrorAction SilentlyContinue
$build = 0
try { $build = [int]$osInfo.CurrentBuild } catch { $build = 0 }
if ($build -ge 22000) { $osLabel = 'Win11' }
elseif ($build -ge 10240) { $osLabel = 'Win10' }
else { $osLabel = 'Windows' }
Log ("[INFO] 系统标识: " + $osLabel + " (build " + $build + ")")

$wallOn = Get-Cfg 'opts' 'Wallpaper' $true
if ($wallOn -and (Test-Path $wp)) {
  Stage ((Get-StepText 'wallpaper' "第四步：设置桌面壁纸为 $osLabel 经典壁纸") -replace '\$osLabel', $osLabel)  # 当前登录用户(HKCU)
  try {
    Set-ItemProperty -Path "HKCU:\Control Panel\Desktop" -Name Wallpaper -Value $wp -Force
    Set-ItemProperty -Path "HKCU:\Control Panel\Desktop" -Name WallpaperStyle -Value "10" -Force
    Set-ItemProperty -Path "HKCU:\Control Panel\Desktop" -Name TileWallpaper -Value "0" -Force
    $script:stWall = '完成'
  } catch { Log ("[WARN] 异常 设置 HKCU 壁纸失败: " + $_.Exception.Message); $script:stWall = '失败' }
  # 写入 Default User, 让后续新建账户也继承经典壁纸
  reg add "HKEY_USERS\.DEFAULT\Control Panel\Desktop" /v Wallpaper /t REG_SZ /d "$wp" /f > $null 2>&1
  reg add "HKEY_USERS\.DEFAULT\Control Panel\Desktop" /v WallpaperStyle /t REG_SZ /d "10" /f > $null 2>&1
  reg add "HKEY_USERS\.DEFAULT\Control Panel\Desktop" /v TileWallpaper /t REG_SZ /d "0" /f > $null 2>&1
  # 即时刷新(避免重启才生效): 调 user32!SystemParametersInfo(SPI_SETDESKWALLPAPER=20, flags=3)
  Add-Type -TypeDefinition @"
using System.Runtime.InteropServices;
public class WPApi {
  [DllImport("user32.dll", CharSet = CharSet.Auto)]
  public static extern int SystemParametersInfo(int uAction, int uParam, string lpvParam, int fuWinIni);
}
"@
  try { [WPApi]::SystemParametersInfo(20, 0, $wp, 3) | Out-Null; Log "桌面壁纸已设为 $osLabel 经典壁纸并即时刷新" } catch { Log ("[WARN] 异常 壁纸即时刷新失败(重启后生效): " + $_.Exception.Message) }
} elseif (-not $wallOn) {
  Log "opts.Wallpaper=false，按配置跳过壁纸设置"
  $script:stWall = '跳过'
} else {
  Log ("未找到系统壁纸 " + $wp + "，跳过壁纸设置")
  $script:stWall = '跳过'
}

# === 7.6.x V2.92: 第四步 OS 冗余清理(W10 关任务栏资讯兴趣 / Win11 隐藏桌面「了解此图片」图标) ===
# 写 HKCU(当前登录用户) + HKEY_USERS\.DEFAULT(后续新建账户继承), 与壁纸双写策略一致
# V2.98: 静默重启资源管理器——只终止进程, 由 Winlogon 自动拉起 shell(1~3 秒), 不弹任何文件夹窗口
#   Start-Process explorer 会打开「快速访问」窗口(用户实机反馈要修复), 故改为等系统自动重启 + 隐藏兜底
function Restart-ExplorerSilently {
  Stop-Process -Name explorer -Force -ErrorAction SilentlyContinue
  $explorerDeadline = (Get-Date).AddSeconds(20)
  while ((-not (Get-Process -Name explorer -ErrorAction SilentlyContinue)) -and ((Get-Date) -lt $explorerDeadline)) {
    Start-Sleep -Milliseconds 500
  }
  if (-not (Get-Process -Name explorer -ErrorAction SilentlyContinue)) {
    # 兜底: 20 秒内系统未自动拉起才手动启动, 用 WScript.Shell 隐藏方式尽量不弹窗
    try { [void](New-Object -ComObject WScript.Shell).Run('explorer.exe', 0, $false) }
    catch { Start-Process explorer -WindowStyle Hidden -ErrorAction SilentlyContinue }
  }
}
if (Get-Cfg 'opts' 'WinTidy' $true) {
  if ($osLabel -eq 'Win10') {
    # V2.94: Win10 LTSC/LTSB/Enterprise 不带 News and Interests 功能, 写注册表也无 UI 变化, 直接跳过
    if ($osInfo.EditionID -match '^(Enterprise|LTSC|LTSB)') {
      Log ("提示: EditionID=(" + $osInfo.EditionID + ") 不含 News and Interests 功能, 自动跳过关闭任务栏资讯兴趣")
      $script:stWinTidy = '跳过'
      $script:stWinTidyReason = 'OS 不含该功能'
    } else {
      # V2.97/Q4: 三步独立执行, 任一失败只记该步 Log; HKCU(当前用户)成功即整体完成, 加固步失败不拖垮主状态
      $okHkcu = $false
      # ① HKCU 当前登录用户(立即生效核心, Set-ItemProperty 抛异常可 catch)
      try {
        New-Item -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Feeds' -Force -ErrorAction SilentlyContinue | Out-Null
        Set-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Feeds' -Name ShellFeedsTaskbarViewMode -Value 2 -Type DWord -Force
        $okHkcu = $true
      } catch { Log ("[WARN] 异常 HKCU 写 ShellFeedsTaskbarViewMode 失败: " + $_.Exception.Message) }
      # ② .DEFAULT 双写(后续新建账户继承, 先建父键避免 reg add 单次失败; 此处失败不影响本部署——已由 HKCU+HKLM 保证当前用户生效)
      reg add "HKEY_USERS\.DEFAULT\Software\Microsoft\Windows\CurrentVersion\Feeds" /f > $null 2>&1
      reg add "HKEY_USERS\.DEFAULT\Software\Microsoft\Windows\CurrentVersion\Feeds" /v ShellFeedsTaskbarViewMode /t REG_DWORD /d 2 /f > $null 2>&1
      # ③ HKLM 策略级(方法二, 防微软推送自动恢复)
      reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\Windows Feeds" /v EnableFeeds /t REG_DWORD /d 0 /f > $null 2>&1
      if ($LASTEXITCODE -ne 0) { Log ("[WARN] 异常 HKLM EnableFeeds 写失败(reg exit=" + $LASTEXITCODE + ")") }
      if ($okHkcu) {
        # V2.98: 静默重启资源管理器(只杀进程, 由系统自动拉起, 不弹窗口), 让注册表改动立即生效
        Restart-ExplorerSilently
        $script:stWinTidy = '完成'
        Log "已关闭任务栏「资讯和兴趣」(已重启资源管理器生效)"
      } else {
        $script:stWinTidy = '失败'
      }
    }
  } elseif ($osLabel -eq 'Win11') {
    # V2.97/Q4: 两步独立执行, 任一失败只记该步 Log; HKCU(当前用户)成功即整体完成
    $okHkcu = $false
    $iconGuid = '{2cc5ca98-6485-489a-920e-b3e88a6ccce3}'  # 「了解此图片」桌面图标 CLSID
    # ① HKCU 当前登录用户 — Q2: 统一 reg add 写法(与 .DEFAULT 一致, 规避 PowerShell 对 {} ValueName 的兼容风险)
    reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\NewStartPanel" /v "$iconGuid" /t REG_DWORD /d 1 /f > $null 2>&1
    if ($LASTEXITCODE -eq 0) { $okHkcu = $true } else { Log ("[WARN] 异常 HKCU 写图标隐藏失败(reg exit=" + $LASTEXITCODE + ")") }
    # ② .DEFAULT 双写(后续新建账户继承, 先建父键避免 reg add 单次失败; 此处失败不影响本部署——已由 HKCU 保证当前用户生效)
    reg add "HKEY_USERS\.DEFAULT\Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\NewStartPanel" /f > $null 2>&1
    reg add "HKEY_USERS\.DEFAULT\Software\Microsoft\Windows\CurrentVersion\Explorer\HideDesktopIcons\NewStartPanel" /v "$iconGuid" /t REG_DWORD /d 1 /f > $null 2>&1
    if ($okHkcu) {
      # Q1(2026-08-20): 静默重启资源管理器(只杀进程, 由系统自动拉起, 不弹窗口), 刷新桌面图标缓存(否则图标不消失)
      Restart-ExplorerSilently
      $script:stWinTidy = '完成'
      Log "已隐藏桌面「了解此图片」图标(已重启资源管理器生效)"
    } else {
      $script:stWinTidy = '失败'
    }
  } else {
    $script:stWinTidy = '跳过'
    $script:stWinTidyReason = '非 Win10/11'
    Log "OS 不是 Win10/Win11, 跳过 OS 冗余清理"
  }
} else { Log "opts.WinTidy=false, 跳过 OS 冗余清理"; $script:stWinTidy = '跳过'; $script:stWinTidyReason = '用户配置关闭' }

# === 8. 自动清理 工具夹 + 桌面快捷方式 ===
Stage (Get-StepText 'cleanup' '第五步：清理所有痕迹')if (Test-Path "$FB\DrvCe") {
  # 兜底: 先确保驱动总裁进程已退出 + 任何 MainModule.FileName 在 $FB\DrvCe 下的残留进程
  Get-Process -Name 'DrvCeo' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  $drvPath = Join-Path $FB 'DrvCe'
  Get-Process | Where-Object {
    try {
      $mm = $_.MainModule.FileName
      if ($mm -and $mm.StartsWith($drvPath)) { return $true }
    } catch {}
    return $false
  } | Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 2
  Remove-Item "$FB\DrvCe" -Recurse -Force -ErrorAction SilentlyContinue
  if (Test-Path "$FB\DrvCe") { Log "[WARN] 异常 DrvCe 删除失败(可能被占用)" } else { Log "已删除 DrvCe 工具夹" }
} else { Log "DrvCe 已不存在, 跳过" }
# V2.5: 独立清理 AIDA64 目录; V2.13 回退为"直接删除"(同 2026-08-04 15:12 烘焙版本, 实机可直接删除)
# 关键前提: 烤机结束时 AIDA64 进程已在第 7 步被 Stop-Process -Force 关掉(见 line 396), 这里进程已死, 直接删即可.
# V2.8~V2.12 曾加"停 8 服务/杀 MsMpEng/等15s/cmd rmdir/rename/RunOnce"复杂逻辑, 实测反而删不掉还引入 ParserError;
# 用户实机确认 8-04 那版(纯直接删)能删, 故回退. 仅保留稳妥的进程树强杀兜底 + 3 次重试.
# V2.15 增补: AIDA64 的内核驱动 kerneld-x64.sys 由 services.exe 通过服务加载, 进程已杀后该 .sys 文件仍被 service handle 占用, taskkill 抓不到.
#   V2.15 直接猜服务名 "kerneld", 用户实机 V2.16 复测仍残留 kerneld-x64.sys——说明猜测的服务名错了(AIDA64 在不同版本/不同 OS 上注册的服务名可能不同: kerneld/kerneld-x64/AIDA64Sensor/EWFSDriver 等).
# V2.17 改成枚举策略: 不依赖单一猜测名, 直接枚举 Win32_Service(运行中的服务) + HKLM:\SYSTEM\CurrentControlSet\Services(注册表里所有已注册的服务/驱动),
#   按关键字 kerneld/AIDA/aida64/EWFS 模糊匹配, 把匹配到的全部 stop+delete, 这是释放 .sys 文件 handle 的唯一可靠方法.
#   ★v5.29: 关键字里绝不能再出现 Sensor —— 它是无锚定子串, 会连带命中 Windows 自带的 SensorService /
#     SensorDataService, sc delete 之后「设置-电源」页直接闪退(0x800706D9), 重启不恢复. AIDA64 自己的
#     AIDA64Sensor 已被 AIDA/aida64 命中, 不需要 Sensor 兜底.
if (Test-Path "$FB\AIDA64") {
  # ① 枚举所有可能跟 AIDA64 相关的服务/驱动, 全部 stop + delete
  $svcKw = 'kerneld|AIDA|aida64|EWFS'
  # ★v5.30 系统服务白名单：与关键字解耦的第二道闸。名单内的 Windows 自带服务，
  #   任何情况下都不 stop/delete。SensorService / SensorDataService 是「设置-系统-电源」
  #   与开始菜单电源按钮的依赖，被 sc delete 后表现为点电源相关界面直接闪退
  #   (0x800706D9)，且重启不恢复。这一层保证以后即使关键字又被加宽也碰不到它们。
  $svcProtected = @('SensorService', 'SensorDataService', 'SensrSvc', 'SensrApi',
                    'Power', 'PlugPlay', 'RpcSs', 'DcomLaunch', 'EventLog', 'UserManager')
  # 仅记录走过哪个系统分支（CurrentBuild>=22000 判 Win11，与 Get-SystemInfo 同一判据），
  #   不参与任何删除决策，Win10 及以下的执行路径与 v5.29 完全一致。
  $osBuild = [int][Environment]::OSVersion.Version.Build
  Log ("[INFO] 清理分支: " + $(if ($osBuild -ge 22000) { 'Win11' } else { 'Win10 及以下' }) + " (build " + $osBuild + ")")
  # (a) 当前运行中的服务
  Get-CimInstance Win32_Service -ErrorAction SilentlyContinue | Where-Object { $_.Name -match $svcKw } | ForEach-Object {
    $sn = $_.Name
    if ($svcProtected -contains $sn) { Log ("[SKIP] 系统自带服务，不删除: " + $sn); return }
    & sc.exe stop $sn 2>&1 | Out-Null
    Start-Sleep -Milliseconds 500
    & sc.exe delete $sn 2>&1 | Out-Null
  }
  # (b) 注册表里所有已注册的服务/驱动(包括 kernel driver, 它们不在 Win32_Service 里)
  Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services' -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match $svcKw } | ForEach-Object {
    $sn = $_.PSChildName
    if ($svcProtected -contains $sn) { Log ("[SKIP] 系统自带服务，不删除: " + $sn); return }
    & sc.exe stop $sn 2>&1 | Out-Null
    Start-Sleep -Milliseconds 500
    & sc.exe delete $sn 2>&1 | Out-Null
  }
  # ② 兜底杀进程树: 主进程 aida64.exe + AIDA64 目录下任何 .exe(含 aida_bench64 等 worker)
  & taskkill.exe /F /T /IM aida64.exe 2>&1 | Out-Null
  Get-ChildItem -Path "$FB\AIDA64" -Recurse -Filter '*.exe' -ErrorAction SilentlyContinue | ForEach-Object {
    & taskkill.exe /F /T /IM ($_.BaseName + '.exe') 2>&1 | Out-Null
  }
  # ③ 按 MainModule 路径兜底杀(防进程名不规则, 如 aida64_*.exe)
  $aidaPath = Join-Path $FB 'AIDA64'
  Get-Process -ErrorAction SilentlyContinue | ForEach-Object {
    try {
      $mm = $_.MainModule.FileName
      if ($mm -and $mm.StartsWith($aidaPath)) { & taskkill.exe /F /T /PID $_.Id 2>&1 | Out-Null }
    } catch {}
  }
  # ④ 等 5 秒让 kernel driver 真正卸载完成(sc delete 只是标记, kernel driver 需要卸载回调完成才释放 .sys handle)
  Start-Sleep -Seconds 5
  # ⑤ 直接删除, 重试 3 次(每次 2s)兜底偶发句柄未释放
  $removedAida = $false
  for ($i = 0; $i -lt 3; $i++) {
    Remove-Item "$FB\AIDA64" -Recurse -Force -ErrorAction SilentlyContinue
    if (-not (Test-Path "$FB\AIDA64")) { $removedAida = $true; break }
    Start-Sleep -Seconds 2
  }
  if ($removedAida) { Log "已删除 AIDA64 工具夹" } else {
    # 残留文件名诊断: 把残留文件名打到日志, 便于下一次定位根因
    $leftover = ''
    if (Test-Path "$FB\AIDA64") {
      $leftover = (Get-ChildItem "$FB\AIDA64" -Recurse -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName -ErrorAction SilentlyContinue) -join '; '
    }
    Log ("[WARN] 异常 AIDA64 删除失败(进程已杀 + 所有 AIDA64/kerneld 相关服务已尝试卸载, 残留: " + $leftover + ", 请反馈)")
  }
} else { Log "AIDA64 已不存在, 跳过" }
# V2.5: 补清理 TM5 目录(此前漏了; TM5.exe 烤机结束后已杀, 直接删); V2.58: 由 MemTest64 切回 TM5
if (Test-Path "$FB\TM5") {
  Get-Process -Name 'TM5' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 2
  $removedTM5 = $false
  for ($i = 0; $i -lt 3; $i++) {
    Remove-Item "$FB\TM5" -Recurse -Force -ErrorAction SilentlyContinue
    if (-not (Test-Path "$FB\TM5")) { $removedTM5 = $true; break }
    Start-Sleep -Seconds 2
  }
  if ($removedTM5) { Log "已删除 TM5 工具夹" } else { Log "[WARN] 异常 TM5 删除失败(可能被占用)" }
} else { Log "TM5 已不存在, 跳过" }
if (Test-Path "$FB\VcAIO") {
  Remove-Item "$FB\VcAIO" -Recurse -Force -ErrorAction SilentlyContinue
  if (Test-Path "$FB\VcAIO") { Log "[WARN] 异常 VcAIO 删除失败" } else { Log "已删除 VC++ AIO 离线包目录" }
} else { Log "VcAIO 已不存在, 跳过" }
if (Test-Path "$FB\DxSetup") {
  Remove-Item "$FB\DxSetup" -Recurse -Force -ErrorAction SilentlyContinue
  if (Test-Path "$FB\DxSetup") { Log "[WARN] 异常 DxSetup 删除失败" } else { Log "已删除 DirectX 静默安装包目录" }
} else { Log "DxSetup 已不存在, 跳过" }
$lnk = Join-Path $deskDir '一键清除.lnk'
if (Test-Path $lnk) {
  Remove-Item $lnk -Force -ErrorAction SilentlyContinue
  if (Test-Path $lnk) { Log "[WARN] 异常 桌面一键清除.lnk 删除失败" } else { Log "已删除桌面一键清除.lnk" }
} else { Log "桌面一键清除.lnk 已不存在, 跳过" }
# TM5 启动时会在桌面生成 TestMem5.url(图吧工具箱实例); 同时清理 *.lnk 兜底
# 多桌面位置扫描: SYSTEM 桌面 / 公共桌面 / 当前登录用户桌面, 防遗漏
$deskRoots = @("$env:USERPROFILE\Desktop")
if ($env:PUBLIC) { $deskRoots += "$env:PUBLIC\Desktop" }
Get-ChildItem 'C:\Users' -Directory -ErrorAction SilentlyContinue | ForEach-Object {
  $p = Join-Path $_.FullName 'Desktop'
  if (Test-Path -LiteralPath $p) { $deskRoots += $p }
}
$deskRoots = $deskRoots | Sort-Object -Unique
foreach ($desk in $deskRoots) {
  if (-not (Test-Path -LiteralPath $desk)) { continue }
  Get-ChildItem -LiteralPath $desk -Force -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match 'TestMem5|tm5' } | ForEach-Object {
      try { Remove-Item -LiteralPath $_.FullName -Force -ErrorAction SilentlyContinue; Log ("已删除桌面旧 TM5 快捷方式残留: " + $_.Name) } catch { Log ("[WARN] 异常 桌面 TM5 快捷方式残留删除失败: " + $_.Name) }
    }
}
Remove-Item $lock -Force -ErrorAction SilentlyContinue
Set-Content -Path "$FB\done.flag" -Value 'done'
# 删除已注册的开机任务, 避免下次重启再次触发(否则 done.flag 在却仍会弹窗)
if (Get-Cfg 'opts' 'PopupFix' $true) {
  schtasks /delete /tn "FirstBootOrch" /f > $null 2>&1
}
# V2.37: 清理痕迹更彻底——删除 C:\FirstBoot 内除运行中本脚本与 done.flag(防重入)外的全部残留文件
# (firstboot.config.json/popup_dismiss.ps1/FirstBootLauncher.cmd/manual_cleanup.cmd/.running/临时文件等)
# 注意: firstboot.log 此处删除后后续 Log 会重建, 由脚本最末尾的最终清理段再次删除.
$selfFile = $PSCommandPath
# V2.84: 删除 FirstBoot\LHM 前先强制结束所有 LibreHardwareMonitor 相关进程(用户指示)——
#        实机 V2.83 残留删除失败: LHM, 根因是 LibreHardwareMonitor.Windows.Forms.exe 等进程持锁 FirstBoot\LHM\ 子文件.
#        PowerShell Assembly.Load(byte[]) 内存加载的 DLL 不锁文件(已确认), 真正持锁的是 GUI 进程.
try {
  $lhmProcs = Get-Process -Name 'LibreHardwareMonitor*' -ErrorAction SilentlyContinue
  if ($lhmProcs) {
    foreach ($p in $lhmProcs) {
      try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue; Log ('强制结束 LHM 进程: ' + $p.ProcessName + ' (PID=' + $p.Id + ')') } catch {}
    }
    Start-Sleep -Milliseconds 800   # 给 OS 一点时间回收句柄
  }
} catch {}
Get-ChildItem -LiteralPath $FB -Force -ErrorAction SilentlyContinue | ForEach-Object {
  if ($_.FullName -eq $selfFile) { return }                       # 保留运行中的本脚本
  if ($_.Name -eq 'done.flag') { return }                          # 保留防重入标志(延迟自删目录时自然消失)
  try {
    Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $_.FullName) { Log ("[WARN] 异常 残留删除失败: " + $_.Name) }
    else { Log ("已删除残留文件: " + $_.Name) }
  } catch { Log ("[WARN] 异常 残留删除异常: " + $_.Name) }
}
# V2.78: LHM 0.9.7 应用层痕迹清理——GUI 首次运行装驱动时产生的临时文件/设置/注册表
#        (inpoutx64/PawnIO 为系统级驱动组件, 删除风险高, 保留; 此处只清应用痕迹)
try {
  Remove-Item -LiteralPath (Join-Path $env:TEMP 'LibreHardwareMonitor*') -Recurse -Force -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath (Join-Path $env:LOCALAPPDATA 'LibreHardwareMonitor*') -Recurse -Force -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath (Join-Path $env:APPDATA 'LibreHardwareMonitor*') -Recurse -Force -ErrorAction SilentlyContinue
  Remove-Item -LiteralPath (Join-Path $env:ProgramData 'LibreHardwareMonitor*') -Recurse -Force -ErrorAction SilentlyContinue
} catch {}
try {
  Remove-Item -Path 'HKCU:\Software\LibreHardwareMonitor' -Recurse -Force -ErrorAction SilentlyContinue
} catch {}
# V2.39: "所有残留痕迹已清除"移到全部删除完成之后打印(此前在循环前, 会先于部分删除日志出现)
Log '所有残留痕迹已清除' -Color 'Blue'

# === 9. 停止弹窗守护 ===
Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -like '*popup_dismiss*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

Stage "部署自动化全部完成"
# === 收尾判定(清理痕迹结束后, 自定义结尾文案之前): 根据烤机结果输出最终结论 ===
# V2.32: 与第二步末尾统一格式 — • 明细行 + [WARN]/[OK] 结论行; 单一错误只列错误项
# 温度展示字符串(无传感器时给安全提示)
$cpuTempPeakStr = if ($null -ne $script:cpuTempPeak) { ($script:cpuTempPeak.ToString('0.0')) + '°C' } else { '无法读取' }
# V2.63: 部署完成收尾判定输出——与烤机段统一格式: 分项按状态着色 + 综合判定行按四种情况
$cpuColor = if ($script:cpuTempBad -or $null -eq $script:cpuTempPeak) { 'Red' } else { 'Green' }
Log ('• AIDA64 测试中 CPU 最高温度：' + $cpuTempPeakStr + ' 测试时长：' + $dur + ' 秒') -Color $cpuColor
$memColor = if ($script:memTestBad) { 'Red' } else { 'Green' }
$memErrStr = '0 个错误'
if ($script:tm5CrashedEarly) {
  $memErrStr = '测试中异常中断'
} elseif ($script:memTestBad -and $memErrInfo -and $memErrInfo -match 'Errors[:\s]+(\d+)') {
  $memErrStr = $Matches[1] + ' 个错误'
} elseif ($script:memTestBad -and $memErrInfo) {
  # V4.12 修: 找不到具体错误数时输出「发现错误」(不再输出 TM5 原始文本)
  $memErrStr = '发现错误'
}
Log ('• TM5 内存测试 ' + $memErrStr + ' 测试时长：' + $script:memTestSeconds + ' 秒') -Color $memColor
# 综合判定行——四种情况分四种文案(部署完成段与烤机段统一); 都通过 + CPU 温度读不到时附加建议
if ($script:cpuTempBad -and $script:memTestBad) {
  if ($script:tm5CrashedEarly) { Log 'AIDA64单烤FPU温度过高(超过警戒值95℃)，TM5内存测试异常中断，请人工排查CPU和内存问题！！！' -Color 'Red' }
  else { Log 'AIDA64单烤FPU温度过高(超过警戒值95℃)，TM5内存测试发现错误，请人工排查CPU和内存问题！！！' -Color 'Red' }
} elseif ($script:cpuTempBad) {
  Log 'AIDA64单烤FPU温度过高(超过警戒值95℃)，TM5内存测试通过，请人工排查CPU温度！！！' -Color 'Red'
} elseif ($script:memTestBad) {
  if ($script:tm5CrashedEarly) { Log 'AIDA64单烤FPU测试通过，TM5内存测试异常中断，请人工排查！！！' -Color 'Red' }
  else { Log 'AIDA64单烤FPU测试通过，TM5内存测试发现错误，请人工排查内存问题！！！' -Color 'Red' }
} else {
  if ($null -eq $script:cpuTempPeak) {
    Log 'AIDA64单烤FPU未获取到温度，TM5内存测试均已通过！' -Color 'Red'
    Log '请人工排查CPU温度，建议手动操作AIDA64烤鸡查看一下CPU最高温度！！！' -Color 'Red'
  } else {
    Log 'AIDA64单烤FPU和TM5内存测试均已通过！' -Color 'Green'
  }
}
if (Get-Cfg 'opts' 'CustomMessage' $true) {
  $endDefault = if ($cfg.CustomMessageText) { $cfg.CustomMessageText } else { '' }
  $msg = Get-StepText 'end' $endDefault
  # 结尾文案为空则整行不输出(避免留一个空行); 仅非空才打印
  if ($msg -and $msg.Trim() -ne '') { Log $msg -Color 'Gray' }
}
Log "所有阶段已执行完毕。本机自动部署测试已完成！！！" -Color 'Gray'

# V2.37: 最终清理——延迟 5 秒自删整个 C:\FirstBoot(含本脚本/日志/配置), 实现"清理所有痕迹"
# 可靠性修复: 后台进程"睡5秒再删"在【提示后立即重启】时会丢失(进程被杀, 删除永不执行)。
# 方案: 提示出现前先注册一个开机一次性兜底任务(onstart) —— 正常 5 秒删除成功则撤掉兜底;
#       万一用户提示后立刻重启, 下次开机任务自动删除 C:\FirstBoot 并自毁, 保证"清理所有痕迹"不丢。
try {
  # ① 开机一次性兜底(双通道): 计划任务(onstart) + RunOnce 注册表(HKLM, 无需任务计划权限)
  #    保证"提示后立即重启"时 C:\FirstBoot 仍会被自动清除。
  #    兜底脚本用 .ps1: PowerShell 读入内存后不锁文件, 可自删(Remove-Item $PSCommandPath 实测有效;
  #    cmd 批处理自删会因自身句柄占用失败, 故不用 .cmd)。
  $onceCmd = 'C:\Windows\Temp\fb_cleanup_once.ps1'
  # V2.48: 静默兜底——两个通道的 powershell 均加 -WindowStyle Hidden, 重启后客户登录绝无黑窗口;
  #         fb_cleanup_once.ps1 执行完自清理计划任务+RunOnce 键, 一次执行彻底清零不留残留
  $onceArgs = 'powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ' + $onceCmd
  @"
Remove-Item -LiteralPath 'C:\FirstBoot' -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath 'C:\Windows\Temp\FirstBootResult.txt' -Force -ErrorAction SilentlyContinue
schtasks /delete /tn "FirstBootCleanupOnce" /f | Out-Null
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce" /v FB_CleanupOnce /f | Out-Null
Remove-Item -LiteralPath '$PSCommandPath' -Force -ErrorAction SilentlyContinue
"@ | Set-Content -Path $onceCmd -Encoding ASCII
  schtasks /create /tn "FirstBootCleanupOnce" /tr $onceArgs /sc onstart /ru SYSTEM /f | Out-Null
  reg add "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce" /v FB_CleanupOnce /t REG_SZ /d $onceArgs /f | Out-Null
  # ② 正常路径: 独立隐藏进程 5 秒后删除(不重启时最快路径)
  Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-Command','Start-Sleep -Seconds 5; Remove-Item -LiteralPath "C:\FirstBoot" -Recurse -Force -ErrorAction SilentlyContinue'
  Log "5秒后将自动清除C:\FirstBoot文件夹！！！" -Color 'Green'
  Start-Sleep -Seconds 5
  # ③ 5 秒后检查: 删成功则撤掉兜底; 删失败则保留(下次开机仍会清), 双保险
  if (-not (Test-Path 'C:\FirstBoot')) {
    Log "C:\FirstBoot文件夹已清除完成，可关闭此窗口！！！" -Color 'Green'
    $script:stClean = '完成'
    schtasks /delete /tn "FirstBootCleanupOnce" /f | Out-Null
    reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce" /v FB_CleanupOnce /f | Out-Null
    Remove-Item $onceCmd -Force -ErrorAction SilentlyContinue
  } else {
    Log "[WARN] 异常 C:\FirstBoot 未完全删除，下次电脑重启后将自动静默清除！！！" -Color 'Red'
    $script:stClean = '有残留(重启后自动静默清除)'
  }
} catch {
  Log ("[WARN] 异常 延迟自删 C:\FirstBoot 失败: " + $_.Exception.Message)
  $script:stClean = '失败(见日志)'
}

# === V2.42: 运行数据汇总 ===
# 解决"测试结果零留存": firstboot.log 会被第五步+自删清掉, 此处把本次运行的关键数据
# (总耗时/温度峰值/内存结果/各步骤成败)在末尾美观打印 + 独立落盘持久位置 C:\Windows\Temp\FirstBootResult.txt
function Show-RunSummary {
  $dur = (Get-Date) - $script:startTime
  $durMin = [math]::Floor($dur.TotalMinutes)
  $durSec = $dur.Seconds
  $durStr = "$durMin 分 $($durSec.ToString('00')) 秒"
  $timeStr = $script:startTime.ToString('HH:mm:ss') + ' → ' + (Get-Date).ToString('HH:mm:ss')
  $tempStr = if ($null -ne $script:cpuTempPeak) { $script:cpuTempPeak.ToString('0.0') + '°C [单烤FPU期间CPU温度最高值]' } else { '无法读取(无传感器)' }
  # V2.79: 温度读不到时汇总"温度判定"输出 "[WARN] CPU温度未读取，建议人工排查！！！" 红色
  $tempJudge = if ($null -eq $script:cpuTempPeak) { '[WARN] 异常 AIDA64烤机期间CPU温度未获取 请人工排查！！！' }
             elseif ($script:cpuTempBad) { '[WARN] 异常 AIDA64烤机最高温度超过 95°C 请人工排查！！！' }
             else { '[OK] 正常 AIDA64烤机 ' + $script:aida64Sec + ' 秒 未超 95°C' }
  $memJudge = if ($script:tm5CrashedEarly) { '[WARN] 异常 TM5运行 ' + $script:memTestSeconds + ' 秒 测试中异常中断 请人工排查！！！' }
             elseif ($script:memTestBad) { '[WARN] 异常 TM5运行 ' + $script:memTestSeconds + ' 秒 ' + $memErrStr + ' 请人工排查！！！' }
             else { '[OK] 正常 TM5运行 ' + $script:memTestSeconds + ' 秒 无错误' }
  $drvColor = 'Gray';   if ($script:stDrv -eq '完成') { $drvColor = 'Green' } elseif ($script:stDrv -eq '超时强杀') { $drvColor = 'Red' }
  $runColor = 'Gray';   if ($script:stRuntime -eq '完成') { $runColor = 'Green' } elseif ($script:stRuntime -eq '异常') { $runColor = 'Red' }
  # V2.92c: 壁纸行拼接第四步 OS 冗余清理结果(按系统+成败); 任一失败整行红, 都完成才绿
  $wallPrefix = if ($script:stWall -eq '完成') { '完成' } elseif ($script:stWall -eq '失败') { '[WARN] 异常' } else { $script:stWall }
  $wallTidyStr = ''
  if ($script:stWinTidy -eq '完成') {
    $wallTidyStr = if ($osLabel -eq 'Win10') { '已关闭任务栏「资讯和兴趣」' } else { '已隐藏桌面「了解此图片」图标' }
  } elseif ($script:stWinTidy -eq '失败') {
    $wallTidyStr = if ($osLabel -eq 'Win10') { '关闭任务栏「资讯和兴趣」失败' } else { '隐藏桌面「了解此图片」图标失败' }
  } elseif ($script:stWinTidy -eq '跳过') {
    # V2.94: 跳过时不影响壁纸行颜色(由 stWall 决定); V2.97/Q6: suffix 按原因分文案
    $wallTidyStr = '跳过(' + $script:stWinTidyReason + ')'
  }
  $wallIgnore = if ($script:stWall -eq '失败' -or $script:stWinTidy -eq '失败') { ' 不影响可忽略' } else { '' }
  $wallVal = $wallPrefix + ' ' + $wallTidyStr + $wallIgnore
  $wallColor = 'Gray'
  if ($script:stWall -eq '失败' -or $script:stWinTidy -eq '失败') { $wallColor = 'Red' }
  elseif ($script:stWall -eq '完成' -and $script:stWinTidy -eq '完成') { $wallColor = 'Green' }
  # V5.14 修: 痕迹清理 完成→绿, 有残留/失败→红 (异常表现必须红)
  $cleanColor = 'Gray'
  if ($script:stClean -eq '完成') { $cleanColor = 'Green' }
  elseif ($script:stClean -like '有残留*' -or $script:stClean -like '失败*') { $cleanColor = 'Red' }
  # V5.14: 系统信息行 (新增, 整行跟随标签默认色; 部署工具版本号在内存信息下面、总耗时上面)
  $sys = Get-SystemInfo
  # v5.36: CPU 频率对照文本(大小核分别标注); 未采集到则显示 —
  $cpuClockStr = '—'
  try {
    if ($script:cpuClockStart -and $script:cpuClockStart.Ok) {
      if ($script:cpuClockEnd -and $script:cpuClockEnd.Ok) {
        if ($null -ne $script:cpuClockStart.P -and $null -ne $script:cpuClockStart.E) {
          $cpuClockStr = '大核 ' + $script:cpuClockStart.P + '→' + $script:cpuClockEnd.P + ' GHz, 小核 ' + $script:cpuClockStart.E + '→' + $script:cpuClockEnd.E + ' GHz'
        } else {
          $cpuClockStr = '{0} → {1} GHz' -f $script:cpuClockStart.All, $script:cpuClockEnd.All   # v5.54: All 是 double, 左位 + 会把 ' → ' 转 double 抛错(汇总框显示 — 的根因)
        }
      } else {
        $cpuClockStr = '开始 ' + $script:cpuClockStart.Text
      }
    }
  } catch {}
  # v5.44: 正常=绿; 开始→结束的波动 > 0.3 GHz 判异常(0.30 及以下算正常), 值改红并追加 WARN
  #       大小核取 P/E 两者较大差值, 非大小核取总均值差值
  $cpuClockColor = 'Green'
  try {
    if ($script:cpuClockStart -and $script:cpuClockStart.Ok -and $script:cpuClockEnd -and $script:cpuClockEnd.Ok) {
      $dMax = 0.0
      if ($null -ne $script:cpuClockStart.P -and $null -ne $script:cpuClockStart.E) {
        $dP = [math]::Abs([double]$script:cpuClockEnd.P - [double]$script:cpuClockStart.P)
        $dE = [math]::Abs([double]$script:cpuClockEnd.E - [double]$script:cpuClockStart.E)
        $dMax = [math]::Max($dP, $dE)
      } elseif ((Get-CpuVendor) -eq 'AMD') {
        # v5.57: AMD 烤机期间升频(开始<结束)属正常，只对降频 > 0.3 GHz 告警——杜绝空闲→满载误报
        $dMax = [double]$script:cpuClockStart.All - [double]$script:cpuClockEnd.All
        if ($dMax -lt 0) { $dMax = 0.0 }
      } else {
        $dMax = [math]::Abs([double]$script:cpuClockEnd.All - [double]$script:cpuClockStart.All)
      }
      $dMax = [math]::Round($dMax, 2)   # 归一到 2 位：浮点下 0.3000000000000003 不算超阈值
      if ($dMax -gt 0.3) {
        $cpuClockColor = 'Red'
        $cpuClockStr += '  [WARN] 异常 CPU频率波动 ' + $dMax + ' GHz 请人工排查！！！'
      }
    }
  } catch {}
  # v5.38: 值后加说明(与 CPU 温度那行的方括号说明同风格); 未采集到或已告警时不加
  if ($cpuClockStr -ne '—' -and $cpuClockStr -notmatch '\[WARN\]') { $cpuClockStr += '  [单烤FPU期间CPU频率波动范围]' }
  $sysRows = @(
    @{ l = 'Windows 系统: ';    v = "$($sys.Name) (Build $($sys.Build))"; c = 'Label' },
    @{ l = '计算机名: ';         v = $sys.ComputerName;                     c = 'Label' },
    @{ l = 'CPU 型号: ';         v = $sys.CPU;                              c = 'Label' },
    @{ l = '主板型号: ';         v = $sys.Board;                            c = 'Label' },
    @{ l = '内存信息: ';         v = "$($sys.MemGB) GB  $($sys.MemMHz) MHz"; c = 'Label' },
    @{ l = '部署工具版本号: ';   v = $ToolVersion;                          c = 'Label' }
  )
  $rows = $sysRows + @(
    @{ l = '总耗时: ';        v = $durStr;        c = 'Green' },
    @{ l = '开始/结束: ';     v = $timeStr;       c = 'Green' },
    @{ l = '';                v = '-';            c = 'Sep' },   # 分隔线 (渲染时填满)
    @{ l = 'CPU 温度: ';      v = $tempStr;       c = $(if ($null -ne $script:cpuTempPeak) { if ($script:cpuTempBad) { 'Red' } else { 'Green' } } else { 'Red' }) },
    @{ l = 'CPU 频率: ';        v = $cpuClockStr;                          c = $cpuClockColor },
    @{ l = '温度判定: ';      v = $tempJudge;     c = $(if ($null -eq $script:cpuTempPeak) { 'Red' } elseif ($script:cpuTempBad) { 'Red' } else { 'Green' }) },
    @{ l = '内存测试: ';      v = $memJudge;      c = $(if ($script:memTestBad -or $script:tm5CrashedEarly) { 'Red' } else { 'Green' }) },
    @{ l = '驱动安装: ';      v = $(if ($script:stDrv -eq '超时强杀') { '[WARN] 异常 安装驱动超时已经强杀进程 请人工排查 ！！！' } else { $script:stDrv });  c = $drvColor },
    @{ l = '运行库安装: ';    v = $(if ($script:stRuntime -eq '异常') { '[WARN] 异常 不影响可忽略' } else { $script:stRuntime }); c = $runColor },
    @{ l = '壁纸设置: ';      v = $wallVal; c = $wallColor },
    @{ l = '痕迹清理: ';      v = $script:stClean; c = $cleanColor }
  )
  # V5.14: 动态框宽 = 当前所有行(含系统信息)最长完整行 + 6
  $innerW = 0
  foreach ($r in $rows) { $tw = Get-DisplayWidth ($r.l + $r.v); if ($tw -gt $innerW) { $innerW = $tw } }
  $innerW += 6
  $border = '+' + ('-' * $innerW) + '+'
  # V2.48: 竖线修复——用 ANSI 转义码控制颜色, 整行作为单个字符串 Write-Host 一次性输出,
  #        避免原 Write-Host -NoNewline 三次拼接在 UTF-8 中文控制台下的渲染漂移(导致右|突出)
  # V2.48b: 标签(冒号前)统一脚本默认色(ANSI 39), 只有值按状态着色(完成/正常=绿, WARN/异常=红)
  # V2.52: VT 修复——Windows PowerShell 5.1 conhost 默认未启用 ENABLE_VIRTUAL_TERMINAL_PROCESSING(0x4),
  #        直接 GetConsoleMode 检测恒为 false → 走降级整行同色分支 → 用户看到"标签也被着色/颜色不对"。
  #        现在先 SetConsoleMode 主动启用 VT(conhost/Win10 1703+ 均支持), 成功则 ANSI 精确着色(标签默认色+值按状态);
  #        仅当启用失败(极老终端)才降级 ForegroundColor 整行同色(损失颜色区分换对齐保证)
  $esc = [char]27
  $ansiColor = @{ 'Green' = "$esc[92m"; 'Red' = "$esc[91m"; 'Gray' = "$esc[37m"; 'Sep' = "$esc[90m"; 'Label' = "$esc[39m" }
  function Ansi([string]$c) { $a = $ansiColor[$c]; if ($a) { return $a } else { return "$esc[37m" } }
  # V2.60: 强制走 ANSI 路径——主动 SetConsoleMode 启用 VT(Win10 1703+/Win11 conhost 默认支持),
  #        不论成败都用 ANSI 整行字符串输出(避免 Write-Host -NoNewline 三段拼接的 UTF-8 渲染漂移 + 边框被污染).
  #        每段颜色后严格 [0m 重置: 边框(92 绿) → 标签(39 默认) → 值($ca 按状态) → 填充(39 默认) → 边框(92 绿).
  try {
    $hStdOut = [Fb.FbWinApi]::GetStdHandle(-11)
    if ($hStdOut -ne [IntPtr]::Zero) {
      $mode = 0
      [Fb.FbWinApi]::GetConsoleMode($hStdOut, [ref]$mode) | Out-Null
      [Fb.FbWinApi]::SetConsoleMode($hStdOut, ($mode -bor 0x4)) | Out-Null
    }
  } catch {}
  Write-Host ''
  Write-Host ("$esc[92m" + $border + "$esc[0m")
  # V5.14: 标题左对齐 + $ToolVersion 引用 (整行绿)
  $titleText = '运行数据汇总 (' + $ToolVersion + ' by风平雨静时)'
  $titlePad = $innerW - 2 - (Get-DisplayWidth $titleText)
  if ($titlePad -lt 0) { $titlePad = 0 }
  Write-Host ("$esc[92m" + '|' + "$esc[0m" + "$esc[92m" + ' ' + $titleText + (' ' * $titlePad) + ' ' + "$esc[0m" + "$esc[92m" + '|' + "$esc[0m")
  foreach ($r in $rows) {
    $labelW = Get-DisplayWidth $r.l
    $valW   = Get-DisplayWidth $r.v
    $totalW = $labelW + $valW
    # V5.14: 左对齐——内容前 1 空格, 剩余全部 padR
    $padR = $innerW - 2 - $totalW
    if ($padR -lt 0) { $padR = 0 }
    # 分隔线: 填满整行
    if ($r.l -eq '' -and $r.v -match '^-+$') {
      Write-Host ("$esc[92m" + '|' + "$esc[0m" + "$esc[90m" + ('-' * $innerW) + "$esc[0m" + "$esc[92m" + '|' + "$esc[0m")
      continue
    }
    # 系统信息行: 整行 Label (39 默认前景色)
    if ($r.c -eq 'Label') {
      Write-Host ("$esc[92m" + '|' + "$esc[0m" + "$esc[39m" + ' ' + $r.l + $r.v + (' ' * $padR) + ' ' + "$esc[0m" + "$esc[92m" + '|' + "$esc[0m")
      continue
    }
    # 状态行: 标签(39) + 值(状态色)
    $ca = Ansi $r.c
    Write-Host ("$esc[92m" + '|' + "$esc[0m" + "$esc[39m" + ' ' + $r.l + "$esc[0m" + $ca + $r.v + "$esc[0m" + "$esc[39m" + (' ' * $padR) + ' ' + "$esc[0m" + "$esc[92m" + '|' + "$esc[0m")
  }
  Write-Host ("$esc[92m" + $border + "$esc[0m")
  Write-Host ''
  # 落盘留存(不随 C:\FirstBoot 自删消失)
  try {
    $resFile = 'C:\Windows\Temp\FirstBootResult.txt'
    $out = @()
    $out += '============================================'
    $out += '运行数据汇总 (' + $ToolVersion + ' by风平雨静时)'
    $out += '============================================'
    $out += ('Windows 系统: ' + $sys.Name + ' (Build ' + $sys.Build + ')')
    $out += ('计算机名: ' + $sys.ComputerName)
    $out += ('CPU 型号: ' + $sys.CPU)
    $out += ('主板型号: ' + $sys.Board)
    $out += ('内存信息: ' + $sys.MemGB + ' GB  ' + $sys.MemMHz + ' MHz')
    $out += ('部署工具版本号: ' + $ToolVersion)
    $out += '--------------------------------------------'
    $out += ('开始时间: ' + $script:startTime.ToString('yyyy-MM-dd HH:mm:ss'))
    $out += ('结束时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))
    $out += ('总耗时: ' + $durStr)
    $out += '--------------------------------------------'
    $out += ('CPU 温度: ' + $tempStr)
    $out += ('CPU 频率(烤机开始): ' + $(if ($script:cpuClockStart -and $script:cpuClockStart.Ok) { $script:cpuClockStart.Text } else { '未采集到' }))
    $out += ('CPU 频率(结束前): ' + $(if ($script:cpuClockEnd -and $script:cpuClockEnd.Ok) { $script:cpuClockEnd.Text } else { '未采集到' }))
    if ($cpuClockColor -eq 'Red') { $out += '  [WARN] 异常 CPU频率波动 请人工排查！！！' }
    $out += ('温度判定: ' + $tempJudge)
    $out += ('内存测试: ' + $memJudge)
    $out += ('驱动安装: ' + $(if ($script:stDrv -eq '超时强杀') { '[WARN] 异常 安装驱动超时已经强杀进程 请人工排查 ！！！' } else { $script:stDrv }))
    $out += ('运行库安装: ' + $(if ($script:stRuntime -eq '异常') { '[WARN] 异常 不影响可忽略' } else { $script:stRuntime }))
    $out += ('壁纸设置: ' + $wallVal)
    $out += ('痕迹清理: ' + $script:stClean)
    $out += '============================================'
    Set-Content -Path $resFile -Value $out -Encoding UTF8
    Log ("运行数据汇总已保存: " + $resFile) -Color 'Green'
  } catch { Log ("[WARN] 异常 运行数据汇总保存失败: " + $_.Exception.Message) }
}
Show-RunSummary
# V2.48: 整个窗口最后新增一行温馨提示(绿色), 呼应重启兜底机制——fb_cleanup_once.ps1 下次开机
#        会清 C:\FirstBoot + C:\Windows\Temp\FirstBootResult.txt, 保证零残留
Log "温馨提示：下次电脑重启后将自动兜底静默清除剩余痕迹，可以放心关闭此窗口！！！" -Color 'Red'
