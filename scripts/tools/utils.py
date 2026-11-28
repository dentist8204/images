import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from errors import AppError, UsageError, SchemaError
import schema

CONFIG_PATH       = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "prun"
DATA_PATH         = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "prun"
SETTINGS_FILENAME = "settings.json"

DEFAULTS = {
  "network": False,
  "reference": True,
  "uid": 1007,
  "pids-limit": 1024,
  "cpu-period": 100000,
  "cpu-quota": 400000,
  "memory-high": 3584,  # MiB
  "memory-max": 4096,   # MiB
  "device-iops": 16384,
  "device-bps": 256,    # MiB
  "nofile": 1024,
  "locks": 1024,
  "sigpending": 1024,
  "tag": "latest",
  "volumes": {
    "rw": [],
    "ro": [],
    "tmpfs": []
  },
  "env": []
}

schema.SETTINGS.validate("defaults", DEFAULTS)

def load_settings(container_name, required_settings):
  if not 1 <= len(container_name) <= 128:
    raise AppError("length of container name is not within [1,128]")
  # from https://specs.opencontainers.org/distribution-spec/#DISTRIBUTION-SPEC-27
  elif not re.fullmatch(r"[a-z0-9]+((\.|_|__|-+)[a-z0-9]+)*", container_name):
    raise AppError("container name is invalid")

  user_settings = load_json("user_settings", CONFIG_PATH / SETTINGS_FILENAME, schema.SETTINGS)
  context_path  = DATA_PATH / container_name

  container_settings = load_json("container_settings", context_path / SETTINGS_FILENAME, schema.SETTINGS)

  settings = { **DEFAULTS, **user_settings, **container_settings }

  missing_settings = { setting for setting in required_settings if setting not in settings }

  if missing_settings:
    raise AppError(f"settings missing from config files: {', '.join(sorted(missing_settings))}")

  settings = { setting: settings[setting] for setting in required_settings }

  if "volumes" in settings:
    sandbox_path = Path(settings["sandbox-path"], container_name).resolve()
    conflicts    = set()
    symlinks     = set()
    paths        = set()
    volumes      = {}

    for (label, defaults) in DEFAULTS["volumes"].items():
      current = (set(defaults) | set(user_settings.get("volumes", {}).get(label, [])) |
                 set(container_settings.get("volumes", {}).get(label, [])))

      current_paths = { sandbox_path / volume for volume in current }

      if label != "tmpfs":
        symlinks.update({ path for path in current_paths if path.is_symlink() })

      current_paths = { path.resolve() for path in current_paths }

      conflicts.update(paths & current_paths)
      paths.update(current_paths)
      volumes.update({ volume: label for volume in current })

    escapes = { path for path in paths if (path == sandbox_path or not path.is_relative_to(sandbox_path)) }

    if conflicts:
      raise AppError(f"duplicated volumes: {', '.join(sorted(map(str, conflicts)))}")
    elif escapes:
      raise AppError(f"volumes escaping {sandbox_path}: {', '.join(sorted(map(str, escapes)))}")
    elif symlinks:
      raise AppError(f"volumes that are symlinks: {', '.join(sorted(map(str, symlinks)))}")

    settings["volumes"] = sorted(volumes.items())

  if "env" in settings:
    settings["env"] = DEFAULTS["env"] + user_settings.get("env", []) + container_settings.get("env", [])

  settings["context-path"] = context_path

  return settings

def validate_data(name, data, schema_):
  try:
    schema_.validate(name, data)
  except SchemaError as e:
    raise AppError(f"schema-error: {e}")

def load_json(name, file_path, schema_):
  try:
    with open(file_path, "r", encoding="utf-8") as file_:
      try:
        json_data = json.load(file_)
      except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise AppError(f"{file_path}: {e}")
  except FileNotFoundError:
    json_data = {}

  validate_data(name, json_data, schema_)

  return json_data

def run_main(main, tool_name, required_binaries):
  try:
    try:
      missing_binaries = { binary for binary in required_binaries if not shutil.which(binary) }

      if missing_binaries:
        raise AppError(f"missing binaries: {', '.join(sorted(missing_binaries))}")

      main()
    except KeyboardInterrupt:
      raise AppError("interrupted")
  except (AppError, OSError, subprocess.CalledProcessError) as e:
    print(f"{tool_name}:", e, file=sys.stderr)
    sys.exit(1)
  except UsageError as e:
    print(f"usage: {tool_name}", e, file=sys.stderr)
    sys.exit(2)
