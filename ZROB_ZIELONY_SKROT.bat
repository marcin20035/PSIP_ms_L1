@echo off
setlocal
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$base = (Get-Location).Path; $desktop = [Environment]::GetFolderPath('Desktop'); $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop 'MAPA H3 - START.lnk')); $shortcut.TargetPath = Join-Path $base 'URUCHOM_MAPE_H3.bat'; $shortcut.WorkingDirectory = $base; $shortcut.IconLocation = (Join-Path $base 'ZIELONY_START_H3.ico') + ',0'; $shortcut.Description = 'PSIP - mapa H3 i agregacje BDOT10k'; $shortcut.Save()"
if errorlevel 1 (
    echo Nie udalo sie utworzyc skrotu.
) else (
    echo Gotowe! Na pulpicie jest zielony przycisk MAPA H3 - START.
)
pause
