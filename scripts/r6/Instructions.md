# ZunoOS 1.3.19 R6 · Offline enrollment

Use this kit on the owner's signing Mac only. It creates a new Managed Alpha identity for x86-64 and ARM64. It does not authorize an upgrade from R5, change R5 or release any images. Never use the old enrollment or backup passphrases here.

## 1. Prepare

Keep the Mac disconnected from all networks throughout enrollment and backup checks. Quit Codex and sync tools, disable Wi-Fi and unplug Ethernet and tethered connections. Keep the Mac on power. Use local Terminal. Never put passwords in commands or paste them into chat. Check the Mac's date and time before starting.

Connect the four recorded physical drives directly or through a reliable powered hub. The kit checks the volume identities and requires new output paths. ZUNOEVID is not needed. Leave the November backup untouched.

| Drive | New file or folder | Purpose |
| --- | --- | --- |
| Seagate | ZunoOS-1.3.19-R6-master.dmg | Primary signing vault |
| Lacie 4TB | ZunoOS-1.3.19-R6-A.dmg | Backup A |
| Lacie 5TB | ZunoOS-1.3.19-R6-B.dmg | Backup B |
| Macintosh HD2 | ZunoOS/managed-alpha-1319-r6-public | Public enrollment and three sets of signed readback receipts |

Each disk image uses macOS AES-256 encryption with a distinct password. Each includes all six individually encrypted private keys, issuer databases, profiles, public certificates, revocation lists and enrollment proofs. There is no separate recovery disk image to find. You still need the six key passwords and the password of the image you open. Store independent offline records of the passwords separately from the drives.

## 2. Verify and create

Before executing any script, use the separately supplied SHA-256 of SHA256SUMS from the handoff. Stop on any mismatch. In Terminal run

```sh
cd '/Volumes/Macintosh HD2/ZunoOS/releases/Managed-Alpha-1.3.19-R6-Offline-Enrollment' &&
/usr/bin/shasum -a 256 SHA256SUMS
```

Compare the output to the handoff. If identical, run

```sh
/usr/bin/shasum -a 256 -c SHA256SUMS &&
sh run.sh preflight &&
sh run.sh create
```

Check the request SHA-256 against the handoff. Type `ENROLL-R6` at the prompt. The nine new passwords are entered twice at hidden prompts. Use long, independent, randomly generated values of at least 16 printable characters and at most 240 UTF-8 bytes, without surrounding spaces.

| Order | Password |
| --- | --- |
| 1 | Update CA |
| 2 | Update leaf |
| 3 | Rescue CA |
| 4 | Rescue leaf |
| 5 | Bootstrap CA |
| 6 | Bootstrap leaf |
| 7 | Seagate master image |
| 8 | Backup A image on LaCie 4 TB |
| 9 | Backup B image on LaCie 5 TB |

Wait for all three read-only checks and the final enrollment manifest SHA-256. Record the digest separately on paper. All three mounted images should have detached. Confirm this in Finder. The program writes only the public certificates, revocation lists, enrollment manifest, proofs and signed receipts to the new public folder. Keep the kit and that export together on HD2.

## 3. Check each backup separately

Remain offline. Confirm all three disk images are detached. Safely eject the original Seagate and both LaCie drives in Finder. Disconnect them. Leave HD2 attached. Reconnect only the LaCie 4 TB backup drive alongside HD2. From the same kit directory run

```sh
sh run.sh A
```

Type `CHECK-R6-A`, enter the **new enrollment manifest** digest you recorded, then passwords 1–6 and the A image password. Wait for the independent read-only confirmation. Eject and disconnect LaCie 4 TB. Connect only LaCie 5 TB alongside HD2. Run

```sh
sh run.sh B
```

Type `CHECK-R6-B`, enter the same manifest digest, then passwords 1–6 and the B image password. Record both outcomes. Confirm the second check finished and the image detached. Store the original and two backups separately. Keep one backup in another secure location.

Before reconnecting to a network, eject and disconnect all three private drives. Only HD2 with its public export should return to Codex. Share only the new manifest SHA-256 and whether A and B passed. Do not send a disk image, key, password or screenshot of sensitive material.

## If interrupted

Do not replace, delete or rename existing key material. If the master finished, its images are detached and the public export does not exist, reconnect the four recorded drives offline. Verify the kit digest again. Run `sh run.sh resume` and confirm `RESUME-R6`. Use the same passwords for existing images and keys. Resume verifies existing copies and creates only missing backups. A partial or inconsistent image stops the workflow. If an image is incomplete, a mount remains attached or the public export already exists, stop and report only the non-secret error message.

## Scope

A successful run prepares enrollment. Both production backup checks still require the owner to disconnect and reconnect the physical drives as described. Public verification, building fresh R6 media, signing, A/B and rescue validation remain separate. The original R5 package stays available under its previous trust policy. Physical ARM64 testing remains pending.
