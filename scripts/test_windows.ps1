# Run the tests and real launcher from a fresh extraction with a space in its path.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$zip = Join-Path $root 'dist\Orbit-Windows-x64.zip'
$work = Join-Path ([IO.Path]::GetTempPath()) ("Orbit check " + [guid]::NewGuid())
$orbit = Join-Path $work 'Orbit'
$pythonw = Join-Path $orbit 'runtime\pythonw.exe'
$oldSettings = $env:LOCALAPPDATA
$oldMaps = $env:ORBIT_MAPS

try {
    Expand-Archive -LiteralPath $zip -DestinationPath $work
    $env:LOCALAPPDATA = Join-Path $work 'Settings'
    $env:ORBIT_MAPS = Join-Path $work 'My mind maps'
    & "$orbit\runtime\python.exe" -B -m unittest discover -s "$orbit\app\tests" -v
    if ($LASTEXITCODE -ne 0) { throw 'Packaged tests failed' }

    # Orbit.exe hands off to pythonw.exe and exits. Check the actual editor window.
    Start-Process -FilePath "$orbit\Orbit.exe" -WorkingDirectory $work
    $deadline = (Get-Date).AddSeconds(45)
    do {
        Start-Sleep -Milliseconds 500
        $editor = Get-Process -Name pythonw -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -eq $pythonw -and $_.MainWindowTitle -like 'Orbit*Mind maps' }
    } until ($editor -or (Get-Date) -ge $deadline)
    if (-not $editor) {
        Get-ChildItem "$env:LOCALAPPDATA\OrbitMaps\*.log" -ErrorAction SilentlyContinue | Get-Content
        throw 'Orbit did not open its main window'
    }
    Write-Host "Opened $($editor.MainWindowTitle) using the bundled runtime."
    $null = $editor.CloseMainWindow()
    if (-not $editor.WaitForExit(10000)) { throw 'Orbit did not exit cleanly' }
} finally {
    $env:LOCALAPPDATA = $oldSettings
    $env:ORBIT_MAPS = $oldMaps
    # Limit cleanup to processes started from this unique test directory.
    Get-Process -Name pythonw,Orbit -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -in @($pythonw, "$orbit\Orbit.exe") } |
        Stop-Process -Force
    if (Test-Path $work) { Remove-Item -LiteralPath $work -Recurse -Force }
}
