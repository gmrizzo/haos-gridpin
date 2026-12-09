import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class StartupTest(unittest.TestCase):
    launcher = Path(__file__).resolve().parents[1] / "gridpin/start.py"

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.data = self.root / "data"
        self.config = self.root / "config"
        self.data.mkdir()
        self.config.mkdir()
        self.options = self.data / "options.json"
        self.requests = self.root / "engine-requests.jsonl"
        self.engine = self.root / "gridpin"
        self.engine.write_text(f"#!{sys.executable}\n" + """
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
home = Path(os.environ.get('GRIDPIN_HOME', '.'))
with open(os.environ['TEST_REQUESTS'], 'a', encoding='utf-8') as log:
    print(json.dumps(args), file=log)
if args == ['sheets', 'list', '--json']:
    size = int(os.environ.get('TEST_SHEET_SIZE', '1'))
    print(json.dumps([{'code': cc, 'name': cc, 'size': size, 'downloaded': False}
                      for cc in ['de', 'nl', 'fr']]))
elif args[:2] == ['sheets', 'fetch']:
    if os.environ.get('TEST_FETCH_ERROR') == args[2]:
        sys.exit('download interrupted')
    path = home / f'{args[2]}.bin'
    path.write_bytes(b'X')
    print(path)
elif args[0] == 'meta':
    if Path(args[2]).read_bytes() == b'corrupt':
        sys.exit('index format not supported')
    layer = 'poi' if Path(args[2]).read_bytes() == b'places' else 'addresses'
    print(json.dumps({'layer': layer}))
elif args[0] != 'serve':
    sys.exit('unexpected engine command')
""", encoding="utf-8")
        self.engine.chmod(0o755)

    def launch(self, options: object, **overrides: str) -> subprocess.CompletedProcess[str]:
        self.options.write_text(json.dumps(options), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(self.launcher)],
            env={**os.environ, "GRIDPIN_APP_DATA": str(self.data),
                 "GRIDPIN_APP_CONFIG": str(self.config), "GRIDPIN_BIN": str(self.engine),
                 "TEST_REQUESTS": str(self.requests), **overrides},
            capture_output=True, text=True, timeout=15, check=False,
        )

    def engine_requests(self) -> list[list[str]]:
        if not self.requests.exists():
            return []
        return [json.loads(line) for line in self.requests.read_text().splitlines()]

    def test_selects_two_countries_without_loading_the_third(self) -> None:
        result = self.launch({"source": "community", "countries": {"de": True, "nl": True, "fr": False}})
        self.assertEqual(result.returncode, 0, result.stderr)
        commands = self.engine_requests()
        self.assertEqual(commands[1:3], [["sheets", "fetch", "de"], ["sheets", "fetch", "nl"]])
        self.assertEqual(commands[3], ["serve", str(self.data / "sheets/de.bin"),
                                      "--sheets", str(self.data / "sheets/nl.bin"),
                                      "--host", "0.0.0.0", "--port", "8080"])

    def test_empty_selection_fails_with_setup_instructions(self) -> None:
        result = self.launch({"source": "community", "countries": {"de": False}})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Enable at least one country", result.stderr)
        self.assertEqual(self.engine_requests(), [])

    def test_unknown_country_fails_before_download(self) -> None:
        result = self.launch({"source": "community", "countries": {"dk": True}})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unsupported country: dk", result.stderr)
        self.assertEqual(self.engine_requests(), [["sheets", "list", "--json"]])

    def test_interrupted_download_preserves_a_previously_verified_file(self) -> None:
        result = self.launch({"source": "community", "countries": {"de": True, "nl": True}}, TEST_FETCH_ERROR="nl")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Could not prepare country NL", result.stderr)
        self.assertEqual((self.data / "sheets/de.bin").read_bytes(), b"X")
        self.assertFalse(any(args[0] == "serve" for args in self.engine_requests()))

    def test_not_enough_space_does_not_start_a_download(self) -> None:
        result = self.launch({"countries": {"de": True}}, TEST_SHEET_SIZE=str(10**18))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Insufficient disk space", result.stderr)
        self.assertEqual(self.engine_requests(), [["sheets", "list", "--json"]])

    def test_custom_source_only_loads_the_local_file(self) -> None:
        custom = self.config / "sheet.bin"
        custom.write_bytes(b"valid")
        result = self.launch({"source": "custom", "countries": {"de": True, "nl": True}})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.engine_requests(), [["meta", "--json", str(custom)],
                                                 ["serve", str(custom), "--host", "0.0.0.0", "--port", "8080"]])

    def test_missing_custom_file_fails_with_expected_filename(self) -> None:
        result = self.launch({"source": "custom"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("app_configs/<APP_ID>/sheet.bin", result.stderr)
        self.assertEqual(self.engine_requests(), [])

    def test_invalid_custom_file_reports_engine_error(self) -> None:
        (self.config / "sheet.bin").write_bytes(b"corrupt")
        result = self.launch({"source": "custom"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("index format not supported", result.stderr)
        self.assertEqual(len(self.engine_requests()), 1)

    def test_places_only_file_is_rejected(self) -> None:
        (self.config / "sheet.bin").write_bytes(b"places")
        result = self.launch({"source": "custom"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires a GridPin address index", result.stderr)
        self.assertEqual(len(self.engine_requests()), 1)


if __name__ == "__main__":
    unittest.main()
