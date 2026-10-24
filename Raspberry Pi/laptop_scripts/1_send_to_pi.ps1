# Sends pi_bundle.zip from this laptop to the Raspberry Pi.
# Usage (PowerShell, from the "laptop_scripts" folder):
#     .\1_send_to_pi.ps1                       (uses pi5.local and user pi)
#     .\1_send_to_pi.ps1 -PiHost 192.168.43.25 (use the IP if pi5.local is not found)
param(
    [string]$PiHost = "pi5.local",
    [string]$User = "pi"
)

$zip = Join-Path $PSScriptRoot "..\pi_bundle.zip"
if (-not (Test-Path $zip)) {
    Write-Host "pi_bundle.zip was not found next to the laptop_scripts folder." -ForegroundColor Red
    exit 1
}
if (-not (Get-Command scp -ErrorAction SilentlyContinue)) {
    Write-Host "scp is not available. Windows 10/11: Settings > Apps > Optional features > add 'OpenSSH Client'." -ForegroundColor Red
    exit 1
}

Write-Host "Copying pi_bundle.zip to ${User}@${PiHost} ..."
Write-Host "(type 'yes' if asked about the fingerprint, then the Pi password)"
scp $zip "${User}@${PiHost}:~/pi_bundle.zip"
if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "Done. Next: run 2_connect_to_pi.ps1, then on the Pi:" -ForegroundColor Green
    Write-Host "    mkdir -p ~/vehicle && cd ~/vehicle && unzip -o ~/pi_bundle.zip && bash setup_on_pi.sh"
} else {
    Write-Host "Copy failed. Check: laptop and Pi on the same Wi-Fi, correct IP/host name, password." -ForegroundColor Red
}
