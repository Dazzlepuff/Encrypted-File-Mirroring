# Resume the Azure demo

The existing **csci312-lamp** VM runs MAIN's upload endpoint, the watcher, and
Ganache. Your Windows laptop runs MIRROR and the upload client. The SSH tunnel
connects the app's loopback ports:

| From | To | Used for |
| --- | --- | --- |
| Laptop :18085 | VPS :8085 | HTTP upload to MAIN |
| VPS :5050 | Laptop :5050 | Encrypted transfer to MIRROR |
| VPS :8545 | VPS :8545 | Local Ganache RPC |

## Move to your home laptop

1. Clone or pull the repo and set up Python as in the [README](../README.md).
   Copy the existing demo's **mirror_private.pem**, **ack_key.bin**, and
   **azure_upload_token.txt** securely into the laptop's local demo keys
   folder at %LOCALAPPDATA%\csci312-blockchain-final-demo\keys. Use your
   authorized Azure SSH key on the laptop as well. Use the RSA private key
   only on the machine running MIRROR. Keep the old tunnel closed
   before opening a new one. If the old tunnel was started in the background,
   identify its SSH process from the port 18085 listener on the old machine.
2. Start the VM if needed. Use its current public IP from Azure Portal. In
   PowerShell, set the SSH target and key path:

   ```powershell
   $vps = 'your-ssh-user@your-vm-public-ip'
   $sshKey = 'C:\path\to\your-azure-ssh-key.pem'
   ssh -i $sshKey $vps '~/csci312-blockchain-final-azure/start-azure.sh'
   ```

   The launcher on this VPS starts Ganache with its saved database, deploys
   FileRegistry when needed, and starts the upload service and watcher.
3. In a repo terminal, start MIRROR with the transferred demo keys:

   ```powershell
   $demoDir = "$env:LOCALAPPDATA\csci312-blockchain-final-demo"
   .\.venv\Scripts\python.exe -B -m mirror.receiver serve --private-key "$demoDir\keys\mirror_private.pem" --ack-key "$demoDir\keys\ack_key.bin" --output-dir "$demoDir\mirror_files"
   ```
4. In the PowerShell window with the SSH variables set, open the tunnel and
   leave it running:

   ```powershell
   ssh -i $sshKey -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -L 127.0.0.1:18085:127.0.0.1:8085 -R 127.0.0.1:5050:127.0.0.1:5050 $vps
   ```

## Upload and capture evidence

In a separate terminal, use a new remote filename for each fresh rehearsal.
The same name updates that file when you upload changed contents.

```powershell
$demoDir = "$env:LOCALAPPDATA\csci312-blockchain-final-demo"
$token = (Get-Content -Raw "$demoDir\keys\azure_upload_token.txt").Trim()
$sample = "$demoDir\client-sample.txt"
'Azure demo upload' | Set-Content -LiteralPath $sample -Encoding ascii
curl.exe --fail-with-body --upload-file $sample -H "Authorization: Bearer $token" 'http://127.0.0.1:18085/files/azure-rehearsal.txt'
```

After MIRROR logs a save, compare its SHA-256 to the VPS readback. Run these
from a terminal with the same SSH variables set.

```powershell
$demoDir = "$env:LOCALAPPDATA\csci312-blockchain-final-demo"
Get-FileHash "$demoDir\mirror_files\azure-rehearsal.txt" -Algorithm SHA256
ssh -i $sshKey $vps 'cd ~/csci312-blockchain-final-azure && .venv/bin/python -B -m shared.chain_client azure-rehearsal.txt'
ssh -i $sshKey $vps 'tail -n 12 ~/.local/share/csci312-blockchain-final/logs/watcher.log'
```

The deployed smoke test verified two versions of one uploaded file. It also
verified that the local source and MIRROR hashes for `recording-demo.txt`
matched its Azure FileRegistry entry at version 1.

If SSH times out, check the VM status, public IP, and Azure's TCP 22 rule for
your current client IP. If the reverse tunnel cannot bind port 5050 on the VPS,
close the earlier tunnel and retry. An HTTP `accepted` response confirms MAIN
saved the upload. Use MIRROR and the chain readback for the completed transfer.
