@echo off
REM ============================================================
REM FirstBootKit 桌面一键清除 (v5.14 增强版)
REM 场景: ①不需要自动部署 ②自动部署中途关闭脚本窗口后悔了
REM 功能: 强杀全部 FirstBoot 相关进程 -> 删计划任务/RunOnce(防重启再拉起)
REM       -> 删除 C:\FirstBoot 全部内容 -> 删桌面图标 -> 删其他残留
REM       -> 弹窗结果 -> 立即自删整个 C:\FirstBoot(含本脚本)
REM ============================================================

REM --- 1 管理员权限自检与自提权 (net session 检测比 cacls 可靠, RunAs 比 vbs 可靠) ---
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo 正在请求管理员权限...
    echo 请在 UAC 弹窗中点击"是"以继续清理!
    echo.
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

cd /d "%SystemRoot%"
setlocal enabledelayedexpansion
set "FB=C:\FirstBoot"
set /a DEL_OK=0
set /a DEL_FAIL=0

echo ==========================================
echo   一键清除执行中...
echo ==========================================

REM --- 2 强杀全部 FirstBoot 相关进程(核心增强) ---
REM     2a. 按命令行匹配: 杀所有 CommandLine 含 FirstBoot/popup_dismiss 的进程
REM         (自动部署宿主 powershell / 守护 / 工具链 / 安装器), 排除当前执行链
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { ($_.CommandLine -match 'FirstBoot|popup_dismiss|LibreHardwareMonitor') -and $_.ProcessId -ne $PID -and -not ($_.Name -eq 'cmd.exe' -and $_.CommandLine -match 'manual_cleanup') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" 2>nul
REM     2b. 显式进程名兜底 (命令行读取失败/无权限时)
for %%P in (DrvCeo.exe aida64.exe aida64e.exe TM5.exe LibreHardwareMonitor.Windows.Forms.exe VisualCppRedist_AIO_x86_x64.exe DXSETUP.exe popup_dismiss.exe) do (
    taskkill /f /im %%P 2>nul
)
timeout /t 2 /nobreak >nul

REM --- 3 删除计划任务 + RunOnce/Run 注册表 (防重启后自动部署再次拉起) ---
schtasks /delete /tn "FirstBootOrch" /f >nul 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce" /v "FirstBootLauncher" /f >nul 2>&1
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run" /v "FirstBootLauncher" /f >nul 2>&1
reg delete "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce" /v "FirstBootLauncher" /f >nul 2>&1

REM --- 4 删除 C:\FirstBoot 内全部内容(目录+文件, 逐项报告) ---
if exist "%FB%" (
    for /f "delims=" %%F in ('dir /b /a "%FB%" 2^>nul') do (
        if /i "%%F"=="manual_cleanup.cmd" (
            echo  [跳过] 本脚本 manual_cleanup.cmd 留待末尾自删
        ) else (
            if exist "%FB%\%%F\" (
                rmdir /s /q "%FB%\%%F" 2>nul
                if exist "%FB%\%%F\" (
                    echo  [失败] 目录 %%F 删除失败
                    set /a DEL_FAIL+=1
                ) else (
                    echo  [成功] 目录 %%F 已删除
                    set /a DEL_OK+=1
                )
            ) else (
                del /f /q "%FB%\%%F" 2>nul
                if exist "%FB%\%%F" (
                    echo  [失败] 文件 %%F 删除失败
                    set /a DEL_FAIL+=1
                ) else (
                    echo  [成功] 文件 %%F 已删除
                    set /a DEL_OK+=1
                )
            )
        )
    )
) else (
    echo  C:\FirstBoot 已不存在, 跳过
)

