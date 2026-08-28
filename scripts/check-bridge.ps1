$ErrorActionPreference = 'Stop'
$health = Invoke-RestMethod 'http://127.0.0.1:39281/health'
$health | ConvertTo-Json
