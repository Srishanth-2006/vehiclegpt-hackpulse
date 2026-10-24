# Opens a terminal session on the Raspberry Pi from this laptop.
# Usage (PowerShell):
#     .\2_connect_to_pi.ps1
#     .\2_connect_to_pi.ps1 -PiHost 192.168.43.25
param(
    [string]$PiHost = "pi5.local",
    [string]$User = "pi"
)

if (-not (Get-Command ssh -ErrorAction SilentlyContinue)) {
    Write-Host "ssh is not available. Windows 10/11: Settings > Apps > Optional features > add 'OpenSSH Client'." -ForegroundColor Red
    exit 1
}
Write-Host "Connecting to ${User}@${PiHost} ..."
Write-Host "First time: type 'yes' to the fingerprint question, then the Pi password."
Write-Host "To leave the Pi's terminal later, type: exit"
ssh "${User}@${PiHost}"
