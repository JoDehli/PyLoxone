# Audio 0.2.1 — maintainer review and adoption

This is one combined backend and Audioserver Management contribution for existing
PR **#589**, not a request to approve 0.2.0 and then upgrade it. API **#31** remains
its separate prerequisite. Jo retains upstream review, merge and API release
control; Dave maintains the audio library, host adapter, UI and compatibility PRs.

## Status and exact inputs

**Draft / not normally installable yet.** Both host requirement lists pin public
`PyLoxone-Audio==0.2.1`; host metadata remains `0.13.0`. The declared
`pyloxone-api==0.6.1` is NOT compatible with the guarded-send contract. CI substitutes
an exact public source commit; that is test infrastructure, not an available
compatible package release or permission to drop guards.

| Input | Exact revision |
|---|---|
| Current upstream master integrated here | `39d10ff4c304aa359207b7d7ad591b24d8cf1183` |
| Released host 0.13.0 (distinct from master) | `6d0dee8c8aa5098ecd84d2f0ad0af35e724175b4` |
| Original existing #589 backend | `535d3fc257095b0d024fcdab0ad68949f52061ca` |
| Accepted management UI tree | `c0b4d7862500ccba0d0b78548d3691332e1e8ff8` |
| Public Audio 0.2.1 source | `ff716dec4eed70803d001ba792d9e9c0921885be` |
| CI-only API #31 prerequisite | `13d4f8c3dcebdcfe9c7c7f57f988b6aad4ecd13f` |

The current master includes post-tag public-key recovery #592. Integration uses a
normal merge retaining the public backend ancestry, not an old full-file overlay
or a rewritten public branch. Old release archives and previews are unchanged;
this contribution is not a newly packaged current-master tester preview.

## Required setup and user-visible journey

After the compatible dependency is released, configure the existing PyLoxone entry:
set **Audioserver host (optional; port 7091)** and enable **Use Audio Server player
play/pause (experimental; off by default)** (`audioserver_playback`). This existing
gate also owns supported Browse/Search, source return, seeking, Shuffle/Repeat,
announcements, enhanced grouping and management UI activation. **Audio diagnostics**
is optional collection, not playback enablement. The gate label/default is not
redesigned by this refresh.

Check the existing room players, dynamic groups, fixed-group **Media Controls**,
management directory and presets. Fixed membership is locked, not group playback.
Management registration is automatic at initial setup, Options changes and upgrades
of already-enabled entries. There is no second integration, sidebar, manual JS copy
or dashboard rewrite. Native non-audio behavior and room volume remain available
with enhanced playback disabled. See [the user guide](AUDIO.md) for practical limits.

## Review / reproduce / adopt order

1. Inspect the current-master merge, the small 0.2.1 caller/authentication changes,
   then the distinct accepted UI delta. Compare against the exact upstream commit
   above, rather than #589's potentially stale cached base field.
2. Inspect the preservation and changed-file/test map below. In particular, keep
   upstream client identity, token-only clearing, binding/pin/client UUID data,
   Remote Connect/key-mismatch repairs, unavailable/error policy and no reload loop
   for terminal refusals. Ordinary unload must not kill a token.
3. Use **Python 3.14** and a clean committed checkout. Run the repository-owned gate:
   `python3.14 tools/preflight.py check`. It snapshots the exact commit, runs gate
   self-tests, the pinned official hassfest image, fresh requirements installation,
   the explicit CI-only API override, `pip check`, offline pytest and blocking Ruff.
   Docker must be available for hassfest. Keep `preflight.json`, its source protections
   and the pre-push hook intact; do not use `--no-verify`.
