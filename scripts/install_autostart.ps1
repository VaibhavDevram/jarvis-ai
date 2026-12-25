# Creates a Windows Startup shortcut to launch Jarvis silently on login.
$ProjectDir = Split-Path -Parent $PSScriptRoot
$StartupDir = [Environment]::GetFolderPath("Startup")
$ShortcutPath = Join-Path $StartupDir "Jarvis AI.lnk"

$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut($ShortcutPath)
$Shortcut.TargetPath = "pythonw.exe"
$Shortcut.Arguments = "`"$ProjectDir\main.py`""
$Shortcut.WorkingDirectory = $ProjectDir
$Shortcut.Description = "J.A.R.V.I.S. AI Desktop Assistant"
$Shortcut.Save()

Write-Host "Autostart shortcut created at: $ShortcutPath"
