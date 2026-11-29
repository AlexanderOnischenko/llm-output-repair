"""Exercise an installed wheel or sdist outside the repository."""

import json
from importlib import metadata, util
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    import llm_output_repair as repair_pkg
    from pydantic import BaseModel

    distribution = metadata.distribution("structured-output-repair")
    package_path = Path(repair_pkg.__file__).resolve()
    assert package_path.is_relative_to(Path(sys.prefix).resolve()), package_path
    assert repair_pkg.__version__ == distribution.version
    assert util.find_spec("fetchgraph") is None
    assert util.find_spec("json_repair") is None

    directory = Path.cwd()
    assert list(directory.iterdir()) == []
    assert repair_pkg.repair('Result:\n{"items": [1,,2,], "ok": true}') == {
        "items": [1, 2], "ok": True,
    }
    assert repair_pkg.repair_json('Prose {"ok":true}') == {"ok": True}
    assert repair_pkg.repair("[1,2]", policy="strict") == [1, 2]
    assert repair_pkg.repair("ok: true", format="yaml") == {"ok": True}
    class Example(BaseModel):
        value: int

    yaml_text = repair_pkg.dump_yaml(Example(value=7))
    assert repair_pkg.repair_yaml(yaml_text, policy="strict") == {"value": 7}
    assert list(directory.iterdir()) == []

    cli = Path(sys.executable).with_name("llm-repair")
    with TemporaryDirectory(dir=directory) as temp:
        recorder = repair_pkg.CrashRecorder(Path(temp) / "dumps")
        try:
            repair_pkg.repair('{"unfinished":', recorder=recorder)
        except ValueError:
            pass
        else:
            raise AssertionError("Expected SAFE to reject incomplete input")

        dump, = recorder.directory.glob("*.json")
        assert json.loads(dump.read_text())["library_version"] == distribution.version
        replay = subprocess.run([cli, "replay", dump], capture_output=True, text=True, check=False)
        assert replay.returncode == 1, replay.returncode
        assert json.loads(replay.stdout)["status"] == "rejected"
        corpus = Path(temp) / "corpus"
        subprocess.run(
            [cli, "promote", dump, "--corpus", corpus, "--bucket", "fixed",
             "--expect-error", "ValueError"],
            capture_output=True, check=True,
        )
        result = subprocess.check_output(
            [cli, "verify", "--corpus", corpus, "--bucket", "fixed"], text=True
        )
        assert json.loads(result.splitlines()[-1]) == {"total": 1, "passed": 1, "failed": 0}
    print(f"Installed {distribution.metadata['Name']} {distribution.version} API and CLI passed")


if __name__ == "__main__":
    main()
