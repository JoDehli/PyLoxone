# Before a public push

Use Python 3.14 and a working Docker daemon. Run once per clone:

```sh
python3.14 tools/preflight.py install
```

This installs a repository-local pre-push hook without replacing other hooks or changing global Git settings. It refuses to overwrite a custom pre-push hook or a configured hooksPath; integrate it explicitly if you already maintain one. Re-run installation after changing the hook or Python location. New clones need installation; Git does not automatically activate repository hooks.

Commit the intended changes, then run:

```sh
python3.14 tools/preflight.py check
```

The gate snapshots the exact committed tree into a disposable directory and installs declared dependencies in a fresh virtualenv. The host checks ordinary offline pytest, blocking lint and pinned official hassfest. This queued-command successor uses the released API0.6.1 with no CI-only API override or unpublished API prerequisite. The library checks release contracts, source and installed-wheel tests, both built distributions, and the actual downloadable ZIP (including hassfest and native HA installation/hash rejection).

A normal `git push` checks every outgoing commit supplied by Git, not merely HEAD. Failures stop the push. A successful receipt is reusable only for that identical commit/tree, driver/config and unchanged retained build artifacts; a changed commit is checked again. Use `--force` to rerun an already qualified commit. Logs and receipts are under the repository's Git metadata directory, `preflight/<commit>/`; disposable snapshots and virtualenvs are removed. Existing successful receipts are local evidence, not a guarantee that remote services or future dependency resolution cannot change.

CI runs the same check command without a warmed development environment. HACS's GitHub/API-dependent validation remains a hosted second gate, as do the real exact-head checks before merging, releasing or announcing anything. This gate does not grant publication approval or perform a deployment, release or push by itself.

A local hook prevents accidental unvalidated pushes, not deliberate bypass: Git permits `--no-verify`, hooks can be removed, and a new clone needs installation. Do not bypass it in the normal publishing workflow. Existing lint advisory policy remains advisory; known expected test failures remain visible. No household access or hardware testing is performed.
