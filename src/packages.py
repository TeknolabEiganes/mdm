from enum import Enum
import json
import os
from typing import Optional


class Manager(Enum):
	System = 1
	Flatpak = 2


class DesktopEntry(object):

	def __init__(
		self,
		name: str,
		comment: str,
		icon: str,
		terminal: bool = False,
		type: str = "Application",
		startup_notify: bool = False,
		required: bool = False,
		categories: list[str] = [],
	):
		self.name = name
		self.comment = comment
		self.icon = icon
		self.terminal = terminal
		self.type = type
		self.startup_notify = startup_notify

		self.required = required
		self.categories = categories


class Package(object):

	def __init__(
		self,
		name: str,
		version: Optional[str] = None,
		manager: Manager = Manager.System,
		desktop_entry: DesktopEntry = DesktopEntry(
			name="",
			comment="",
			icon="",
		),
	):
		self.name = name
		self.manager = manager
		self.version = version
		self.desktop_entry = desktop_entry


def load_packages(path: Optional[str] = None) -> list[Package]:
	if path is None:
		path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "packages.json")

	with open(path, encoding="utf-8") as manifest:
		data = json.load(manifest)

	if data.get("schema_version") != 1 or not isinstance(data.get("packages"), list):
		raise ValueError(f"Unsupported or invalid package manifest: {path}")

	packages = []
	for item in data["packages"]:
		manager_name = item.get("manager")
		managers = {"system": Manager.System, "flatpak": Manager.Flatpak}
		if manager_name not in managers or not isinstance(item.get("name"), str):
			raise ValueError(f"Invalid package entry in manifest: {item!r}")

		entry_data = item.get("desktop_entry", {})
		desktop_entry = DesktopEntry(
			name=entry_data.get("name", ""),
			comment=entry_data.get("comment", ""),
			icon=entry_data.get("icon", ""),
			terminal=entry_data.get("terminal", False),
			type=entry_data.get("type", "Application"),
			startup_notify=entry_data.get("startup_notify", False),
			required=entry_data.get("required", False),
			categories=entry_data.get("categories", []),
		)
		packages.append(Package(
			item["name"],
			version=item.get("version"),
			manager=managers[manager_name],
			desktop_entry=desktop_entry,
		))

	return packages
