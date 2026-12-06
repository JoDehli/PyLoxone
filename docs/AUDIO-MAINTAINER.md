# Audio 0.2.1 — queued-command successor

This is one combined backend and Audioserver Management contribution for existing
PR **#589**, not an older-version approval followed by an upgrade. Jo retains
upstream review/merge/release control. The contribution and complete preview are separate
from an upstream release, installation or household acceptance.

## Inputs and dependency choice

| Input | Exact revision/version |
|---|---|
| Integrated upstream master | `6acf6d04388769d8caee3ee4d5faf75be4bcf169` |
| Released host 0.13.0, distinct from master | `6d0dee8c8aa5098ecd84d2f0ad0af35e724175b4` |
| Previously accepted Audio0.2.1/backend/UI host | `fbd818109ffd7ba67a30ca7b24a7598742ef903b` |
| Public Audio library | `PyLoxone-Audio==0.2.1` |
| Public communication API, unchanged | `pyloxone-api==0.6.1` |

Both manifest and root requirements use those actual published pins. There is no
CI-only API override and no new communication API release prerequisite. The
previous guarded-send API #31 is **not** the dependency for this successor. The
separately reviewed opt-in completion-only candidate remains optional historical
work; it is not required or included here. No API source, salt, crypto, auth,
queue, reconnect or shutdown implementation is changed by this host adaptation.

The API-first source trace finds one guarded Miniserver consumer: enhanced skip
calls `coordinator.async_send_command`. Other ordinary Miniserver event/service
calls already return on queue acceptance. Native Audio Server operations use the
separate Audio0.2.1 client, retaining their own guards, replies and errors. Optional
Miniserver diagnostics already return no observer when the API lacks that public
extension. Therefore socket completion is not needed to offer the selected host
behavior honestly: **zero API product changes**.

## Ordinary queued Next/Previous

Direction-specific eligibility, source freshness, room/group target, availability,
authentication and busy/intent checks remain before submission. Missing current
audio credentials also refuse before enqueue. A normal return means queue
acceptance, not socket completion, Miniserver ACK, execution or sound. Work already
accepted can send after a source change, an away-and-back transition, cancellation
or timeout. Cancellation cannot promise withdrawal; unknown delivery is never
blind-retried. This is the owner's explicit accepted trade-off, not an accidental
weakening described as equivalent to the former zero-late-send policy.

Stock API0.6.1 does not expose a send observer. Source-A Miniserver send-attempt,
completion and late-send-error timestamps are consequently unavailable. They are
not fabricated from enqueue or an HA `operation_finished` record. Native Audio
Server diagnostics, replies, HA request records and feedback remain separate.
Synchronous admission errors propagate; later API-owned send failures do not turn
queue acceptance into a safe-to-retry no-send result.

## Setup, UI and unaffected behavior

Configure the existing PyLoxone entry: set **Audioserver host (optional; port7091)**
and enable **Use Audio Server player play/pause (experimental; off by default)**.
This gate also owns supported Browse/Search, source return, seeking, Shuffle/Repeat,
announcements, grouping and management UI. Diagnostics is optional collection, not
enablement. Enhanced-client admission no longer requires a private guarded signature.

Room identities, exact native play/pause and the released redundant-pause helper,
dynamic/fixed groups, presets and source handling are retained. UI registration is
automatic at setup, Options changes and upgrade/reload of enabled entries. No new
integration/sidebar/manual JS copy is required. Native non-audio controls and room
volume remain available when enhanced playback is disabled. See [AUDIO.md](AUDIO.md).

## Small changed-scope map

| File(s) | Reason |
|---|---|
| `media_player.py` | Admit released Audio0.2.1 without a private API capability; retain pre-submit skip checks, explicitly reject absent credentials, document ordinary queue semantics |
| `coordinator.py` | Check the host predicate immediately before submission instead of forwarding unsupported `is_current`; return actual public API queue result, retain optional diagnostics fault containment |
| `_audio_build.py` | Regenerate the canonical backend fingerprint; UI identity unchanged |
| `preflight.json` | Remove only the obsolete CI-only API override; publication driver/hook protections unchanged |
| `tests/audio/test_queued_skips.py`, `test_port_contract.py`, owning support imports/flows | Exercise actual admission, registered queue returns, exact peer frames, cancellation/timeout and refusing controls under released API |
| `tests/audio/conftest.py` | Reuse upstream's synthetic firmware-check fixture for audio entry setups; never query/update firmware |
| `tests/audio/support/test_audioserver_ha.py` | Remove password from Options fixture input, matching the current token-bound schema; behavioral assertions retained |
| `tests/test_repair_notification_automation.py` | Port test operand `automation.SERVICE_TRIGGER` to the same registered literal `"trigger"`; Core12 removed the former exported constant, assertion unchanged |
| `docs/AUDIO*.md`, `README.md`, `PUBLICATION.md`, `requirements-dev.txt` comments | Honest dependency/queue/timing handoff; distinguish the unchanged maintainer Core10 lock from separately qualified Core12 |

The normal merge preserves incoming update entity/firmware code, wallbox0kW fix,
public-key recovery, bounded user-block backoff and temporary climate overrides.
Disabled-user4006 retains the token and stops retrying, while revoking audio
authority before returning. The temporary4003 early return
stays ahead of terminal audio revocation; terminal-only revocation, identity/token
binding, pin/client UUID preservation and independent unload remain intact. No
firmware check/update permission follows from carrying that source.

## Qualification and historical boundaries

Use the exact successor freeze and execution receipts, not inherited case counts.
Core12 runs bind **Home Assistant2026.12.0 / frontend20261125.4 / Python3.14.9**,
public Audio0.2.1, selected API source or separately installed public wheel, with
pre/post imports and input hashes. Kernel IP denial, DNS/helper fences and synthetic
socket/HTTP peers are required. Run the full host suite and explicitly select ignored
support modules for native audio/group controls; a directory argument does not
prove ignored modules ran. The original stable0.13.0 baseline and current-master
baseline retain their known Core12 automation-test failure and translation xfail.
The narrow test portability successor does not relabel those originals as green.

Historical strict tests remain unchanged in the accepted predecessor/seals. In this
successor only, old31 actual-send waiting and post-queue withdrawal expectations
are replaced by explicit queue oracles. `test_quiet_epoch.py` is retired because it
requires rejected old31 private lifecycle/default changes; ignored `support/test_guarded.py`
remains historical reference, not a claimed stock API pass. Native Audio0.2.1 guard,
source-return, authentication and final-cleanup tests are not retired.

Compiled management JS/source/assets and the pause helper are byte-compared with
the accepted predecessor, so their unaffected historical evidence is reused—not
presented as fresh browser, physical playback or home testing. The released pause
helper retains historical Qwen attribution; this increment uses native OpenAI and
makes no new Qwen invocation or quota-saving claim.

For a later authorised public handoff, refresh upstream/fork heads, retain the
existing PR, obtain distinct changed-scope review and parent exact acceptance,
then use the owning clean-commit gate (`python3.14 tools/preflight.py check`). It
performs its own hassfest, fresh dependency install, `pip check`, tests and lint;
never bypass it. Local offline suite evidence is not a hosted CI result. Maintainer
merge/release, public installation and household adoption remain separate states.
