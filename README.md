# CSCI 312 final — Encrypted file mirroring

MAIN accepts a token-authenticated HTTP upload into its watched directory. The
watcher encrypts the file with AES-256-GCM and wraps the AES key with MIRROR's
RSA-3072 public key. MIRROR decrypts the file, checks its SHA-256, saves it
atomically, and returns an HMAC-SHA256 acknowledgment tied to the transfer
nonce. MAIN verifies the acknowledgment, then records the file ID, hash, and
version in the Truffle-deployed FileRegistry contract on Ganache.

**Demo path:** client → MAIN upload → watcher → MIRROR → verified ACK → FileRegistry

The watcher skips unchanged hashes and keeps a checkpoint of pending versions
so a failed transfer can resume. FileRegistry stores the SHA-256 and version
for each file ID.

## Start on your laptop

Clone this repo or pull the latest changes. Use **Python 3.12 or newer** and the
tested **Node.js 20.20.2** for the local blockchain toolchain. From the repo in
PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
```

For the existing two-machine deployment, install the Python dependencies and
follow the [Azure resume guide](docs/AZURE.md). You can run the full demo on one
Windows machine with the steps below.

### Run the local demo

Open terminals in the repo. In each Python terminal, set:

```powershell
$python = '.\.venv\Scripts\python.exe'
$demoDir = "$env:LOCALAPPDATA\csci312-blockchain-final-demo"
```

1. **Ganache.** Start it in its own terminal.

   ```powershell
   npx.cmd ganache --server.host 127.0.0.1 --server.port 8545
   ```

   Keep it running. In another terminal, run
   `npx.cmd truffle migrate --network development` for a fresh Ganache
   instance. This compiles FileRegistry and generates the local deployment
   artifact. Rerun the migration after restarting this in-memory local chain.
2. **MIRROR.** Generate each key set once. If you already have the demo keys,
   reuse them and start with the serve command.

   ```powershell
   & $python -B -m mirror.receiver keygen --key-dir "$demoDir\keys"
   & $python -B -m mirror.receiver ack-keygen --key-dir "$demoDir\keys"
   & $python -B -m mirror.receiver serve --private-key "$demoDir\keys\mirror_private.pem" --ack-key "$demoDir\keys\ack_key.bin" --output-dir "$demoDir\mirror_files"
   ```
3. **Watcher.** Start it in its own terminal.

   ```powershell
   & $python -B -m main.watcher "$demoDir\main_files" --public-key "$demoDir\keys\mirror_public.pem" --ack-key "$demoDir\keys\ack_key.bin"
   ```
4. **MAIN upload.** Generate its token once, then leave the endpoint running.

   ```powershell
   & $python -B -m main.upload create-token --token-file "$demoDir\keys\upload_token.txt"
   & $python -B -m main.upload serve "$demoDir\main_files" --token-file "$demoDir\keys\upload_token.txt"
   ```

### Verify an upload

In a client terminal, set the same $python and $demoDir variables. Choose a
new filename. After uploading, wait for the watcher to print the mirrored
version before running the last two commands.

```powershell
$sample = "$demoDir\client-sample.txt"
$name = 'recording-local.txt'
'First upload' | Set-Content -LiteralPath $sample -Encoding ascii
$token = (Get-Content -Raw "$demoDir\keys\upload_token.txt").Trim()
curl.exe --fail-with-body --upload-file $sample -H "Authorization: Bearer $token" "http://127.0.0.1:8085/files/$name"
& $python -B -m shared.chain_client $name
(Get-FileHash "$demoDir\mirror_files\$name" -Algorithm SHA256).Hash.ToLowerInvariant()
```

A new file starts at version 1. Change the sample and repeat the upload under
the same name. Expect version 2 and matching hashes. A repeat of identical
bytes keeps the same version. To show recovery, stop MIRROR, upload a changed
version, check that the chain still shows the last confirmed version, then
restart MIRROR and watch the queued update finish.

## Submission checklist

The [12-slide presentation and full narration script](presentation/README.md)
are ready to open in PowerPoint on another computer. The deck includes the
observed Azure/desktop update results and version-two blockchain confirmation.

- Show a remote upload into MAIN, automatic mirroring, and matching hashes on
  MAIN, MIRROR, and Ganache. Capture at least one update and one failure or
  recovery example with the command and observed result.
- Include source, dependency manifests, the Solidity contract and migration,
  setup notes and architecture, and screenshots or logs.
- Submit the **15–20 minute narrated PowerPoint** and the **separate short
  video of real MAIN/MIRROR synchronization** listed in the supplied `19.pdf`,
  page 19.
- Upload the group submission in D2L and verify that it was received.

Keep RSA private keys, ACK keys, upload tokens, and generated state in the
local demo or VPS runtime directory.
