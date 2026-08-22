# Vault Quantum

A local, password-protected encrypted media vault. Runs as a small Flask web app on `127.0.0.1` — upload photos and videos through the browser, and they're encrypted at rest with AES-256-GCM before ever touching disk.

## Why

Cloud photo/video storage means trusting a third party with your files. This keeps everything local: nothing leaves your machine, nothing is stored in plaintext, and the encryption key only exists in memory for as long as the app is running.

## How it works

- On startup, you're prompted for a vault password (never stored).
- A 256-bit key is derived from that password using **scrypt** (with a random salt saved to `vault.salt` on first run).
- Uploaded files are encrypted in-memory with **AES-256-GCM** (a fresh random nonce per file) and saved to `encrypted_vault/` as `<original_filename>.enc`.
- The web UI decrypts files on the fly to display thumbnails/previews or to let you export a file back to plaintext — decrypted bytes are never written to disk, only streamed in the response.
- If you restart the app with the wrong password, decryption of existing files will fail (AES-GCM's built-in integrity check catches this) rather than silently returning garbage.

## Requirements

- Python 3.9+
- Dependencies:
  ```
  flask
  pillow
  cryptography
  ```

## Setup

```bash
git clone <your-repo-url>
cd vault-quantum
pip install -r requirements.txt
python vault_quantum.py
```

You'll be prompted for a vault password in the terminal, then the app starts at `http://127.0.0.1:5000`.

**First run:** whatever password you enter becomes the vault password going forward — remember it, there's no recovery.

## Usage

1. Open `http://127.0.0.1:5000` in your browser.
2. Use the "Add to Vault" form to upload an image or video — it's encrypted immediately.
3. Thumbnails render for images; videos get an inline player. Other file types show a "View File" link.
4. Click **Export** on any item to download the decrypted original.

## Security notes

- **Local use only.** The app binds to Flask's default (`127.0.0.1:5000`), meaning only your own machine can reach it. Don't change this to `0.0.0.0` without adding authentication — there is currently no login/session system beyond the vault password gating decryption.
- **Filename sanitization:** uploaded filenames are passed through `werkzeug.utils.secure_filename()` before being used for storage, preventing path traversal via crafted filenames. Note this strips most non-ASCII characters, so filenames with accents or non-Latin scripts will be simplified.
- **No password recovery.** Losing the password means losing access to everything in `encrypted_vault/`. Back up `vault.salt` alongside the vault if you care about recovering it later (though the password itself is never stored anywhere).
- **`vault.salt` and `encrypted_vault/` should be gitignored** — see below.

## .gitignore

Make sure these never get committed:
```
vault.salt
encrypted_vault/
__pycache__/
*.pyc
```

## License

MIT
