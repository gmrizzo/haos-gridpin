"""Exercise the built app image with Supervisor-style volumes and the real engine."""

import argparse
import json
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

FIXTURE = (
    "nom_voie_norm,code_insee,nom_commune_norm,code_postal,numero,rep,lon,lat,nom_voie,nom_commune\n"
    "example street,001,example town,10000,1,,4.8936,52.3728,Example Street,Example Town\n"
)


def docker(*args: str, data: str | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", *args], input=data, capture_output=True, text=True, timeout=300, check=check
    )


@contextmanager
def volume() -> Iterator[str]:
    name = docker("volume", "create").stdout.strip()
    try:
        yield name
    finally:
        docker("volume", "rm", name)


@contextmanager
def app(image: str, platform: str, *args: str) -> Iterator[str]:
    container = docker("run", "--detach", "--platform", platform, *args, image).stdout.strip()
    try:
        yield container
    except Exception:
        logs = docker("logs", container, check=False)
        print(logs.stdout + logs.stderr, end="")
        raise
    finally:
        docker("rm", "-f", container)


def request(container: str, path: str) -> Any:
    result = docker("exec", container, "curl", "--fail", "--silent", "--show-error", "--max-time", "4",
                    f"http://127.0.0.1:8080{path}")
    return json.loads(result.stdout)


def health(container: str, seconds: int) -> Any:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            data = request(container, "/health")
            if data["status"] == "ok":
                return data
        except subprocess.CalledProcessError:
            if docker("inspect", "--format", "{{.State.Running}}", container).stdout.strip() == "false":
                raise RuntimeError("GridPin exited before reporting readiness.") from None
        time.sleep(1)
    raise TimeoutError("GridPin did not become ready in time.")


def assert_address(container: str, lat: float, lon: float, street: str, town: str) -> None:
    response = request(container, f"/v1/reverse?lat={lat}&lon={lon}&k=1")
    result = response["results"][0]
    if (result["street"], result["commune"]) != (street, town) or result["distance_m"] > 100:
        raise AssertionError(f"Unexpected address result: {response}")


def options(image: str, platform: str, data_volume: str, selection: dict[str, Any]) -> None:
    docker("run", "--rm", "--interactive", "--network", "none", "--platform", platform,
           "-v", f"{data_volume}:/data", "--entrypoint", "python3", image, "-c",
           "from pathlib import Path; import sys; Path('/data/options.json').write_text(sys.stdin.read())",
           data=json.dumps(selection))


def test_community(image: str, platform: str, data_volume: str) -> None:
    options(image, platform, data_volume, {"source": "community", "countries": {"de": True, "nl": True, "fr": False}})
    for offline in (False, True):
        network = ("--network", "none") if offline else ()
        with app(image, platform, *network, "-v", f"{data_volume}:/data") as container:
            data = health(container, 45 if offline else 250)
            if {sheet["country"] for sheet in data["sheets"]} != {"de", "nl"}:
                raise AssertionError(f"Unexpected selection: {data}")
            assert_address(container, 53.5504, 9.9926, "Rathausmarkt", "Hamburg")
            assert_address(container, 52.3728, 4.8936, "Dam", "Amsterdam")
            result = request(container, "/v1/reverse?lat=55.6759&lon=12.5655&k=1")
            if result["results"]:
                raise AssertionError("Copenhagen matched the Germany/Netherlands datasets.")
        if not offline:
            # Supervisor restore can recreate the cache tree as root with mode 0700.
            docker("run", "--rm", "--network", "none", "--platform", platform,
                   "-v", f"{data_volume}:/data", "--entrypoint", "sh", image, "-ec",
                   "chown -R 0:0 /data/sheets; find /data/sheets -type d -exec chmod 700 {} +")
    print("Community download, two countries and simulated offline restore passed.", flush=True)


def test_custom(image: str, platform: str, data_volume: str) -> None:
    options(image, platform, data_volume, {"source": "custom", "countries": {"de": True, "nl": True}})
    with volume() as config_volume:
        mounted_config = ("-v", f"{config_volume}:/config")
        docker("run", "--rm", "--interactive", "--network", "none", "--platform", platform, *mounted_config,
               "--entrypoint", "python3", image, "-c",
               "import pathlib, subprocess, sys; "
               "pathlib.Path('/tmp/fixture.csv').write_text(sys.stdin.read()); "
               "subprocess.run(['/usr/local/bin/gridpin', 'build', '/tmp/fixture.csv', '/config/sheet.bin'], check=True)",
               data=FIXTURE)
        with app(image, platform, "--network", "none", "-v", f"{data_volume}:/data",
                 "-v", f"{config_volume}:/config:ro") as container:
            health(container, 45)
            assert_address(container, 52.3728, 4.8936, "Example Street", "Example Town")
            if "\nUid:\t65532\t" not in docker("exec", container, "cat", "/proc/1/status").stdout:
                raise AssertionError("The GridPin server did not drop root privileges.")
    print("Own GridPin file, offline query and unprivileged server passed.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", help="Local GridPin app image")
    parser.add_argument("platform", choices=("linux/amd64", "linux/arm64"))
    args = parser.parse_args()
    with volume() as data_volume:
        test_community(args.image, args.platform, data_volume)
        test_custom(args.image, args.platform, data_volume)


if __name__ == "__main__":
    main()