REM --- 5 删除桌面"一键清除"图标(真实桌面+公共桌面+所有用户桌面+OneDrive) ---
set /a LNK_DEL=0
set "REAL_DESK=%USERPROFILE%\Desktop"
for /f "delims=" %%D in ('powershell -NoProfile -Command "[Environment]::GetFolderPath('Desktop')" 2^>nul') do set "REAL_DESK=%%D"
if exist "%REAL_DESK%\一键清除.lnk" ( del /f /q "%REAL_DESK%\一键清除.lnk" 2>nul & set /a LNK_DEL+=1 )
if defined PUBLIC if exist "%PUBLIC%\Desktop\一键清除.lnk" ( del /f /q "%PUBLIC%\Desktop\一键清除.lnk" 2>nul & set /a LNK_DEL+=1 )
for /d %%U in (C:\Users\*) do (
    if exist "%%U\Desktop\一键清除.lnk" ( del /f /q "%%U\Desktop\一键清除.lnk" 2>nul & set /a LNK_DEL+=1 )
    if exist "%%U\OneDrive\Desktop\一键清除.lnk" ( del /f /q "%%U\OneDrive\Desktop\一键清除.lnk" 2>nul & set /a LNK_DEL+=1 )
)

REM --- 6 删除其他残留痕迹 ---
del /f /q "C:\Windows\Temp\FirstBootResult.txt" 2>nul
powershell -NoProfile -Command "Remove-Item -LiteralPath (Join-Path $env:TEMP 'LibreHardwareMonitor*') -Recurse -Force -ErrorAction SilentlyContinue; Remove-Item -LiteralPath (Join-Path $env:LOCALAPPDATA 'LibreHardwareMonitor*') -Recurse -Force -ErrorAction SilentlyContinue; Remove-Item -LiteralPath (Join-Path $env:APPDATA 'LibreHardwareMonitor*') -Recurse -Force -ErrorAction SilentlyContinue; Remove-Item -LiteralPath (Join-Path $env:ProgramData 'LibreHardwareMonitor*') -Recurse -Force -ErrorAction SilentlyContinue; Remove-Item -Path 'HKCU:\Software\LibreHardwareMonitor' -Recurse -Force -ErrorAction SilentlyContinue" 2>nul

echo ==========================================
echo   清理完成: 成功 !DEL_OK! 项, 失败 !DEL_FAIL! 项
echo   桌面图标已删除 !LNK_DEL! 个
echo ==========================================

REM --- 7 弹窗明确结果 ---
set "RES=%temp%\fb_cleanup_result.txt"
> "%RES%" echo 一键清除执行完成:
>> "%RES%" echo 成功 !DEL_OK! 项, 失败 !DEL_FAIL! 项
>> "%RES%" echo 桌面"一键清除"图标已删除 !LNK_DEL! 个
>> "%RES%" echo.
>> "%RES%" echo 点击弹窗的确定后，C:\FirstBoot 与桌面一键清理图标将立即清除！
powershell -NoProfile -Command "Write-Host '' -ForegroundColor Red; Write-Host '点击弹窗的确定后，' -ForegroundColor Red; Write-Host 'C:\FirstBoot 与桌面一键清理图标将立即清除！' -ForegroundColor Red" 2>nul
if exist "%FB%" (
    >> "%RES%" echo C:\FirstBoot 目录将立即自动删除.
) else (
    >> "%RES%" echo C:\FirstBoot 已不存在, 系统已干净.
)
powershell -NoProfile -Command "$t=[IO.File]::ReadAllText('%RES%',[Text.Encoding]::Default); Add-Type -AssemblyName System.Windows.Forms; [System.Windows.Forms.MessageBox]::Show($t,'一键清除结果','OK','Information')" 2>nul
del /f /q "%RES%" 2>nul

REM --- 8 独立隐藏进程立即删除整个 C:\FirstBoot(含本脚本), 保证目录级彻底清理 ---
REM     要点: cmd 启动独立进程后立即退出(释放对 manual_cleanup.cmd 的句柄),
REM           独立进程内部重试删除(每 300ms, 最多 6 秒), 确保删除成功
if exist "%FB%" (
    start "" /min powershell -NoProfile -WindowStyle Hidden -Command "$n=0; do { Remove-Item -LiteralPath 'C:\FirstBoot' -Recurse -Force -ErrorAction SilentlyContinue; $n++; if (-not (Test-Path 'C:\FirstBoot')) { break }; Start-Sleep -Milliseconds 300 } while ($n -lt 20)" 2>nul
)
exit /b
