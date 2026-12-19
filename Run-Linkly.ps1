$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Invoke-LinklyDocker {
    & docker @args
    if ($LASTEXITCODE -ne 0) {throw "Docker command failed"}
}
if (!(Test-Path .env)) {
    python -c "import secrets; print('JWT_SECRET_KEY='+secrets.token_hex(32),'POSTGRES_PASSWORD='+secrets.token_hex(24),sep=chr(10),file=open('.env','x'))"
    if ($LASTEXITCODE -ne 0) {throw "Could not generate configuration"}
}
Invoke-LinklyDocker compose -p linkly up --build --wait
Invoke-LinklyDocker compose -p linkly exec -T db pg_isready -U postgres -d linkly
Invoke-LinklyDocker compose -p linkly exec -T redis redis-cli ping
$env:LINKLY_BASE_URL = "http://127.0.0.1:8000"
$chrome = "$env:ProgramFiles\Google\Chrome\Application\chrome.exe"
if (Test-Path $chrome) { $env:TEST_CHROMIUM = $chrome }
python e2e/browser.py
if ($LASTEXITCODE -ne 0) {throw "Browser tests failed"}
Invoke-LinklyDocker compose -p linkly exec -T redis redis-cli INFO commandstats
Write-Host "Dashboard ready at http://127.0.0.1:8000/dashboard"
