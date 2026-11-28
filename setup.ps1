# 一键安装 Python 环境（Windows）。用法：在本目录运行  powershell -ExecutionPolicy Bypass -File setup.ps1
# 可选参数 -Cpu：没有 NVIDIA 显卡时安装 CPU 版 torch
param([switch]$Cpu)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

$py = $null
foreach ($cand in @('py -3.12', 'py -3.11', 'python')) {
    try {
        $v = & cmd /c "$cand --version" 2>$null
        if ($v -match 'Python 3\.(1[0-2])') { $py = $cand; break }
    } catch {}
}
if (-not $py) { throw 'Python 3.10 - 3.12 not found. Please install Python 3.12 first.' }
Write-Host "Using $py"

if (-not (Test-Path "$root\.venv\Scripts\python.exe")) { cmd /c "$py -m venv `"$root\.venv`"" }
$vpy = "$root\.venv\Scripts\python.exe"
& $vpy -m pip install --upgrade pip
if ($Cpu) { & $vpy -m pip install torch torchvision }
else { & $vpy -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128 }
& $vpy -m pip install -r "$root\requirements.txt"
& $vpy -c "import torch; print('torch', torch.__version__, 'CUDA:', torch.cuda.is_available())"
Write-Host 'Done. Next: run build.ps1 to build the desktop app.'
