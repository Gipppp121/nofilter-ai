# nofilter-ai installer (Windows PowerShell)
#   irm https://raw.githubusercontent.com/Gipppp121/nofilter-ai/main/install.ps1 | iex
$ErrorActionPreference = "Stop"
$Raw = if ($env:NOFILTER_RAW) { $env:NOFILTER_RAW } else { "https://raw.githubusercontent.com/Gipppp121/nofilter-ai/main" }
$App = Join-Path $HOME ".nofilter\app"
$Bin = Join-Path $HOME ".nofilter\bin"

$py = $null
foreach ($c in @("py", "python", "python3")) {
  $cmd = Get-Command $c -ErrorAction SilentlyContinue
  if ($cmd -and $cmd.Source -notlike "*WindowsApps*") { $py = $cmd.Source; break }
}
if (-not $py) {
  Write-Host "Python 3.9+ not found, installing it with winget..." -ForegroundColor Yellow
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
  $py = (Get-Command python -ErrorAction Stop).Source
}

New-Item -ItemType Directory -Force -Path (Join-Path $App "catalog"), (Join-Path $App "web"), $Bin | Out-Null
foreach ($f in @("nofilter.py", "catalog/models.json", "catalog/refusal-test.json", "web/chat.html")) {
  Invoke-WebRequest -UseBasicParsing -Uri "$Raw/$f" -OutFile (Join-Path $App $f)
}
Set-Content -Path (Join-Path $Bin "nofilter.cmd") -Value ("@echo off`r`n`"$py`" `"$App\nofilter.py`" %*") -Encoding ASCII

$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$Bin*") {
  [Environment]::SetEnvironmentVariable("Path", "$userPath;$Bin", "User")
  $env:Path = "$env:Path;$Bin"
}
Write-Host "+ installed nofilter -> $Bin\nofilter.cmd" -ForegroundColor Green
& $py (Join-Path $App "nofilter.py")
Write-Host ""
Write-Host "start chatting now (free cloud, no key):  nofilter chat" -ForegroundColor White
