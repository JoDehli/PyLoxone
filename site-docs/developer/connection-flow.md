# Loxone Miniserver – Connection Flow (Connect)

Source: [Communicating with the Miniserver](https://www.loxone.com/wp-content/uploads/datasheets/CommunicatingWithMiniserver.pdf) (Loxone) and `pyloxone_api` (`src/pyloxone_api/connection.py` im Paket-Repo).

## Quick overview

1. **HTTP bootstrap (`open()`)**: check reachability, fetch the public key, RSA-encrypt the AES session key. No credentials and no structure file over HTTP.
2. **Structure load (`open()`)**: a short WebSocket session logs in and loads `data/LoxAPP3.json` over the WebSocket, then closes.
3. **WebSocket authentication (`start_listening()` / `_websocket_event()`)**: open the WebSocket, key exchange → `getkey2` → token auth or token acquisition → enable updates.
4. **Operation**: receive loop, keepalive (30 s), token refresh, encrypted/secured commands.
5. **Supervision (`run()`)**: reconnect/backoff, escalation on auth errors.

## Phase 0 – Preparation (constructor)

- Parse host/port/scheme, normalize the URL.
- Generate the AES-256-CBC key (`_aes_key`, 32 bytes) and IV (`_iv`, 16 bytes) per instance.
- Take over an existing token cache if present.
- Create the message queue, salt state and visual-hash state.

## Phase 1 – HTTP bootstrap (`open()`)

With bounded exponential backoff (`_get_with_retry`, 5 attempts):

1. `GET /jdev/cfg/apiKey` → version, SNR, `local`.
   - If `local == false`, adjust the URL via Cloud-DNS redirect (`_apply_url`).
2. `GET /jdev/sys/getPublicKey` → certificate → RSA public key. The key is checked against the pin `public_key_pin` (`sha256:` + SHA-256 of the DER-encoded key): the first key seen is pinned (trust on first use) and saved with the token; a different key later raises `LoxonePublicKeyMismatchError`.
3. Build the session key: encrypt the payload `"{aes_key_hex}:{iv_hex}"` with RSA PKCS#1 v1.5, Base64 → `_session_key`.
4. Generate the salt (`_generate_salt`).

The Integration calls `open(session, connect_websocket=False)` (`coordinator.py`). `open()` then continues with Phase 2a and stops before the listening WebSocket.

## Phase 2a – Structure load over WebSocket (`_load_structure_via_session()`)

- A short WebSocket session runs the normal login (Phase 3) in bootstrap mode.
- After login, `data/LoxAPP3.json` is requested over the WebSocket (`STRUCTURE_FILE_TIMEOUT`, 60 s) and parsed into `structure_file`. The file is not fetched over HTTP, and login data is not sent in plain text.
- **Structure file cache (#591)**: before the download, pyloxone-api asks for `jdev/sps/LoxAPPversion3` and reuses the last structure file if it equals `lastModified`. Reconnects use the copy in memory; for restarts and reloads the integration keeps the file in `.storage/loxone.structure.<entry_id>` (`structure_cache.py`). The file is downloaded and saved again if there is no usable copy or version reply (10 s), after a firmware update, or if the copy belongs to another Miniserver (serial number). It is deleted when the config entry is removed.
- The session is closed without reporting "connected". The file is marked fresh (`_structure_fresh`), so the next listening session skips the download.
- A rejected stored token ends the first session with `LoxoneTokenError` after the token is dropped; one more session then logs in with the password.

## Phase 2b – Open listening WebSocket

- `start_listening()` opens the WebSocket right before its key exchange. The Miniserver closes a WebSocket that is not authenticated within a few seconds (JoDehli/PyLoxone#527).
- URL `ws(s)://{host}/ws/rfc6455` (`build_loxone_url`), subprotocol `remotecontrol`.
- `ping_interval=None` (the Loxone keepalive is the liveness channel).

## Phase 3 – Authentication

1. Immediately after connect: `jdev/sys/keyexchange/{session_key}`.
2. Response `keyexchange` → sends `jdev/sys/getkey2/{encoded_username}`.
3. From the response: `key`, `salt`, `hashAlg`.

Branching:

- **Token still valid** (> 100 s remaining lifetime): hash over the token → `authwithtoken/{token_hash}/{user}`.
- **Token missing/expired**: password hash → `jdev/sys/gettoken/{hash}/...` (or `getjwt` from FW 10.2). The response provides `token`, `validUntil`, `key`.
- **Two-step verification (TOTP)**: from firmware 17.3.11.18 `getjwt` carries `?method=totp`, and `&otp={hash}` once the user has a code, where `hash` is `HMAC-SHA256(getkey2 key, digits of the code)` (lowercase hex, a fresh key per request). Without a code a 2FA user gets LL code `460` (`{"otp": {"methods": ["totp"], "length": 6}}`) and the Miniserver closes the socket; `code_required` and the other two-step codes `461` to `473` raise `LoxoneTwoStepError`, a `LoxoneUnauthorisedError` that `run()` does not retry. Without `?method=` the Miniserver answers `468`. The token that comes back is valid for about 90 days; `authwithtoken`, `checktoken` and `refreshjwt` need no code.
- **Integration, two-step**: the user step and every reauth log in once in the flow itself (bootstrap only), store the token and keep no password in the options. A login error stays on the form. An entry that meets `LoxoneTwoStepError` during setup raises `ConfigEntryAuthFailed`, which opens the reauth flow. If that login raises `LoxoneTwoStepError` with `otp_required`, a second step asks for the code and logs in again with `otp=`. The password is held only by the running flow, and the code is never stored. A failed login leaves the entry unchanged.
- **Integration**: the password is only used for this login. The token store saves the token and removes the password from the config entry in the same update. Without token and password, setup raises `ConfigEntryAuthFailed` (reauth). With a token and no password, the library runs on the token alone (`authwithtoken`, empty password allowed). If the token is rejected, a token request without password is refused locally and the entry is reloaded into reauth.

Completion: `_authenticated_event.set()`, token-change callback, `jdev/sps/enablebinstatusupdate`.

## Phase 4 – Operation

- **Receive loop**: parses the binary Loxone protocol (8-byte header + body, chunking/estimated length), dispatches to `_websocket_event()` and the HA callback.
- **Keepalive**: every 30 s (`KEEP_ALIVE_PERIOD`) `keepalive`; watchdog after 90 s without an incoming frame.
- **Token refresh**: after auth, wait ~50 % of the remaining lifetime, then `async_refresh_token`; escalate after 10 failed attempts.
- **Reconnect task**: on a reconnect event, `LoxoneTokenError` is raised.
- **Secured commands**: stash in `_secured_queue`, `jdev/sys/getvisusalt/{user}`, then send the HMAC command.

## Phase 5 – Supervision (`run()`)

- Loop over `open()`/`start_listening()`.
- Retryable errors → `close()`, backoff ±20 % jitter, retry. The backoff starts over after a session of at least five minutes.
- Auth errors → pass on to the integration (delete token / reload).
- Public key mismatch (`LoxonePublicKeyMismatchError`) → final, not retried. The Miniserver was replaced/reset or someone answers in its place; the integration stops with `ConfigEntryError` (in setup) or marks the connection unavailable (while running) and raises the fixable repair issue `public_key_changed`. Confirming it drops `public_key_pin` from the entry data and reloads, so the next connection pins the new key.
- **Changed structure file (#595)**: the entities are built once from the structure file, so the integration reloads the entry after a change (`structure_changes.py`). Usually the connection drops and the reconnect brings a new structure file: after saving in Loxone Config, and after renaming a control in the Loxone app (measured: close code 4010, connected again after 2 s). Loxone also documents a text state on `globalStates.modifications` with the changed parts (`null` = removed) for changes via the API. It is used if its `lastModified` is newer than that of the loaded file, but has not been seen on a device yet. The entry is reloaded only if the content the integration uses differs from what the entities were built from. After a reconnect this is checked at once and the entities stay unavailable until then, so they go away only once. A change announced by a text state is followed by a reload after `STRUCTURE_RELOAD_DELAY` (10 s) without another one.
- `close()` sets the shutdown event and terminates.

## Flow diagram

![Sequence diagram of the connection flow](connection-flow-light.svg#only-light)
![Sequence diagram of the connection flow](connection-flow-dark.svg#only-dark)

The diagram is rendered from the Mermaid source in `docs/CONNECTION_FLOW.md` during the docs build (`.github/workflows/docs.yaml`).

## Error codes (from the docs)

- `401` / `4003`: unauthorized / too many failed attempts (close 4003). Temporary block: retried with a doubling delay (10 → 60 min), token kept.
- `4006`: the user is disabled in the Miniserver. Final; no retry.
- `420`: not authenticated within the first seconds.
- `400`: another command before auth.
- Further CloudDNS codes see the docs (403, 405, 409, 412, 418, 481–483).
