# -*- coding: utf-8 -*-
# gen_cmd.py - 生成两个 GBK(cp936) 无 BOM 的 .cmd 文件
# 触发链加 -NoExit 让编排命令窗口常驻并显示进度
base = r'D:\WorkBuddy\FirPE\FirstBootKit'

sc = '@echo off\r\n' \
     'REM Windows auto-runs this at first boot (C:\\Windows\\Setup\\Scripts). ' \
     'Registers a logon task so the orchestrator always runs with a visible, non-closing window.\r\n' \
     'schtasks /create /tn "FirstBootOrch" /tr "powershell -NoProfile -ExecutionPolicy Bypass ' \
     '-NoExit -WindowStyle Normal -File C:\\FirstBoot\\FirstBootOrchestrator.ps1" /sc onlogon /rl highest /f\r\n'
with open(base + r'\SetupComplete.cmd', 'wb') as f:
    f.write(sc.encode('cp936'))

la = '@echo off\r\n' \
     'start "" powershell -NoProfile -ExecutionPolicy Bypass -NoExit -WindowStyle Normal ' \
     '-File C:\\FirstBoot\\FirstBootOrchestrator.ps1\r\n' \
     'del /f /q "%~f0"\r\n'
with open(base + r'\FirstBootLauncher.cmd', 'wb') as f:
    f.write(la.encode('cp936'))

# 验证
for name in ('SetupComplete.cmd', 'FirstBootLauncher.cmd'):
    p = base + '\\' + name
    b = open(p, 'rb').read()
    print(name, 'size=', len(b), 'first3=', ' '.join('%02X' % x for x in b[:3]),
          'NO_BOM=', b[:3] != b'\xef\xbb\xbf')
print('written ok')
