# 启动 ai_heartbeat 依赖的 OpenCode V2 server。
# 密码通过 OPENCODE_SERVER_PASSWORD 固定为 .env 里的 OPENCODE_PASSWORD，
# 否则每次启动 server 都会随机生成新密码，客户端会对不上。
$envFile = Join-Path $PSScriptRoot ".env"
if (Test-Path $envFile) {
    foreach ($line in Get-Content $envFile -Encoding utf8) {
        if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
            Set-Item -Path "Env:$($matches[1])" -Value $matches[2]
        }
    }
}
if (-not $env:OPENCODE_PASSWORD) {
    throw "OPENCODE_PASSWORD missing; copy .env.example to .env and fill it in."
}
$env:OPENCODE_SERVER_PASSWORD = $env:OPENCODE_PASSWORD
$port = if ($env:OPENCODE_PORT) { $env:OPENCODE_PORT } else { "4096" }
opencode serve --port $port --hostname 127.0.0.1