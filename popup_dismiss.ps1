# popup_dismiss.ps1
# 后台守护: 自动关闭/跳过 驱动总裁/图吧/AIDA64 弹出的 更新/升级/激活/试用 类对话框
# 只处理弹出对话框, 跳过进程主窗口(防误关 AIDA64/驱动总裁主界面)
param(
  [int]$TimeoutSec = 2100,
  # 注意: 不含 DrvCeo! 驱动总裁 -a 自动模式无需交互, 且其界面常含"更新"等词会命中
  #       alertWords, 误关窗口会中断驱动安装(实测: 驱动未装完进程被提前关). 仅管 AIDA64/图吧弹窗.
  # V2.9: 图吧(tuba)已不烤入 WIM, 仅 watch aida64; 保留 tuba 兜底(旧镜像兼容)
  [string[]]$Watch = @("aida64","tuba")
)
if ($Watch.Count -eq 1 -and $Watch[0].Contains(',')) { $Watch = $Watch[0] -split ',' }

Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName System.Windows.Forms

$skipWords = @("跳过","否","取消","以后","不再提醒","稍后","暂不","拒绝","Skip","No","Cancel","Later","Remind","Decline","Not Now","Ask Me Later")
$alertWords = @("更新","升级","新版本","update","upgrade","激活","激活码","注册","授权","试用","激活产品","activation","trial","license","register","activate")

$root = [System.Windows.Automation.AutomationElement]::RootElement
$winCond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Window)
$btnCond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)

$start = Get-Date
while ((Get-Date) - $start -lt [TimeSpan]::FromSeconds($TimeoutSec)) {
  try {
    $wins = $root.FindAll([System.Windows.Automation.TreeScope]::Children, $winCond)
    foreach ($w in $wins) {
      $title = $w.Current.Name
      if ([string]::IsNullOrWhiteSpace($title)) { continue }
      $tl = $title.ToLower()
      $isAlert = $false
      foreach ($a in $alertWords) { if ($tl.Contains($a.ToLower())) { $isAlert = $true; break } }
      if (-not $isAlert) { continue }
      $procId = $w.Current.ProcessId
      if ($procId -le 0) { continue }
      $proc = $null
      try { $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue } catch {}
      if (-not $proc) { continue }
      $pname = $proc.ProcessName
      $okProc = $false
      foreach ($wp in $Watch) { if ($pname -like "$wp*") { $okProc = $true; break } }
      if (-not $okProc) { continue }
      $isMain = $false
      try { $isMain = ($proc.MainWindowHandle -eq $w.Current.NativeWindowHandle) } catch {}
      if ($isMain) { continue }
      $clicked = $false
      $btns = $w.FindAll([System.Windows.Automation.TreeScope]::Descendants, $btnCond)
      foreach ($b in $btns) {
        $bn = $b.Current.Name
        if ([string]::IsNullOrWhiteSpace($bn)) { continue }
        $bnl = $bn.ToLower()
        foreach ($sw in $skipWords) {
          if ($bnl.Contains($sw.ToLower())) {
            try { $b.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke() } catch {}
            $clicked = $true
            break
          }
        }
        if ($clicked) { break }
      }
      if (-not $clicked) {
        try { $wp2 = $w.GetCurrentPattern([System.Windows.Automation.WindowPattern]::Pattern); $wp2.Close() } catch {}
      }
      try { Add-Content -Path "$env:TEMP\popup_dismiss.log" -Value ("$(Get-Date) dismissed: $title ($pname)") -ErrorAction SilentlyContinue } catch {}
    }
  } catch {}
  Start-Sleep -Seconds 2
}
