# Rebuild everything: data -> MongoDB -> model -> simulation -> report files. About 3 minutes.
$ErrorActionPreference = "Stop"; Set-Location $PSScriptRoot; $py = ".venv\Scripts\python.exe"
function Step($f) { & $py $f; if ($LASTEXITCODE) { throw "$f failed" } }
"src\fetch.py","src\features.py","src\train.py","src\simulate.py","src\bias_check.py","src\export_bi.py","scripts\build_powerbi.py" | ForEach-Object { Step $_ }
$mongo = & "$PSScriptRoot\src\run_mongo.ps1"
try { Step "src\load_mongo.py" } finally { Stop-Process -Id $mongo }
& $py -m pytest -q tests