4. The ordinary pinned test plugin resolves **HA 2026.10.4**. A separate exact-wheel
   compatibility track uses **HA 2026.11.3 / Python 3.14**. The current-version track
   uses **Core 2026.12.0 / frontend 20261125.4 / Python 3.14.9** with the matching
   official `pytest-homeassistant==2026.12.0` fixtures. Actual host/API/library
   paths and hashes are checked before collection and after execution. The Core12
   owning selection passed 168 cases; separately selected group services passed 54,
   and the matched current-upstream + API prerequisite control passed 74. These are
   selected software checks, not a fresh full-host Core12 sweep or universal future
   compatibility. Ordinary 10.4 and earlier 11.3 receipts retain their own identities,
   inherited xfail/warnings and failed setup/oracle probes. Offline registration
   tests are not new compiled-browser or physical playback tests. See the
   [current-version qualification details](#current-version-qualification) below.
5. Keep the draft blocker until Jo accepts the API prerequisite, chooses and
   publishes its compatible release identity. Update BOTH manifest and requirements
   to that actual version; remove `ci_only_api_prerequisite`; repeat clean normal-index
   installation, `pip check`, guarded actual-send and current-host suites WITHOUT
   an override. Do not guess a version or use stock 0.6.1 as a substitute.
6. Refresh actual upstream/fork/API heads before adoption. Reconcile concurrent
   changes, retain source/asset attribution and exact host/UI identity, and inspect
   exact-head hosted checks. Only then make upstream merge/release decisions.
   A local pass or absence of PR checks is not hosted CI success.

## Focused change / why / test map

Paths in the first column are relative to `custom_components/loxone/` unless noted.
The full outgoing file/hash allowlist is supplied in the engineering freeze.

| File(s) | Responsibility / reason | Owning evidence |
|---|---|---|
| `__init__.py` | Combine current auth/repair policy with audio setup, terminal pre-storage revocation and UI acquire/release | `test_api_spec_options`, `test_setup`, `test_unload_cleanup`, `test_terminal_authentication`, `test_activation724` |
| `coordinator.py` | Current API constructor/client info; live-token provider; token-only clearing; contained pre-save observers; terminal-only authority latch | `test_api_spec_options`, `test_password_handoff`, `test_pre_save`, `test_reset_roundtrip`, `test_terminal_authentication`, collected owning support contracts |
| `media_player.py` | Existing room entities/dispatch; exact released 0.2.1 fresh pause/stop short-circuit with final cleanup retained | `test_pause_all`, `test_pause_lifecycle`, `test_owning_migration`, `test_quiet_epoch` |
| `audio_grouping.py` | Actual group ownership/dispatch and all-exact-member pause qualification, preserving reservations, intent guards and cleanup | `test_pause_all`, `test_pause_lifecycle`, `test_terminal_authentication` |
| `audio_frontend.py` | Accepted automatic multi-entry UI ownership and non-destructive legacy resource projection | `test_activation724`, including cancelled partial acquisition |
| `_audio_build.py` | Generated current host/backend fingerprint; unchanged accepted UI identity | Activation/About and support-export inventory checks; canonical Python-path/file-SHA map |
| `manifest.json`, root `requirements.txt` | Host 0.13.0, Audio 0.2.1, explicit unresolved API pin; optional http/lovelace dependencies | Hassfest, manifest contracts, dependency checks, stock-API refusal control |
| `config_flow.py`, `const.py` | Existing opt-in audio host/playback/diagnostic options and events | `test_config_entry_migration`, `test_password_handoff`, `test_activation724` |
| `audio.py`, `audio_models.py` | Metadata connection and host model/projections | Metadata-only owning support case and ordinary audio tests |
| `audio_sources.py`, `audio_radio.py`, `audio_catalogue.py` | Native/provider source and browse adapters; radio/catalogue re-exports | Existing owning migration/guard tests; unchanged library evidence |
| `audio_announcement.py`, `linein_feedback.py`, `spotify_continuity.py` | Existing announcement/source-return/Line-In host boundaries | Existing owning-service and unchanged released library evidence; no new household qualification |
| `audio_artwork.py`, `music-placeholder.png` | Existing artwork delivery/fallback | Existing migration/source parity; no new browser/physical claim |
| `audio_group_presentation.py` | Existing group inventory and guarded presentation service contract | Activation stale/current backend inventory and migration tests |
| `audio_diagnostics.py`, `audio_support.py`, `audio_support_data.py`, `diagnostics.py` | Bounded opt-in support collection/export and version inventory | Explicitly collected support archive, empty/off, admin, isolation, stale-callback and unload cases |
| `services.yaml`, `strings.json` | Existing service/schema labels | Service contract and API/translation tests |
| `switch.py` | Preserve existing non-audio event forwarding behavior | Ordinary host suite |
| `translations/{cs,de,en,es,fr,it,nl,pt-BR,pt-PT,pt}.json` | Audio labels plus current upstream repair/issue keys and placeholders | Key/scalar preservation audit and upstream translation tests; inherited German parity xfail retained |
| `frontend/group-control-card.js`, `frontend/assets.json` | Accepted compiled module and asset manifest, unchanged | Byte hashes and accepted compiled-browser evidence reused, NOT rerun here |
| `frontend/LICENSE`, `frontend/NOTICE.md` | Accepted module/source licence and attribution | Exact accepted-tree byte comparison |
| `frontend/source/adapters/pyloxone/frontend/{build.mjs,package.json,package-lock.json}` | Accepted reproducible UI build inputs, unchanged | Exact accepted-tree comparison; no new build |
| All `frontend/source/adapters/pyloxone/frontend/src/*.js` | Accepted About, room/group controls, native player/browser hooks, grouping, presets, source and confirmation logic | Every source member compared with accepted UI tree; historical compiled-browser coverage only |
| Root `requirements-dev.txt` | Accepted frontend test distribution alongside ordinary HA harness | Clean gate installation and activation cases |
| Root `tests/audio/test_pause_all.py`, `test_pause_lifecycle.py` | Released pause controls, now ordinarily collected | Fresh no-op, all-fourteen, active/stale/uncertain/unavailable/closed/busy and finally checks |
| Root `tests/audio/test_terminal_authentication.py` | New current-base old-live-token storage boundary; fault containment, native/off paths and healthy refresh | Retained behavioral RED on naive merge; fresh GREEN on candidate; explicit cancellation oracle correction |
| Root `tests/audio/test_activation724.py` | Accepted admission/options/upgrade/multi-entry/About plus partial setup cancellation | Fresh current-host setup/service tests; not a compiled-browser replay |
| Root `tests/audio/test_owning_support_contracts.py` | Explicit normal collection of selected ignored support-module contracts | Case IDs in ordinary and exact-installed receipts |
| Root `tests/audio/support/{test_port432,test_flows432,test_support546}.py` | Existing real-API/host service fixtures/contracts; version assertions only refreshed where necessary | Wrapper imports select owning cases; support directory itself remains ignored |
| Remaining root `tests/audio/` helpers/tests | Existing synthetic transport, migration, reset, queue and quiet-epoch fixtures | Ordinary collection and exact-installed selected suite |
| Root `tests/test_contracts.py` | Public pinned dependency contracts | Ordinary host suite |
| Root `tools/preflight.py`, `preflight.json`, `.githooks/pre-push`, `tests/preflight/test_preflight.py`, `.github/workflows/{ci,hassfest}.yaml`, `PUBLICATION.md` | Existing clean-commit publication gate and exact CI-only prerequisite; preserved | Canonical preflight and its self-tests; exact byte audit |
| Root `README.md`, `docs/AUDIO.md`, this guide | One current-version user/maintainer handoff and truthful dependency gate | Documentation/version/link consistency review |

Upstream `issues.py`, `repairs.py`, `site-docs/setup.md`,
`site-docs/developer/connection-flow.md` and `tests/test_api_spec_options.py` remain
unchanged from the integrated current master. Translation merging retains every
upstream scalar/placeholder; it does not replace whole language files with an old
snapshot. No authentication protocol, connection lifecycle or Qwen helper redesign
is included.

## Evidence and preservation notes

- The released pause helper is retained unchanged at SHA-256
  `ae73531f92227e132e19af562ab74ec3f235bda2f7da7f0d1c0864e6d1050e16`.
  This is historical accepted Qwen code, not a new Qwen invocation in this refresh.
- Both pause caller files match the final released adapter payload; they were not
  copied wholesale over newer upstream changes (upstream had no intervening changes
  to those two files).
- The accepted compiled JS remains SHA-256
  `5bc2c8ad9b24ed380401210a69f99ae2d9cd5aed58b9c18a48877707135b39a1`;
  UI identity remains
  `b3ed68a8f5f5fe3ca616031c96a6aa7d7f9019491b5a421780b8d88a2c0e7340`.
- Terminal revocation closes this failed coordinator before persistence even while
  its old API token remains readable. Normal refresh and transient disconnect do
  not invoke that terminal method. Late connected callbacks cannot reopen it.
  A new healthy coordinator is a separate owner, not a revived old request.
- A deliberately failing group observer also disables group presentation, whose
  existing notify path cancels a sibling room task. The test requires the exact
  rejection/cancellation outcomes and zero connection attempts; cancellation is
  not success. The earlier too-narrow exception oracle and failed receipts remain
  retained rather than changing production behavior to fit it.
- Ordinary baseline warnings include unawaited-coroutine defects in upstream test
  mocks/calls. They are reported as inherited only after matched current-master
  reproduction, not suppressed or described as warning-free.
- Software qualification here neither updates the old public preview ZIP nor
  establishes physical playback, new browser acceptance or live installation.

## Current-version qualification

The additional 4 December 2026 track uses an isolated, normally resolved
`homeassistant==2026.12.0`, its exact `home-assistant-frontend==20261125.4`,
`pytest-homeassistant==2026.12.0`, public `PyLoxone-Audio==0.2.1`, and the immutable
API prerequisite in the input table. `pip check` passes. The ordinary maintainer
lockfile is unchanged. Only test-helper imports are aliased from
`pytest_homeassistant_custom_component.common` to the installed version-matched
`pytest_homeassistant.common`; no product import or behavioral assertion is changed.
The existing exact-import runner supplies early native plugin admission, offline
socket restrictions, separate config directories and pre/post input inventories.

| Core12 context | Executed result | Boundary |
|---|---|---|
| Current candidate owning selection | 168 passed | Full `tests/audio` ordinary collection plus API options, setup, password handoff, connection glue, unload, config migration and multi-entry |
| Explicit support selection | 54 passed | `test_audio_grouping_ha`, `test_fixed_groups`, `test_guarded`; not inferred from ignored support files being present |
| Current upstream + same API prerequisite | 74 passed | The identical selected native-host files, separate source root; same Core/frontend/Python/dependencies |
| Retained legacy host724 / private645 / private700 | 44 passed after one version-expectation-only successor | Separate matched source, wheels and environment; bounded setup/unload/migration/activation/guarded-service checks, not the current candidate |

The candidate cases cover initial enable/disable combinations, Options, existing
entry reload/upgrade, multiple entries and final unload, cancelled partial UI setup,
terminal storage failure with an old live token, observer failures, unrelated-entry
isolation, healthy refresh, reset/pre-save/ABA guards, exact pause/no-op participants,
closed/busy/stale refusal and cleanup, plus registered fixed/dynamic group services.
Inspect actual case IDs in the engineering receipts rather than treating case counts
as independent functions or as coverage of every optional feature.

The legacy source was matched using its complete retained 88-member production
manifest, recomputed 47-file backend fingerprint, matching live manifest/build
hashes and exact recorded wheel identities. It is a different build, not a public
0.2.1 installation. The first legacy run (43 passed / 1 failed) is preserved: its
About test still expected Core11.3. A separate test-copy successor changes only
that version literal to12.0; all remaining assertions and product bytes survive.
This is not a product RED-to-GREEN correction or live-process introspection.

The new owning runs retain four runner-only pytest rewrite warnings; the selected
connection-glue cases also retain two unawaited-coroutine warnings reproduced in
the matched current-upstream control. No warnings are suppressed. The local Python
is3.14.9; the read-only home inventory reports3.14.10, so exact appliance-image
or Python-patch equivalence is not claimed. The compiled UI bytes are unchanged,
but no new Core12 compiled-browser replay, household playback, installation,
restart or deployment is claimed. API release/pin/no-override checks above remain
a separate mandatory adoption gate.

For review, require the versioned Core12 qualification/freeze/handoff, verify the
unchanged runtime and asset hashes, reproduce the owning and explicitly selected
support cases in the recorded version-matched environment, and retain the legacy
and earlier10.4/11.3 contexts separately. A fresh independent reviewer must approve
the final freeze before the originating primary updates the existing public PR.
