"""Check the two distribution archives before testing or publishing them."""

import argparse
from email.parser import BytesParser
from pathlib import Path, PurePosixPath
import tarfile
from zipfile import ZipFile


NAME = "structured-output-repair"
ARCHIVE_NAME = NAME.replace("-", "_")
PACKAGE = "llm_output_repair"


def metadata(data):
    return BytesParser().parsebytes(data)


def check_wheel(path):
    with ZipFile(path) as wheel:
        names = [name for name in wheel.namelist() if not name.endswith("/")]
        info, = [name for name in names if name.endswith(".dist-info/METADATA")]
        root = info.rsplit("/", 1)[0]
        headers = metadata(wheel.read(info))
        licenses = {f"{root}/licenses/{file}" for file in headers.get_all("License-File", [])}
        allowed = {info, f"{root}/WHEEL", f"{root}/RECORD", f"{root}/top_level.txt",
                   f"{root}/entry_points.txt"} | licenses
        modules = {}
        for name in names:
            relative = PurePosixPath(name)
            if relative.parts == (PACKAGE, relative.name) and relative.suffix == ".py":
                modules[name] = wheel.read(name)
            elif name not in allowed:
                raise ValueError(f"Unexpected wheel member: {name}")
        if f"{PACKAGE}/_version.py" not in modules:
            raise ValueError("Wheel lacks the package version source")
        return headers, modules, {name.rsplit("/", 1)[-1]: wheel.read(name) for name in licenses}


def check_sdist(path, version, modules, licenses):
    prefix = f"{ARCHIVE_NAME}-{version}"
    expected = {f"src/{name}": blob for name, blob in modules.items()} | licenses
    required = {"pyproject.toml", "README.md", "CHANGELOG.md", "examples/quickstart.py"}
    top = required | set(expected) | {"MANIFEST.in", "PKG-INFO", "setup.cfg"}
    generated = {
        "PKG-INFO", "SOURCES.txt", "dependency_links.txt",
        "entry_points.txt", "requires.txt", "top_level.txt",
    }
    with tarfile.open(path, "r:gz") as sdist:
        files = {}
        for member in sdist.getmembers():
            if member.isdir():
                continue
            if not member.isfile() or not member.name.startswith(prefix + "/"):
                raise ValueError(f"Unexpected source archive member: {member.name}")
            name = member.name.removeprefix(prefix + "/")
            relative = PurePosixPath(name)
            is_test = relative.parts == ("tests", relative.name) and relative.name.startswith("test_")
            is_metadata = name.startswith(f"src/{ARCHIVE_NAME}.egg-info/") and relative.name in generated
            if name not in top and not (is_test and relative.suffix == ".py") and not is_metadata:
                raise ValueError(f"Unexpected source archive file: {name}")
            if name in files:
                raise ValueError(f"Duplicate source archive file: {name}")
            with sdist.extractfile(member) as stream:
                files[name] = stream.read()
    if not required <= files.keys() or any(files.get(name) != blob for name, blob in expected.items()):
        raise ValueError("Source archive lacks required files or differs from the wheel")
    return metadata(files["PKG-INFO"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dist", type=Path)
    parser.add_argument("--release-tag", default="")
    args = parser.parse_args()
    wheel, = args.dist.glob("*.whl")
    sdist, = args.dist.glob("*.tar.gz")
    if set(args.dist.iterdir()) != {wheel, sdist}:
        raise ValueError("Expected only a wheel and a source distribution")
    headers, modules, licenses = check_wheel(wheel)
    version = headers["Version"]
    source = check_sdist(sdist, version, modules, licenses)
    for key in ("Name", "Version", "Requires-Python", "License-Expression"):
        if headers[key] != source[key]:
            raise ValueError(f"Distribution metadata differs for {key}")
    if headers["Name"] != NAME:
        raise ValueError("Unexpected distribution name")
    if headers["License-Expression"] != "MIT" or any(
        not licenses.get(name, b"").strip() for name in ("LICENSE", "NOTICE")
    ):
        raise ValueError("The distribution must include MIT metadata, LICENSE and NOTICE")
    if args.release_tag and args.release_tag != f"v{version}":
        raise ValueError("Release tag does not match distribution version")
    print(f"{NAME} {version}: wheel and source archive checked")


if __name__ == "__main__":
    main()
