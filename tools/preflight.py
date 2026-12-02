#!/usr/bin/env python3
"""Rehearse publication from an immutable clean commit, locally and in CI."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

EXCLUDED = {"AGENTS.md", "CLAUDE.md", "SOUL.md", "USER.md", "MEMORY.md"}
HOOK_MARKER = b"# pyloxone-preflight-v1\n"


def git_bytes(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, check=True).stdout


def git(repo, *args):
    return git_bytes(repo, *args).decode().strip()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def outgoing_shas(text):
    result = []
    for line in text.splitlines():
        fields = line.split()
        if len(fields) != 4:
            raise ValueError("Malformed pre-push input")
        local_ref, local_sha, remote_ref, remote_sha = fields
        if not all(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", s) for s in (local_sha, remote_sha)):
            raise ValueError("Malformed outgoing object identity")
        if set(local_sha) != {"0"} and local_sha not in result:
            result.append(local_sha)
    return result


def safe_path(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError("Unsafe archive member")
    if ".private" in path.parts or path.name in EXCLUDED:
        return None
    return path


def snapshot(repo, revision, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    raw = git_bytes(repo, "archive", "--format=tar", revision)
    with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
        for member in archive:
            relative = safe_path(member.name)
            if relative is None or member.isdir():
                continue
            if not member.isfile():
                raise ValueError("Non-regular snapshot member")
            target = destination.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as source:
                target.write_bytes(source.read())
            target.chmod(0o755 if member.mode & 0o111 else 0o644)


def ensure_clean(repo):
    rows = git_bytes(repo, "status", "--porcelain=v1", "-z", "--untracked-files=normal").decode().split("\0")
    for row in rows:
        if row and ".private" not in PurePosixPath(row[3:]).parts:
            raise RuntimeError("Commit or remove pending source changes before publication preflight")


def git_path(repo, name):
    path = Path(git(repo, "rev-parse", "--git-path", name))
    return path if path.is_absolute() else Path(repo) / path


def state_dir(repo, revision):
    return git_path(repo, "preflight") / revision


def receipt_identity(repo, revision):
    return {
        "commit": revision,
        "tree": git(repo, "rev-parse", revision + "^{tree}"),
        "driver_sha256": hashlib.sha256(git_bytes(repo, "show", revision + ":tools/preflight.py")).hexdigest(),
        "config_sha256": hashlib.sha256(git_bytes(repo, "show", revision + ":preflight.json")).hexdigest(),
    }


def cached_pass(repo, revision):
    folder = state_dir(repo, revision)
    try:
        row = json.loads((folder / "PASS.json").read_text())
        if row.get("passed") is not True or any(row.get(k) != v for k, v in receipt_identity(repo, revision).items()):
            return False
        for name, expected in row["artifacts"].items():
            path = (folder / name).resolve()
            if not path.is_relative_to(folder.resolve()) or digest(path) != expected:
                return False
        return True
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
        return False


def install_hook(repo):
    configured = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=repo, capture_output=True, text=True)
    if configured.returncode == 0:
        raise RuntimeError("Existing core.hooksPath preserved; integrate the documented hook there explicitly")
    target = git_path(repo, "hooks/pre-push")
    source = (Path(repo) / ".githooks/pre-push").read_bytes()
    if target.exists() and target.read_bytes() != source and HOOK_MARKER not in target.read_bytes():
        raise RuntimeError("Existing custom pre-push hook preserved; explicit integration required")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(source)
    target.chmod(0o755)
    subprocess.run(["git", "config", "--local", "preflight.python", sys.executable], cwd=repo, check=True)
    print("Installed repository-local pre-push gate; other hooks unchanged", flush=True)


def child_environment(work):
    home = Path(work) / "home"
    scratch = Path(work) / "tmp"
    home.mkdir()
    scratch.mkdir()
    return {
        "PATH": str(Path(sys.executable).parent) + ":/usr/local/bin:/usr/bin:/bin",
        "HOME": str(home), "TMPDIR": str(scratch), "LANG": "C.UTF-8", "TZ": "UTC",
        "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
        "PIP_CONFIG_FILE": os.devnull, "PIP_INDEX_URL": "https://pypi.org/simple",
        "PIP_DISABLE_PIP_VERSION_CHECK": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "SOURCE_DATE_EPOCH": "1792886400",
        "GIT_CEILING_DIRECTORIES": str(Path(work).resolve()),
    }


def stage(argv, cwd, env, logs, label):
    path = logs / (str(len(list(logs.glob("*.log")))).zfill(2) + "-" + label + ".log")
    print("preflight: " + label, flush=True)
    with path.open("w") as output:
        output.write(json.dumps(list(map(str, argv))) + "\n")
        output.flush()
        result = subprocess.run(list(map(str, argv)), cwd=cwd, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=1500)
    if result.returncode:
        raise RuntimeError(f"{label} failed ({result.returncode}); see {path}")


def metadata(source, config, env, logs):
    image = config["hassfest_image"]
    if not re.fullmatch(r"ghcr.io/home-assistant/hassfest@sha256:[0-9a-f]{64}", image):
        raise ValueError("hassfest must be pinned to an official image digest")
    stage(["docker", "run", "--rm", "--network", "none", "--mount", f"type=bind,source={source},target=/github/workspace,readonly", image], source, env, logs, "hassfest")


def new_environment(python, target, source, env, logs, label):
    stage([python, "-m", "venv", target], source, env, logs, label + "-venv")
    executable = target / "bin/python"
    stage([executable, "-m", "pip", "install", "--upgrade", "pip"], source, env, logs, label + "-pip")
    return executable


def run_profile(source, config, work, logs):
    if config["python"] != f"{sys.version_info.major}.{sys.version_info.minor}":
        raise RuntimeError("Use Python " + config["python"] + " for preflight and hook installation")
    env = child_environment(work)
    py = new_environment(sys.executable, work / "venv", source, env, logs, "clean")
    stage([py, "-m", "unittest", "discover", "-s", "tests/preflight", "-v"], source, env, logs, "gate-tests")
    if config["profile"] == "host":
        metadata(source, config, env, logs)
        stage([py, "-m", "pip", "install", "-r", "requirements.txt", "-r", "requirements-dev.txt"], source, env, logs, "declared-requirements")
        prerequisite = config.get("ci_only_api_prerequisite")
        if prerequisite:
            if not re.fullmatch(r"pyloxone-api @ git\+https://github.com/davehocking/pyloxone-api.git@[0-9a-f]{40}", prerequisite):
                raise ValueError("CI-only API prerequisite must be an explicit immutable public commit")
            stage([py, "-m", "pip", "install", "--no-deps", "--force-reinstall", prerequisite], source, env, logs, "ci-only-api-prerequisite")
        stage([py, "-m", "pip", "check"], source, env, logs, "dependency-coherence")
        stage([py, "-m", "pytest", "-q", "--disable-socket", "--allow-unix-socket"], source, env, logs, "host-tests")
        stage([py, "-m", "ruff", "check", "--select", "E9,PLE,S307", "."], source, env, logs, "blocking-lint")
    elif config["profile"] == "library":
        stage([py, "-m", "pip", "install", "build", "twine", "setuptools", "pytest", "pytest-asyncio", "pytest-socket", "PyYAML"], source, env, logs, "declared-build-tools")
        stage([py, "-m", "pip", "install", "."], source, env, logs, "library-install")
        stage([py, "-m", "unittest", "discover", "-s", "tests/release", "-v"], source, env, logs, "release-contracts")
        stage([py, "tools/test_project.py", "library", "--work-dir", work / "source-check"], source, env, logs, "library-source")
        stage([py, "-m", "build"], source, env, logs, "build-distributions")
        distributions = sorted((source / "dist").iterdir())
        if len(distributions) != 2 or len(list((source / "dist").glob("*.whl"))) != 1 or len(list((source / "dist").glob("*.tar.gz"))) != 1:
            raise RuntimeError("Expected exactly one wheel and one source distribution")
        stage([py, "-m", "twine", "check", "--strict", *distributions], source, env, logs, "distribution-metadata")
        wheel = next((source / "dist").glob("*.whl"))
        stage([py, "-m", "pip", "install", "--no-deps", "--target", work / "wheel-install", wheel], source, env, logs, "wheel-install")
        stage([py, "tools/test_project.py", "library", "--library-root", work / "wheel-install", "--work-dir", work / "wheel-check"], source, env, logs, "library-wheel")
        archives = list((source / "preview-build").glob("*-preview.zip"))
        if len(archives) != 1:
            raise RuntimeError("Expected exactly one downloadable preview")
        preview = work / "preview"
        preview.mkdir()
        with zipfile.ZipFile(archives[0]) as archive:
            for name in archive.namelist():
                relative = safe_path(name)
                if relative is None:
                    raise ValueError("Excluded member in downloadable preview")
                target = preview.joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(name))
        metadata(preview, config, env, logs)
        native = new_environment(sys.executable, work / "native-venv", source, env, logs, "native")
        versions = json.loads((preview / "VERSIONS.json").read_text())
        stage([native, "-m", "pip", "install", "homeassistant==" + versions["home_assistant_test_target"]], source, env, logs, "native-ha")
        stage([native, "tools/preview_install_check.py", preview, work / "native-deps"], source, env, logs, "native-preview-install")
    else:
        raise ValueError("Unknown preflight profile")


def check_revision(repo, revision, force=False, export_dist=None):
    ensure_clean(repo)
    revision = git(repo, "rev-parse", "--verify", revision + "^{commit}")
    if hashlib.sha256(git_bytes(repo, "show", revision + ":tools/preflight.py")).hexdigest() != digest(__file__):
        raise RuntimeError("Outgoing commit uses a different preflight driver; check it from its own checkout")
    folder = state_dir(repo, revision)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    if force or not cached_pass(repo, revision):
        passed = folder / "PASS.json"
        if passed.exists():
            passed.unlink()
        try:
            with tempfile.TemporaryDirectory(prefix="run-", dir=folder) as temp:
                work = Path(temp)
                source = work / "source"
                snapshot(repo, revision, source)
                config = json.loads((source / "preflight.json").read_text())
                inputs = {p.relative_to(source): digest(p) for p in source.rglob("*") if p.is_file()}
                run_profile(source, config, work, folder)
                if any(not (source / name).is_file() or digest(source / name) != expected for name, expected in inputs.items()):
                    raise RuntimeError("Candidate source changed during preflight")
                ensure_clean(repo)
                artifacts = {}
                if (source / "dist").exists():
                    output = folder / "dist"
                    output.mkdir(exist_ok=True)
                    for file in (source / "dist").iterdir():
                        if file.is_file():
                            shutil.copyfile(file, output / file.name)
                            artifacts["dist/" + file.name] = digest(output / file.name)
                row = receipt_identity(repo, revision)
                row.update(passed=True, artifacts=artifacts, profile=config["profile"])
                passed.write_text(json.dumps(row, indent=2) + "\n")
        except Exception as error:
            (folder / "FAILURE.json").write_text(json.dumps({"commit": revision, "exception": type(error).__name__, "passed": False}) + "\n")
            raise
    if export_dist:
        output = Path(export_dist)
        output.mkdir(parents=True, exist_ok=True)
        receipt = json.loads((folder / "PASS.json").read_text())
        for name in receipt["artifacts"]:
            shutil.copyfile(folder / name, output / Path(name).name)
    print("Preflight PASS for " + revision, flush=True)
    return revision


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["check", "push", "install", "metadata"])
    parser.add_argument("remote", nargs="?")
    parser.add_argument("remote_url", nargs="?")
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--force", action="store_true", help="Recheck even an already qualified exact commit")
    parser.add_argument("--export-dist", type=Path)
    args = parser.parse_args()
    repo = Path(git(Path.cwd(), "rev-parse", "--show-toplevel"))
    try:
        if args.command == "install":
            install_hook(repo)
        elif args.command == "push":
            for revision in outgoing_shas(sys.stdin.read()):
                check_revision(repo, revision)
        elif args.command == "metadata":
            config = json.loads((repo / "preflight.json").read_text())
            folder = git_path(repo, "preflight/metadata")
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix="run-", dir=folder) as temp:
                work = Path(temp)
                source = work / "source"
                snapshot(repo, git(repo, "rev-parse", "HEAD"), source)
                metadata(source, config, child_environment(work), folder)
        else:
            check_revision(repo, args.ref, args.force, args.export_dist)
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print("Publication blocked: " + str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
