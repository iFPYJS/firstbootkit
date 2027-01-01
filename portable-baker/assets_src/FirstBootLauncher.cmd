@echo off
REM V2.55: 加批处理自提权, 防止手动双击时 powershell 无管理员权限导致 TM5 AWE 弹窗 (V2.36 引入, V2.55 沿用)
>nul 2>&1 "%SYSTEMROOT%\system32\cacls.exe" "%SYSTEMROOT%\system32\config\system"
if '%errorlevel%' NEQ '0' (
    echo 正在请求管理员权限, 请点击"是"...
    goto UACPrompt
) else ( goto gotAdmin )

:UACPrompt
    echo Set UAC = CreateObject^("Shell.Application"^) > "%temp%\getadmin.vbs"
    echo UAC.ShellExecute "%~s0", "", "", "runas", 1 >> "%temp%\getadmin.vbs"
    "%temp%\getadmin.vbs"
    exit /b

:gotAdmin
    if exist "%temp%\getadmin.vbs" ( del /f /q "%temp%\getadmin.vbs" )
    cd /d "%~dp0"

start "" powershell -NoProfile -ExecutionPolicy Bypass -NoExit -WindowStyle Normal -File C:\FirstBoot\FirstBootOrchestrator.ps1
del /f /q "%~f0"
