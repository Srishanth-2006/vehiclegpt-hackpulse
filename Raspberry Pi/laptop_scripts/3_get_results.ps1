# Copies the result file from the Raspberry Pi back to this laptop.
# Usage (PowerShell):
#     .\3_get_results.ps1
#     .\3_get_results.ps1 -PiHost 192.168.43.25
param(
    [string]$PiHost = "pi5.local",
    [string]$User = "pi"
)

$dest = Join-Path $PSScriptRoot ".."
Write-Host "Fetching pi_results.zip from ${User}@${PiHost} ..."
scp "${User}@${PiHost}:~/vehicle/pi_results.zip" $dest
if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "Saved: $(Resolve-Path (Join-Path $dest 'pi_results.zip'))" -ForegroundColor Green
    Write-Host "Send that file back to Claude."
} else {
    Write-Host "Could not fetch it. Did run_pi_tests.sh finish? On the Pi: ls ~/vehicle/pi_results.zip" -ForegroundColor Red
}
