# Start a private MongoDB for this project only (port 27027). Stop it with: Stop-Process -Id <printed id>
$root = Split-Path $PSScriptRoot; New-Item -ItemType Directory -Force "$root\data\mongo" | Out-Null
$p = Start-Process "C:\Program Files\MongoDB\Server\8.2\bin\mongod.exe" -ArgumentList "--dbpath `"$root\data\mongo`" --port 27027 --bind_ip 127.0.0.1 --wiredTigerCacheSizeGB 0.25" -WindowStyle Hidden -PassThru
$p.Id
