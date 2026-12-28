# Encrypted File Mirroring

This Python prototype mirrors a file between two machines and records a version only after the receiver confirms the transfer. A local Ethereum development chain stores file identifiers, digests and version numbers. File contents stay off the chain.

## Follow one update

1. [MAIN](main/upload.py) accepts an authenticated upload. The [watcher](main/watcher.py) checks the content digest, skips unchanged files and tracks pending work for retries.
2. The [sender](main/sender.py) encrypts the file with AES-256-GCM and wraps its file key with the receiver’s RSA public key.
3. [MIRROR](mirror/receiver.py) verifies the decrypted file’s SHA-256 digest, saves the file atomically and sends an authenticated acknowledgment tied to the transfer.
4. MAIN verifies the acknowledgment before recording the version and digest in [FileRegistry](contracts/FileRegistry.sol).

## What the demonstration established

We uploaded two versions under the same name. The receiver accepted both updates, and the second digest matched across MAIN, MIRROR and the registry. This was a manual demonstration on a development chain.

## Repeatable checks to add

- Upload identical content twice and confirm that the version stays unchanged.
- Interrupt the receiver, restore it and verify that the pending version finishes once.
- Compare the final digests at both endpoints and in the registry after a restart.

## Start on your laptop

Clone this repo or pull the latest changes. Use **Python 3.12 or newer** and the
tested **Node.js 20.20.2** for the local blockchain toolchain. From the repo in
PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
```

The [Azure deployment guide](docs/AZURE.md) describes the original two-machine setup and uses its existing paths. You can run the full demo on one
Windows machine with the steps below.

### Run the local demo

Open terminals in the repo. If you already have demo keys, use the folder that contains your existing `keys` directory for `$demoDir`. For a new demo, use the following settings in each Python terminal.

```powershell
$python = '.\.venv\Scripts\python.exe'
$demoDir = "$env:LOCALAPPDATA\Encrypted-File-Mirroring-demo"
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

## Deployment notes

Keep private keys, acknowledgment keys, upload tokens and runtime state outside the repository. The local demo uses a development chain. The [walkthrough](presentation/README.md) documents the observed two-version transfer and verification.
