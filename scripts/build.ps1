$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$python = Join-Path $PWD '.venv\Scripts\python.exe'
if (!(Test-Path $python)) { throw 'Create .venv using the instructions in README.md.' }
& $python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
& $python scripts/notices.py
if ($LASTEXITCODE -ne 0) { throw "Licenses missing" }
& $python -m PyInstaller --onefile --noconfirm --clean --noupx --log-level WARN --paths src --icon static/img/favicon.ico --name GDUTCourseAssistant --add-data "static:static" --collect-submodules uvicorn --hidden-import Crypto.Cipher.AES --hidden-import Crypto.Cipher._mode_cbc src/gdut_course_grabber/__main__.py
if ($LASTEXITCODE -ne 0) { throw 'Packaging failed' }
& .\dist\GDUTCourseAssistant.exe --self-test
if ($LASTEXITCODE -ne 0) { throw 'Offline self test failed' }
$zip = '.\dist\GDUT-Course-Assistant-v4.0.1-Windows-x64.zip'
Compress-Archive -LiteralPath '.\dist\GDUTCourseAssistant.exe','.\README.md','.\LICENSE','.\NOTICE.md','.\DISCLAIMER.md','.\PRIVACY.md','.\SECURITY.md','.\static\img\LUCIDE-LICENSE.txt','.\THIRD-PARTY.txt' -DestinationPath $zip -Force
$hash = (Get-FileHash -Algorithm SHA256 $zip).Hash.ToLowerInvariant()
"$hash  $(Split-Path -Leaf $zip)" | Set-Content -Encoding ascii '.\dist\SHA256SUMS.txt'
Write-Host "Built $zip"
