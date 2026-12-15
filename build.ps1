$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$python = ".venv/Scripts/python.exe"
& $python -m pytest -q
if ($LASTEXITCODE) { throw "Tests failed" }
& $python -m PyInstaller --noconfirm --distpath build/release --onedir --windowed --name ROUTINE-0.3.2-R2.1 --icon assets/routine.ico --add-data "routine/default.toml:routine" --add-data "routine/rendering/theme.toml:routine/rendering" --add-data "routine/audio/music.toml:routine/audio" --add-data "routine/audio/audio.toml:routine/audio" --exclude-module pytest --exclude-module PIL --log-level WARN main.py
if ($LASTEXITCODE) { throw "Build failed" }
$target = Join-Path $PSScriptRoot "build/release/ROUTINE-0.3.2-R2.1"
Copy-Item configs -Destination $target -Recurse -Force
New-Item -ItemType Directory -Path "$target/assets" -Force | Out-Null
Copy-Item assets/art,assets/audio,assets/pygame-licenses,assets/LICENSE_PYTHON.txt -Destination "$target/assets" -Recurse -Force
Copy-Item README.md -Destination $target
& $python -c "import sys,subprocess; sys.exit(subprocess.run([sys.argv[1],'--smoke','--integration'],timeout=45).returncode)" "$target/ROUTINE-0.3.2-R2.1.exe"
if ($LASTEXITCODE) {throw "EXE smoke failed"}
New-Item -ItemType Directory -Path dist -Force | Out-Null
Copy-Item -LiteralPath $target -Destination dist -Recurse -Force
Compress-Archive -Path $target -DestinationPath 'dist/ROUTINE-0.3.2-R2.1-Windows-x64.zip' -Force

