#!/usr/bin/env python3
"""Download, verify, inspect, and optionally apply a retained baseline."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "TeknolabEiganes/mdm"
MANIFEST = ROOT / "packages.json"
LOCK = ROOT / "packages.lock.json"
SNAPSHOT_NAME = "teknolab-baseline.tar.gz"


def run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess:
	result = subprocess.run(command, text=True, capture_output=True, check=False)
	if check and result.returncode:
		raise RuntimeError(
			f"Command failed ({result.returncode}): {' '.join(command)}\n"
			f"{result.stderr.strip()}"
		)
	return result


def run_apply(command: list[str]) -> None:
	print("+", " ".join(command), flush=True)
	result = subprocess.run(command, check=False)
	if result.returncode:
		raise RuntimeError(f"Command failed ({result.returncode}): {' '.join(command)}")


def download_and_extract(tag: str, cache_root: Path) -> Path:
	if not re.fullmatch(r"[A-Za-z0-9._-]+", tag):
		raise ValueError("Tag may contain only letters, digits, '.', '_' and '-'.")
	destination = cache_root / tag
	if destination.exists():
		verify_snapshot(destination)
		return destination

	cache_root.mkdir(parents=True, exist_ok=True)
	with tempfile.TemporaryDirectory(prefix="teknolab-download-", dir=cache_root) as temp:
		temp_dir = Path(temp)
		download_dir = temp_dir / "assets"
		download_dir.mkdir()
		run([
			"gh", "release", "download", tag,
			"--repo", REPOSITORY,
			"--pattern", f"{SNAPSHOT_NAME}.part*",
			"--dir", str(download_dir),
		])
		parts = sorted(download_dir.glob(f"{SNAPSHOT_NAME}.part*"))
		if not parts:
			run([
				"gh", "release", "download", tag,
				"--repo", REPOSITORY,
				"--pattern", SNAPSHOT_NAME,
				"--dir", str(download_dir),
			])
			parts = list(download_dir.glob(SNAPSHOT_NAME))
		if not parts:
			raise RuntimeError(f"Release {tag} has no {SNAPSHOT_NAME} assets.")

		archive_path = temp_dir / SNAPSHOT_NAME
		if parts[0].name == SNAPSHOT_NAME:
			shutil.move(parts[0], archive_path)
		else:
			expected_names = [
				f"{SNAPSHOT_NAME}.part{index:03d}"
				for index in range(1, len(parts) + 1)
			]
			if [part.name for part in parts] != expected_names:
				raise RuntimeError("Release parts are missing or not consecutively numbered.")
			with archive_path.open("wb") as combined:
				for part in parts:
					with part.open("rb") as source:
						shutil.copyfileobj(source, combined, length=64 * 1024 * 1024)

		stage = temp_dir / "extracted"
		stage.mkdir()
		safe_extract(archive_path, stage)
		verify_snapshot(stage)
		stage.rename(destination)
	return destination


def safe_extract(archive_path: Path, destination: Path) -> None:
	with tarfile.open(archive_path, "r:gz") as archive:
		members = archive.getmembers()
		for member in members:
			path = PurePosixPath(member.name)
			if path.is_absolute() or ".." in path.parts:
				raise RuntimeError(f"Unsafe path in snapshot archive: {member.name}")
			if not (member.isdir() or member.isfile()):
				raise RuntimeError(f"Unsupported entry in snapshot archive: {member.name}")
		archive.extractall(destination, members=members)


def verify_snapshot(directory: Path) -> dict:
	root = directory / "baseline"
	metadata_path = root / "snapshot.json"
	if not metadata_path.is_file():
		raise RuntimeError(f"Snapshot metadata missing from {directory}.")
	metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
	if metadata.get("schema_version") != 1:
		raise RuntimeError("Unsupported snapshot metadata schema.")

	local_lock = json.loads(LOCK.read_text(encoding="utf-8"))
	if metadata.get("packages") != local_lock.get("packages"):
		raise RuntimeError(
			"This release does not match the checked-out packages.lock.json. "
			"Check out the repository revision corresponding to the release."
		)
	manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
	manifest_packages = {
		item["name"]: item["manager"] for item in manifest.get("packages", [])
	}
	locked_packages = metadata["packages"]
	if set(manifest_packages) != set(locked_packages):
		raise RuntimeError("Snapshot package list differs from packages.json.")

	hashes = metadata.get("sha256", {})
	for relative, expected_hash in hashes.items():
		unresolved_path = root / relative
		path = unresolved_path.resolve()
		if (
			root.resolve() not in path.parents
			or unresolved_path.is_symlink()
			or not path.is_file()
		):
			raise RuntimeError(f"Missing or unsafe snapshot artifact: {relative}")
		digest = hashlib.sha256()
		with path.open("rb") as artifact:
			for chunk in iter(lambda: artifact.read(8 * 1024 * 1024), b""):
				digest.update(chunk)
		if digest.hexdigest() != expected_hash:
			raise RuntimeError(f"Hash mismatch for snapshot artifact: {relative}")

	system_archives = {}
	system_dir = root / "system"
	for archive in system_dir.glob("*.pkg.tar.*"):
		result = run(["pacman", "-Qp", str(archive)])
		fields = result.stdout.strip().split()
		if len(fields) != 2:
			raise RuntimeError(f"Cannot read package metadata from {archive.name}.")
		name, version = fields
		system_archives[name] = (version, archive)
	expected_system = {
		name: item["version"]
		for name, item in locked_packages.items()
		if item["manager"] == "system"
	}
	if {name: version for name, (version, _) in system_archives.items()} != expected_system:
		raise RuntimeError("System package archive versions do not match the snapshot lock.")

	flatpak_repo = root / "flatpak" / ".ostree" / "repo"
	if any(item["manager"] == "flatpak" for item in locked_packages.values()):
		if not (flatpak_repo / "summary").is_file():
			raise RuntimeError("Flatpak sideload repository is missing its summary.")
		if not any(flatpak_repo.joinpath("objects").rglob("*.commit")):
			raise RuntimeError("Flatpak sideload repository has no commit objects.")
	return {
		"root": root,
		"packages": locked_packages,
		"system_archives": system_archives,
		"flatpak_repo": flatpak_repo,
	}


def show_plan(snapshot: dict) -> None:
	print("Verified snapshot. Proposed actions:")
	for name, (version, _) in sorted(snapshot["system_archives"].items()):
		print(f"  Arch package: {name} {version}")
	for name, item in sorted(snapshot["packages"].items()):
		if item["manager"] == "flatpak":
			print(f"  Flatpak: {name} commit {item['commit']}")
	print("\nNo changes made. Use --apply to install these package versions.")


def apply_snapshot(snapshot: dict) -> None:
	archives = [
		str(path) for _, path in sorted(snapshot["system_archives"].items())
	]
	if archives:
		run_apply(["sudo", "pacman", "-U", "--noconfirm", *archives])

	repo = str(snapshot["flatpak_repo"])
	if any(item["manager"] == "flatpak" for item in snapshot["packages"].values()):
		run_apply([
			"sudo", "flatpak", "remote-modify",
			"--collection-id=org.flathub.Stable", "flathub",
		])
	for name, item in sorted(snapshot["packages"].items()):
		if item["manager"] != "flatpak":
			continue
		current = run(["flatpak", "info", "--show-commit", name], check=False)
		if current.returncode:
			run_apply([
				"sudo", "flatpak", "install", "--system",
				f"--sideload-repo={repo}", "--no-pull",
				"--assumeyes", "--noninteractive", "flathub", name,
			])
		run_apply([
			"sudo", "flatpak", "update", "--system",
			f"--sideload-repo={repo}", f"--commit={item['commit']}",
			"--no-pull", "--assumeyes", "--noninteractive", name,
		])

	actual_system = {}
	result = run(["pacman", "-Q"])
	for line in result.stdout.splitlines():
		package, _, version = line.partition(" ")
		actual_system[package] = version
	for name, (expected, _) in snapshot["system_archives"].items():
		if actual_system.get(name) != expected:
			raise RuntimeError(
				f"Post-install version mismatch for {name}: "
				f"expected {expected}, found {actual_system.get(name)}."
			)
	for name, item in snapshot["packages"].items():
		if item["manager"] != "flatpak":
			continue
		actual = run(["flatpak", "info", "--show-commit", name]).stdout.strip()
		if actual != item["commit"]:
			raise RuntimeError(
				f"Post-install commit mismatch for {name}: "
				f"expected {item['commit']}, found {actual}."
			)
	print("Snapshot applied and verified.")


def main() -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("tag", help="GitHub Release tag, e.g. baseline-2026-12-13")
	parser.add_argument(
		"--cache",
		type=Path,
		default=Path.home() / ".cache" / "teknolab" / "snapshots",
		help="Directory for downloaded and extracted snapshots",
	)
	parser.add_argument(
		"--apply", action="store_true",
		help="Install the snapshot (may downgrade packages; requires sudo)",
	)
	args = parser.parse_args()

	try:
		directory = download_and_extract(args.tag, args.cache.expanduser().resolve())
		snapshot = verify_snapshot(directory)
		if args.apply:
			apply_snapshot(snapshot)
		else:
			show_plan(snapshot)
	except (OSError, RuntimeError, KeyError, ValueError, tarfile.TarError) as error:
		print(f"Snapshot deployment failed: {error}", file=sys.stderr)
		return 1
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
