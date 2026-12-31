$ErrorActionPreference = "Stop"

function Read-Secret {
    param([Parameter(Mandatory = $true)][string]$Prompt)

    $secure = Read-Host $Prompt -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer)
    }
    finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer)
    }
}

$twilioSid = Read-Secret "Twilio Account SID"
$twilioToken = Read-Secret "Twilio Auth Token"
$twilioNumber = Read-Host "Twilio phone number (for example, +91XXXXXXXXXX)"
$openAiKey = Read-Secret "OpenAI API key"
$ngrokToken = Read-Secret "Ngrok authtoken"

$env:TWILIO_ACCOUNT_SID = $twilioSid
$env:TWILIO_AUTH_TOKEN = $twilioToken
$env:TWILIO_PHONE_NUMBER = $twilioNumber
$env:OPENAI_API_KEY = $openAiKey

& ngrok config add-authtoken $ngrokToken
if ($LASTEXITCODE -ne 0) {
    throw "Ngrok authtoken configuration failed."
}

$ngrokProcess = Start-Process -FilePath "ngrok" -ArgumentList "http 5000 --log=stdout" -PassThru

$publicUrl = $null
for ($attempt = 0; $attempt -lt 30; $attempt++) {
    Start-Sleep -Milliseconds 500
    try {
        $tunnels = Invoke-RestMethod "http://127.0.0.1:4040/api/tunnels"
        $publicUrl = ($tunnels.tunnels | Where-Object { $_.proto -eq "https" } | Select-Object -First 1).public_url
        if ($publicUrl) {
            break
        }
    }
    catch {}
}

if (-not $publicUrl) {
    Stop-Process -Id $ngrokProcess.Id -ErrorAction SilentlyContinue
    throw "Ngrok tunnel could not be started."
}

$env:PUBLIC_BASE_URL = $publicUrl

$connection = Get-NetTCPConnection -LocalPort 5000 -State Listen -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($connection) {
    Stop-Process -Id $connection.OwningProcess -Force
}

$python = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
$appProcess = Start-Process -FilePath $python -ArgumentList "app.py" -WorkingDirectory $PSScriptRoot -PassThru

for ($attempt = 0; $attempt -lt 20; $attempt++) {
    Start-Sleep -Milliseconds 500
    try {
        Invoke-RestMethod "$publicUrl/api/health" -TimeoutSec 2 | Out-Null
        break
    }
    catch {}
}

Write-Host ""
Write-Host "Public URL: $publicUrl"
Write-Host "Twilio inbound webhook: $publicUrl/voice/inbound"
Write-Host "Twilio outbound status webhook: $publicUrl/voice/status"
Write-Host "Open dashboard: $publicUrl"
Write-Host ""
Write-Host "In Twilio, set the inbound Voice webhook to:"
Write-Host "$publicUrl/voice/inbound"
Write-Host "Method: POST"
