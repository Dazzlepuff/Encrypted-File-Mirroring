// Spoken narration only. Each entry becomes the full PowerPoint notes for one slide.
module.exports = [
`Hello, my name is Owen Chilson. This is our CSCI 312 final project, encrypted file mirroring. The project team is Owen Chilson and Artyom Megega. Artyom contributed significantly to the project, and I am presenting our implementation and results.

Our goal was to transfer a file securely from a main server to a mirror, keep that mirror updated automatically, and record the confirmed file version using a blockchain application.

For our deployment, the main server runs on an Azure virtual machine. The mirror runs on my Windows desktop. When a file is uploaded to the main server, a Python watcher detects the change and sends an encrypted snapshot to the mirror. The mirror decrypts and verifies the file, saves it, and returns an authenticated acknowledgment. The main server then records the file hash and version in a smart contract running on Ganache.

The project combines several ideas from distributed systems: remote communication, event detection, cryptographic verification, coordination between machines, and recovery after a failed transfer. Each stage produces evidence that the next stage can check.

I will begin with the requirements and architecture, explain the transfer process, and finish with our actual results and the limits of the current implementation.`,

`The blockchain project has five requirements, each worth two points. We used those requirements to organize both the implementation and the evidence we collected.

The first requirement is a main server that allows a remote connection. Our Azure virtual machine provides that server. A client on my desktop uploads a file to its authenticated upload service through an SSH tunnel.

The second requirement is to install and configure Truffle and Ganache. Truffle compiles and deploys our Solidity contract. Ganache runs the development blockchain that receives the application's transactions.

The third requirement is an encrypted file transfer using RSA, integrated with the blockchain. Our implementation uses RSA to protect a randomly generated AES key. AES encrypts the file itself. After the receiver confirms the transfer, the sender records the confirmed hash and version through the contract.

The fourth requirement is a recorded PowerPoint presentation lasting fifteen to twenty minutes and explaining the implementation methods. The fifth is the working demonstration, complete source code, and documentation describing how to build the mirror.

We interpret successful mirroring as an observable change reaching the second machine automatically. We then compare the source, mirror, and blockchain hashes. This connects the grading requirements to behavior we can actually demonstrate.`,

`This diagram shows how the two machines communicate. The Windows desktop is on the left. It runs both the upload client and the mirror receiver. The Azure virtual machine is on the right. It runs the main upload service, the watcher, and Ganache.

The upper arrow points from the desktop toward Azure. This is the initial remote upload. The client sends file bytes to MAIN, and MAIN saves them into its watched directory. At this stage, the upload response confirms that MAIN accepted the file.

The lower arrow points back from Azure toward the desktop. This is the encrypted snapshot sent by the watcher to MIRROR. The receiver decrypts the snapshot, verifies the contents, and saves the mirrored copy. It then sends an authenticated acknowledgment back to MAIN over the transfer connection.

The final downward arrow leads to Ganache and FileRegistry. MAIN submits the blockchain transaction after checking that acknowledgment. The registry stores the file identifier, hash, and version, while the actual file contents remain in the normal directories on the two machines.

This ordering is central to the design. Receiving an upload, saving the mirror, and confirming the blockchain transaction are separate stages. The application coordinates those stages and checks the outcome of each one. Ganache supplies the local development blockchain; it is running on the Azure virtual machine.`,

`The deployment has four main preparation stages. First, we install the dependencies. The Python application uses cryptography for encryption, Watchdog for file events, and Web3 for communication with the blockchain. The Node dependencies provide Truffle and Ganache. Dependency manifests document the packages used by the project.

Second, we start Ganache and run the Truffle migration. That migration deploys FileRegistry and produces an artifact containing the contract interface and deployment address. The Python chain client reads this artifact and checks that a contract exists at the expected address. If an in-memory Ganache instance is replaced, the contract needs to be deployed to that new instance.

Third, we prepare the keys and receiver. MIRROR keeps its RSA private key, while MAIN receives the matching public key. Both machines share an acknowledgment key. The upload service uses a separate bearer token. Those credentials are kept outside the watched directory.

Fourth, we connect the machines and start the services. Desktop port eighteen thousand eighty-five forwards to the upload service on the virtual machine at port eighty eighty-five. A reverse tunnel makes the desktop receiver available to MAIN through port fifty fifty. Ganache stays on the virtual machine's loopback interface at port eighty-five forty-five.

The existing Azure startup script launches the server services. On the desktop, the receiver and SSH tunnel remain running during the demonstration.`,

`An automatic transfer begins with a remote upload. The upload service checks the bearer token, validates the filename, checks the declared size, and reads the request body. It writes the file through a temporary file and atomically replaces the destination.

An atomic replacement means the destination switches to the completed upload in one file operation. This helps prevent the watcher from treating a partially received upload as the final version.

Watchdog observes file creation, modification, and move events in MAIN's directory. The watcher applies a debounce interval of about six tenths of a second. This gives closely spaced events time to settle before it reads the file. It also checks the file's properties before and after reading. If the file changed during the read, the watcher schedules another attempt.

The stable snapshot is hashed with SHA two fifty-six. The watcher compares that digest with the current blockchain record. If the digest is unchanged and the file already has a confirmed version, it skips another transfer. If the digest differs, it selects the next version.

Before sending, the watcher stores that version and its exact snapshot bytes in SQLite. This is the pending checkpoint. A retry can then use the same bytes and version even if the source changes again. After completion, the watcher checks the source for further changes.`,

`The encryption stage uses a hybrid design. AES protects the file contents, and RSA protects the AES key that the receiver needs to decrypt them.

For each newly encrypted snapshot, MAIN generates a random two-hundred-and-fifty-six-bit AES key and a twelve-byte nonce. It uses AES in GCM mode, which produces ciphertext and authentication information. During decryption, the receiver checks that authentication information before accepting the contents.

The file metadata is included as associated data. This covers the filename, file identifier, version, and expected digest. Associated data is authenticated by GCM, even though it is not encrypted by that operation. If those values are changed in transit, the receiver's authentication check fails.

MAIN then encrypts the AES key using MIRROR's three-thousand-and-seventy-two-bit RSA public key. It uses OAEP padding with SHA two fifty-six. MIRROR uses the corresponding private key to recover the AES key and then decrypt the file.

The transmitted message contains the metadata, encrypted AES key, nonce, and encrypted file contents, including the GCM authentication tag. The SSH tunnel also protects the deployed transport connection.

These mechanisms have different responsibilities. RSA allows MAIN to encrypt a key for MIRROR, but possession of the public key does not identify a sender. SSH controls access to the deployed path, the bearer token controls uploads, and the shared acknowledgment key authenticates MIRROR's response to MAIN.`,

`On the receiving side, MIRROR follows four stages: decrypt, verify, save, and acknowledge. Their order ensures that MAIN gets a success response only after the receiver has processed the file.

First, MIRROR reads the framed message and checks its field sizes. It unwraps the AES key with its RSA private key, then decrypts the ciphertext using the supplied nonce and authenticated metadata. A failed GCM check causes the transfer to be rejected.

Second, MIRROR independently calculates the SHA two fifty-six digest of the decrypted plaintext. It compares that result with the expected digest from MAIN. It also checks the version against versions already seen by the current receiver process. An older version, or conflicting contents for the same version, is rejected.

Third, MIRROR saves the verified bytes through an atomic replacement. The mirrored file is therefore updated before success is acknowledged.

Fourth, MIRROR returns an acknowledgment containing the file identifier, version, digest, and transfer nonce. It protects those fields with HMAC using SHA two fifty-six and the shared acknowledgment key.

MAIN checks the acknowledgment fields and authenticates the HMAC. Binding the response to the transfer nonce prevents an unrelated response from being mistaken for confirmation of this transfer. Only after this check does MAIN proceed to the blockchain write. This is why the upload response and the completed transfer represent different milestones.`,

`FileRegistry is the Solidity contract used by the project. It maintains a mapping from a thirty-two-byte file identifier to a record containing a digest and version number.

The application derives the file identifier by hashing the filename. It derives the digest by hashing the file contents. This gives us a stable lookup key for a filename and a separate value that changes when its contents change.

The account that deploys the contract becomes its owner. Only the owner can call the record function. A successful call increments the stored version and emits an Updated event. The mapping exposes the latest record, while the transactions and emitted events provide a history of contract updates.

The Python chain client connects to Ganache and loads the Truffle deployment artifact. It checks the proposed version against the current chain state. Once MAIN has verified MIRROR's acknowledgment, the client submits the record transaction, waits for its receipt, and reads the record back. That readback confirms the expected digest and version.

The contract relies on the authorized application to verify the file transfer. It does not decrypt the file or check the acknowledgment itself. Its record captures what the application confirmed at that point in time. It also does not continuously inspect the mirrored directory afterward.

Ganache gives us a development environment with an unlocked owner account. This makes the integration practical for demonstrating the complete workflow.`,

`The pending checkpoint is especially useful when communication fails. Consider a file whose confirmed record is version one. When its contents change, the watcher creates a pending version two and stores the exact snapshot bytes in SQLite.

If MIRROR is temporarily offline, the sender cannot complete the transfer. The watcher keeps that pending row and schedules another attempt. The blockchain remains at the last confirmed version because MAIN has not received a valid acknowledgment for the new snapshot.

When MIRROR becomes available again, MAIN retries the saved snapshot. MIRROR decrypts it, verifies it, saves it, and returns the acknowledgment. MAIN can then confirm the new blockchain record and remove the pending row. It rechecks the source afterward, so an additional change can become another transfer.

Another recovery case occurs when the blockchain write completed, but MAIN stopped before deleting its pending row. On restart, the watcher compares that pending work with the chain. If the version and digest already match, it can recognize the completed record and clear the local pending entry.

This design supports retries, but the mirrored file and blockchain are still separate resources. MIRROR may have saved a new file while its blockchain update is waiting to finish. The recovery logic handles that gap through saved state and readback. This slide describes the implemented recovery path; our recorded test results on the next slide demonstrate normal updates.`,

`Here are the results of our actual two-machine test on November twenty-fourth, twenty twenty-six. We used the file named on the slide so we could follow the same file through the upload service, receiver, and contract readback.

The first upload contained thirty bytes. MAIN accepted the upload, and MIRROR reported that it saved version one automatically. We compared the desktop source and mirrored file hashes, and they matched.

Next, we changed the contents and uploaded again under the same filename. The new upload contained forty-nine bytes. MIRROR was still running and reported that it saved version two. This demonstrates that the receiver updated the file after a change without being restarted between uploads.

We then checked version two across the whole workflow. On Azure, the SHA two fifty-six command calculated the hash of MAIN's saved file. The Python chain client read FileRegistry and reported version two with the same digest. The desktop source and mirrored copy were also independently hashed and matched that value.

The full version-two digest appears in the dark panel. The important comparison is that all the values agree. MAIN's saved bytes, MIRROR's saved bytes, and the blockchain record refer to the same contents.

Together, these observations demonstrate remote upload, automatic mirroring, a subsequent update, and a confirmed blockchain record. The slide summarizes actual terminal output. The separate demonstration video shows the running workflow and the commands used to verify it.`,

`The current implementation has a defined scope. It mirrors eligible files directly inside one watched directory, with a maximum size of sixteen mebibytes. It uses a restricted filename format and filters temporary-file suffixes.

The system handles file creation and updates, but it does not recursively mirror subdirectories or propagate deletions. A rename can therefore create a newly named mirrored file while leaving the old one in place. Defining deletion and rename behavior would be useful future work.

Another limitation is MIRROR's version tracking. It stores the latest received versions in memory during the running process. That dictionary resets when the receiver restarts. Persisting the receiver's version history would strengthen checks against stale transfers across restarts.

The blockchain records a confirmed hash at the time of the transfer. A later manual change or deletion on MIRROR would need another mechanism to detect it. Periodic reconciliation could compare the actual mirrored files with the expected records.

We also identified automated integration testing as an improvement. The current repository has no implemented test suite in its test directory, so the demonstration provides manual evidence for the observed workflow. Repeatable tests would help check updates, retries, and invalid messages after code changes.

Finally, Ganache is a development blockchain. Moving beyond this prototype would require reviewing account management, deployment, and operational reliability for the intended environment.`,

`To conclude, our project connects a remote file change to a verified mirrored copy and a confirmed blockchain record.

The first part is automation. MAIN accepts the remote upload, and the watcher identifies a stable snapshot. It compares the hash with the existing record and queues a new version when the contents change.

The second part is protection and verification. AES encrypts the file contents, RSA protects the AES key, and MIRROR verifies the decrypted bytes before saving. Its authenticated acknowledgment tells MAIN which version and digest it accepted.

The third part is recording. After validating that response, MAIN submits the confirmed metadata to FileRegistry on Ganache and checks the resulting record.

Our actual test showed two uploads under the same filename, automatic receipt of versions one and two, and a matching version-two hash across MAIN, MIRROR, and the contract. This gives us evidence for the complete path from upload to blockchain confirmation.

The project also helped us see why each stage needs its own success condition. An accepted upload, a saved mirror, and a confirmed transaction describe different points in a distributed workflow. Explicit checks and pending state make those points easier to coordinate.

The project team is Owen Chilson and Artyom Megega. Artyom contributed significantly to the project, and this presentation represents our group work. Thank you for watching.`
];
