$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = ".venv/Scripts/python.exe"
& $python -m pytest -q
if ($LASTEXITCODE) { throw "Tests failed" }
& $python -m PyInstaller --noconfirm --onedir --windowed --name ROUTINE --icon assets/routine.ico --add-data "routine/default.toml:routine" --exclude-module pytest --exclude-module PIL --log-level WARN main.py
if ($LASTEXITCODE) { throw "Build failed" }
$target = Join-Path $PSScriptRoot "dist/ROUTINE"
Copy-Item assets,configs -Destination $target -Recurse -Force
Copy-Item README.md -Destination $target
$proc = Start-Process -FilePath "$target/ROUTINE.exe" -WindowStyle Hidden -ArgumentList '--smoke' -PassThru -Wait
if ($proc.ExitCode) {throw "EXE smoke failed"}
Compress-Archive -Path $target -DestinationPath 'dist/ROUTINE-Windows-x64.zip' -Force
