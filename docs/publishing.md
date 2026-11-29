# Outputmend beta publication

The release candidate uses the distribution name `outputmend` and the
version `0.3.0b1`. The import is `llm_output_repair` and the CLI is
`llm-repair`. A PyPI JSON or Simple API 404 is evidence that a project was
absent at lookup time. It provides no reservation. Use the normalized name
when rechecking. [PyPA name normalization](https://packaging.python.org/en/latest/specifications/name-normalization/)

## Owner prerequisites

1. Confirm the right to redistribute the Backplane-derived code and decide on
   the license. The repository's `NOTICE` traces the standalone extraction.
   If the owner approves MIT, add the approved text with real copyright
   notices as `LICENSE`. Set `license = "MIT"` and
   `license-files = ["LICENSE", "NOTICE"]` under `[project]`. Preserve any
   additional required notices. The publish workflow checks the license
   expression and the packaged license text. [PyPA metadata specification](https://packaging.python.org/en/latest/specifications/pyproject-toml/#license)
2. Confirm [the `outputmend` index endpoint](https://pypi.org/simple/outputmend/)
   still has the expected project state. For a new project, add a
   [pending Trusted Publisher](https://pypi.org/manage/account/publishing/).
   Enter these exact fields:

   | Field | Value |
   | --- | --- |
   | PyPI project | `outputmend` |
   | GitHub owner | `AlexanderOnischenko` |
   | Repository | `llm-output-repair` |
   | Workflow filename | `pypi-publish.yml` |
   | Environment | `pypi` |

   Set up the matching GitHub environment. Restrict deployments to release
   tags and protect approval with a required reviewer where available.
   The pending publisher creates the project on its first successful upload.
   [PyPI first publication](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)

## Build and verify locally

From a clean checkout of the intended release commit:

```sh
python -m venv /tmp/outputmend-build
/tmp/outputmend-build/bin/python -m pip install build twine
/tmp/outputmend-build/bin/python -m build --outdir dist
/tmp/outputmend-build/bin/python -m twine check --strict dist/*
/tmp/outputmend-build/bin/python scripts/check_distributions.py dist
```

To test against the intended tag and enforce the release licensing gate:

```sh
/tmp/outputmend-build/bin/python scripts/check_distributions.py dist --release-tag v0.3.0b1
```

Use a fresh environment for each archive. From an empty working directory,
install by absolute path, run `pip check`, then run
`python -I /path/to/checkout/scripts/smoke_installed.py` and
`python -I /path/to/checkout/examples/quickstart.py`. This exercises the
installed import, metadata, diagnostics and CLI.

## Publish and confirm

Review and integrate the signed-off commit through the project's normal
review process. Create the release tag on that exact commit and push it:

```sh
git tag -a v0.3.0b1 <approved-commit> -m 'Outputmend 0.3.0b1'
git push origin refs/tags/v0.3.0b1
```

On a tag push, `pypi-publish.yml` builds from the tagged commit and waits for
the Python 3.11–3.13 matrix to install and test that same wheel and sdist.
The publishing job downloads the recorded artifacts, rechecks their SHA-256
sums and uploads through PyPI Trusted Publishing. Only that job has
`id-token: write`. CI uses no PyPI credentials.
[PyPA release workflow example](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/)

The final workflow job reinstalls the exact version from PyPI into a clean
environment and verifies its API and CLI. Treat the release as complete after
that check passes. For independent verification, repeat the checks from an
empty directory using the pinned PyPI installation command from the README.
