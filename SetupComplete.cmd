@echo off
REM Windows auto-runs this at first boot (C:\Windows\Setup\Scripts). Registers a logon task so the orchestrator always runs with a visible, non-closing window.
schtasks /create /tn "FirstBootOrch" /tr "powershell -NoProfile -ExecutionPolicy Bypass -NoExit -WindowStyle Normal -File C:\FirstBoot\FirstBootOrchestrator.ps1" /sc onlogon /rl highest /f
