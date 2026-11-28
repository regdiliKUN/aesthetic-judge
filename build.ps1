# 编译桌面程序（WinForms + WebView2 独立窗口）。用法：powershell -ExecutionPolicy Bypass -File build.ps1 [-Shortcut]
# -Shortcut：同时在桌面创建快捷方式
param([switch]$Shortcut)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$name = '审美裁判'
$ver = '1.0.2903.40'   # Microsoft.Web.WebView2 SDK 版本
$pkg = "$root\launcher\webview2_pkg"

if (-not (Test-Path "$pkg\x\lib\net462\Microsoft.Web.WebView2.WinForms.dll")) {
    New-Item -ItemType Directory -Force $pkg | Out-Null
    Write-Host "Downloading WebView2 SDK $ver from nuget.org ..."
    Invoke-WebRequest -UseBasicParsing "https://www.nuget.org/api/v2/package/Microsoft.Web.WebView2/$ver" -OutFile "$pkg\wv2.zip"
    Expand-Archive -Force "$pkg\wv2.zip" "$pkg\x"
    Remove-Item "$pkg\wv2.zip"
}
Copy-Item "$pkg\x\lib\net462\Microsoft.Web.WebView2.Core.dll", "$pkg\x\lib\net462\Microsoft.Web.WebView2.WinForms.dll", "$pkg\x\runtimes\win-x64\native\WebView2Loader.dll" $root -Force

$csc = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
& $csc /nologo /codepage:65001 /target:winexe /platform:x64 /optimize+ "/win32icon:$root\launcher\icon.ico" `
    /r:System.Windows.Forms.dll /r:System.Drawing.dll "/r:$root\Microsoft.Web.WebView2.Core.dll" `
    "/r:$root\Microsoft.Web.WebView2.WinForms.dll" "/out:$root\$name.exe" "$root\launcher\Launcher.cs"
if ($LASTEXITCODE) { throw 'Compile failed' }
Copy-Item "$root\launcher\icon.ico" "$root\$name.ico" -Force
Write-Host "Built $root\$name.exe"

if ($Shortcut) {
    $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) "$name.lnk"
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    $s.TargetPath = "$root\$name.exe"; $s.WorkingDirectory = $root; $s.IconLocation = "$root\$name.ico,0"; $s.Save()
    Write-Host "Shortcut: $lnk"
}
