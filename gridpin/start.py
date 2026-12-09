# SPDX-License-Identifier: Apache-2.0
"""Start the HAOS GridPin app with the selected data source."""

import json
import os
import shutil
import stat
import subprocess  # nosec B404
import sys
from pathlib import Path
from typing import Any

ENGINE = os.environ.get("GRIDPIN_BIN", "/usr/local/bin/gridpin")
DATA = Path(os.environ.get("GRIDPIN_APP_DATA", "/data"))
CONFIG = Path(os.environ.get("GRIDPIN_APP_CONFIG", "/config"))
APP_USER = 65532


class SetupError(Exception):
    """The app cannot start with the current configuration or data."""


def run_engine(*args: str, timeout: int = 60) -> str:
    # Pass arguments directly to the GridPin executable.
    completed = subprocess.run(  # nosec B603
        [ENGINE, *args], stdout=subprocess.PIPE, text=True, check=True, timeout=timeout
    )
    return completed.stdout.strip()


def claim_sheet_cache(cache: Path) -> None:
    # Supervisor restore can recreate the managed cache as root with mode 0700.
    for _, _, files, directory_fd in os.fwalk(cache, follow_symlinks=False):
        directory = os.fstat(directory_fd)
        if (directory.st_uid, directory.st_gid) != (APP_USER, APP_USER):
            os.fchown(directory_fd, APP_USER, APP_USER)
        for name in files:
            entry = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
            if stat.S_ISREG(entry.st_mode) and (entry.st_uid, entry.st_gid) != (APP_USER, APP_USER):
                os.chown(name, APP_USER, APP_USER, dir_fd=directory_fd, follow_symlinks=False)


def prepare_user(cache: Path | None) -> None:
    if cache is not None:
        if cache.is_symlink():
            raise SetupError(f"Expected a regular directory at {cache}.")
        cache.mkdir(mode=0o750, exist_ok=True)
    if os.getuid() == 0:
        if cache is not None:
            claim_sheet_cache(cache)
        os.setgroups([])
        os.setgid(APP_USER)
        os.setuid(APP_USER)
    os.environ.pop("SUPERVISOR_TOKEN", None)


def use_custom_file() -> list[str]:
    sheet = CONFIG / "sheet.bin"
    if sheet.is_symlink() or not sheet.is_file() or not os.access(sheet, os.R_OK):
        raise SetupError("Put a readable GridPin address file at app_configs/<APP_ID>/sheet.bin.")
    try:
        metadata = json.loads(run_engine("meta", "--json", str(sheet)))
    except subprocess.CalledProcessError as error:
        raise SetupError("Could not open sheet.bin with this GridPin engine. Check its format and version.") from error
    if metadata.get("layer", "addresses") != "addresses":
        raise SetupError("Own GridPin file mode requires a GridPin address index.")
    print("Using the local sheet.bin address index.", flush=True)
    return [str(sheet)]


def use_community_data(countries: object, cache: Path) -> list[str]:
    if not isinstance(countries, dict) or any(type(value) is not bool for value in countries.values()):
        raise SetupError("Country settings must be on/off switches.")
    selected = sorted(code for code, enabled in countries.items() if enabled)
    if not selected:
        raise SetupError("Enable at least one country in Configuration, then restart GridPin.")

    os.environ["GRIDPIN_HOME"] = str(cache)
    catalogue = {item["code"]: item for item in json.loads(run_engine("sheets", "list", "--json"))}
    for code in selected:
        if code not in catalogue:
            raise SetupError(f"Unsupported country: {code}")

    needed = sum(catalogue[code]["size"] for code in selected if not catalogue[code]["downloaded"])
    if needed and shutil.disk_usage(cache).free < needed:
        raise SetupError(f"Insufficient disk space for selected countries. At least {needed:,} bytes are needed.")

    sheets = []
    for code in selected:
        print(f"Checking {code.upper()} ({catalogue[code]['size'] / 1e6:.0f} MB)", flush=True)
        try:
            sheet = run_engine("sheets", "fetch", code, timeout=1800)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            raise SetupError(f"Could not prepare country {code.upper()}. Check the preceding log and retry.") from error
        sheets.append(sheet)
        print(f"Country {code.upper()} is ready.", flush=True)
    return sheets


def main() -> None:
    options: Any = json.loads((DATA / "options.json").read_text(encoding="utf-8"))
    if not isinstance(options, dict):
        raise SetupError("Home Assistant options must be a JSON object.")
    source = options.get("source", "community")
    if source == "custom":
        prepare_user(None)
        sheets = use_custom_file()
    elif source == "community":
        cache = DATA / "sheets"
        prepare_user(cache)
        sheets = use_community_data(options.get("countries", {}), cache)
    else:
        raise SetupError("Select Community datasets or Own GridPin file in Configuration.")

    command = [ENGINE, "serve", sheets[0]]
    if len(sheets) > 1:
        command.extend(("--sheets", ",".join(sheets[1:])))
    # The Supervisor's internal network reaches port 8080 without publishing it on the host.
    command.extend(("--host", "0.0.0.0", "--port", "8080"))  # nosec B104
    os.execv(ENGINE, command)  # nosec B606


if __name__ == "__main__":
    try:
        main()
    except (SetupError, OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"GridPin setup failed: {error}")
