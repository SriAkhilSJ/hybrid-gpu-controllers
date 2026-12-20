param(
    [string]$Pythonw = "",
    [string]$Name = "Hybrid AI",
    [switch]$NoStartMenu
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$icon = Join-Path $root "assets\hgc.ico"
$launcher = Join-Path $root "src\app\launcher.py"

if (-not (Test-Path $icon)) {
    throw "Icon not found: $icon. Run: python scripts/make_icon.py"
}
if (-not (Test-Path $launcher)) {
    throw "Launcher not found: $launcher"
}

if (-not $Pythonw) {
    if ($env:HGC_PYTHONW -and (Test-Path $env:HGC_PYTHONW)) {
        $Pythonw = $env:HGC_PYTHONW
    } else {
        # Prefer the Python 3.11 install that has the project's dependencies (httpx).
        $preferred = Join-Path $env:LOCALAPPDATA "Programs\Python\Python311\pythonw.exe"
        if (Test-Path $preferred) {
            $Pythonw = $preferred
        } else {
            $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
            if ($cmd) {
                $Pythonw = $cmd.Source
            } else {
                $py = Get-Command python.exe -ErrorAction SilentlyContinue
                if ($py) {
                    $candidate = Join-Path (Split-Path $py.Source) "pythonw.exe"
                    if (Test-Path $candidate) { $Pythonw = $candidate }
                }
            }
        }
    }
}
if (-not $Pythonw -or -not (Test-Path $Pythonw)) {
    throw "pythonw.exe not found. Pass -Pythonw 'C:\path\to\pythonw.exe'."
}

$ws = New-Object -ComObject WScript.Shell

function New-HgcShortcut([string]$Directory) {
    if (-not (Test-Path $Directory)) { return $null }
    $path = Join-Path $Directory "$Name.lnk"
    $sc = $ws.CreateShortcut($path)
    $sc.TargetPath = $Pythonw
    $sc.Arguments = '"' + $launcher + '"'
    $sc.WorkingDirectory = $root
    $sc.IconLocation = "$icon,0"
    $sc.Description = "Start Hybrid AI automation (OpenAI-compatible gateway + failover monitor)"
    $sc.WindowStyle = 1
    $sc.Save()
    return $path
}

$desktop = [Environment]::GetFolderPath("Desktop")
$created = @()
$created += New-HgcShortcut $desktop

if (-not $NoStartMenu) {
    $programs = [Environment]::GetFolderPath("Programs")
    $created += New-HgcShortcut $programs
}

Write-Output "pythonw : $Pythonw"
Write-Output "launcher: $launcher"
Write-Output "icon    : $icon"
foreach ($p in $created) { if ($p) { Write-Output "shortcut: $p" } }
