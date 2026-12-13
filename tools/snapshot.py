#!/usr/bin/env python3
"""Capture the locked TeknoLab package artifacts for a GitHub Release."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "packages.json"
LOCK = ROOT / "packages.lock.json"
MAX_RELEASE_ASSET_SIZE = 1_800_000_000


def run(command: list[str], *, check: bool = True) -> subprocess.CompletedProcess:
	result = subprocess.run(command, text=True, capture_output=True, check=False)
	if check and result.returncode:
		raise RuntimeError(
			f"Command failed ({result.returncode}): {' '.join(command)}\n"
			f"{result.stderr.strip()}"
		)
	return result


def load_json(path: Path) -> dict:
	with path.open(encoding="utf-8") as handle:
		return json.load(handle)


def installed_system_packages() -> dict[str, str]:
	result = run(["pacman", "-Q"])
	packages = {}
	for line in result.stdout.splitlines():
		name, _, version = line.partition(" ")
		packages[name] = version
	return packages


def locate_package_archive(name: str, version: str) -> Path | None:
	cache_roots = [Path("/var/cache/pacman/pkg"), Path.home() / ".cache/yay"]
	candidates = []
	for root in cache_roots:
		if root.exists():
			candidates.extend(root.rglob(f"{name}-*.pkg.tar.*"))

	for candidate in candidates:
		metadata = run(
			["pacman", "-Qp", str(candidate)],
			check=False,
		)
		if metadata.returncode:
			continue
		fields = metadata.stdout.strip().split()
		if len(fields) == 2 and fields == [name, version]:
			return candidate
	return None


def create_flatpak_usb(destination: Path, refs: list[str]) -> None:
	command = [
		"flatpak", "create-usb", "--system", "--allow-partial",
		str(destination), *refs,
	]
	if os.geteuid() == 0:
		run(command)
		return

	# The configured Flathub remote and these apps are system-wide. Flatpak
	# needs administrator rights to create the USB/sideload repository.
	result = subprocess.run(["sudo", *command], check=False)
	if result.returncode:
		raise RuntimeError(
			"Flatpak artifact export needs administrator access. Run snapshot "
			"from a terminal so sudo can prompt, then retry."
		)
	result = subprocess.run(
		["sudo", "chown", "-R", f"{os.getuid()}:{os.getgid()}", str(destination)],
		check=False,
	)
	if result.returncode:
		raise RuntimeError(
			"Flatpak export succeeded, but could not return its temporary files "
			"to the current user. Run `sudo chown -R "
			f"{os.getuid()}:{os.getgid()} {destination}` and retry."
		)


def capture(output: Path) -> Path:
	manifest = load_json(MANIFEST)
	lock = load_json(LOCK)
	if manifest.get("schema_version") != 1 or lock.get("schema_version") != 1:
		raise RuntimeError("Unsupported packages.json or packages.lock.json schema.")

	expected_packages = {
		item["name"]: item for item in manifest["packages"]
	}
	locked_packages = lock.get("packages", {})
	if set(expected_packages) != set(locked_packages):
		raise RuntimeError("Package manifest and lock contain different package sets.")

	installed = installed_system_packages()
	for name, item in expected_packages.items():
		if item["manager"] == "system":
			expected = locked_packages[name].get("version")
			if installed.get(name) != expected:
				raise RuntimeError(
					f"{name} is {installed.get(name, 'not installed')}; lock expects {expected}."
				)

	with tempfile.TemporaryDirectory(prefix="teknolab-snapshot-") as temp:
		stage = Path(temp) / "baseline"
		system_dir = stage / "system"
		flatpak_dir = stage / "flatpak"
		system_dir.mkdir(parents=True)
		flatpak_dir.mkdir(parents=True)

		artifact_hashes = {}
		for name, item in expected_packages.items():
			if item["manager"] != "system":
				continue
			version = locked_packages[name]["version"]
			archive = locate_package_archive(name, version)
			if archive is None:
				cache_paths = [
					Path("/var/cache/pacman/pkg"),
					Path.home() / ".cache/yay",
				]
				existing_paths = ", ".join(
					str(path) for path in cache_paths if path.exists()
				) or "none"
				raise RuntimeError(
					f"No cached package archive matching {name} {version} was found "
					f"(searched: {existing_paths}). The software being installed does "
					"not guarantee its original package archive is cached. If the file "
					"is present, check that this user can read it; otherwise download or "
					"restore the exact archive into one of these cache locations."
				)
			destination = system_dir / archive.name
			shutil.copy2(archive, destination)
			artifact_hashes[str(destination.relative_to(stage))] = hashlib.sha256(
				destination.read_bytes()
			).hexdigest()

		flatpaks = [
			name for name, item in expected_packages.items()
			if item["manager"] == "flatpak"
		]
		for name in flatpaks:
			commit = run(["flatpak", "info", "--show-commit", name]).stdout.strip()
			expected = locked_packages[name].get("commit")
			if commit != expected:
				raise RuntimeError(
					f"{name} is at commit {commit}; lock expects {expected}."
				)
		if flatpaks:
			create_flatpak_usb(flatpak_dir, flatpaks)
			for path in sorted(flatpak_dir.rglob("*")):
				if path.is_file():
					artifact_hashes[str(path.relative_to(stage))] = hashlib.sha256(
						path.read_bytes()
					).hexdigest()

		snapshot_metadata = {
			"schema_version": 1,
			"packages": lock["packages"],
			"sha256": artifact_hashes,
			"note": "System package archives and Flatpak USB bundle export.",
		}
		(stage / "snapshot.json").write_text(
			json.dumps(snapshot_metadata, indent=2) + "\n", encoding="utf-8"
		)

		output.parent.mkdir(parents=True, exist_ok=True)
		with tarfile.open(output, "w:gz") as archive:
			archive.add(stage, arcname="baseline")

	print(f"Created {output}")
	print("Review the snapshot, then publish it with the separate `publish` command.")
	return output


def publish(bundle: Path, tag: str) -> None:
	if not bundle.is_file():
		raise RuntimeError(f"Snapshot bundle not found: {bundle}")
	assets = [bundle]
	if bundle.stat().st_size > MAX_RELEASE_ASSET_SIZE:
		assets = []
		with tempfile.TemporaryDirectory(prefix="teknolab-release-") as temp:
			part_size = MAX_RELEASE_ASSET_SIZE
			with bundle.open("rb") as source:
				index = 1
				while True:
					part = Path(temp) / f"{bundle.name}.part{index:03d}"
					remaining = part_size
					wrote = False
					with part.open("wb") as destination:
						while remaining:
							chunk = source.read(min(64 * 1024 * 1024, remaining))
							if not chunk:
								break
							destination.write(chunk)
							remaining -= len(chunk)
							wrote = True
					if not wrote:
						part.unlink()
						break
					assets.append(part)
					index += 1
					if remaining:
						break
			run([
				"gh", "release", "create", tag, *(str(asset) for asset in assets),
				"--title", f"TeknoLab package baseline {tag}",
				"--notes", (
					"Retained package artifacts for the approved TeknoLab baseline. "
					"Large snapshot archive is split into numbered parts; concatenate "
					"parts in order to reconstruct the .tar.gz bundle."
				),
			])
	else:
		run([
			"gh", "release", "create", tag, str(bundle),
			"--title", f"TeknoLab package baseline {tag}",
			"--notes", "Retained package artifacts for the approved TeknoLab baseline.",
		])
	print(f"Published {bundle} as GitHub Release {tag}.")


def main() -> int:
	parser = argparse.ArgumentParser(description=__doc__)
	subparsers = parser.add_subparsers(dest="command", required=True)
	capture_parser = subparsers.add_parser("capture", help="Capture artifacts from this machine")
	capture_parser.add_argument(
		"--output", type=Path, default=ROOT / "dist" / "teknolab-baseline.tar.gz"
	)
	publish_parser = subparsers.add_parser("publish", help="Upload a captured bundle to GitHub")
	publish_parser.add_argument("bundle", type=Path)
	publish_parser.add_argument("--tag", required=True)
	args = parser.parse_args()

	try:
		if args.command == "capture":
			capture(args.output.resolve())
		else:
			publish(args.bundle.resolve(), args.tag)
	except (OSError, RuntimeError, KeyError, ValueError) as error:
		print(f"Snapshot failed: {error}", file=sys.stderr)
		return 1
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
