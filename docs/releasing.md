# Publishing a version on PyPI

A published version is public and permanent: PyPI never accepts a changed file under a version that was already used. To change the app, publish a new version. `pip install --upgrade h1explorer` then gets it.

## Once, by the owner of the project
1. Make an account on [pypi.org](https://pypi.org/account/register/) and turn on two-factor authentication.
2. In your PyPI account open "Publishing" and add a pending publisher for GitHub: project `h1explorer`, owner `Saumyag30`, repository `H1-Explorer`, workflow `release.yml` (not `.yaml`), environment `pypi`. This does not reserve the name; the first release does.
3. On GitHub open Settings, Environments, make an environment named `pypi` and add yourself under "Required reviewers". Without this a tag publishes without asking.

## Every version
1. Change `__version__` in `src/h1explorer/__init__.py` and `version` in `CITATION.cff`, and merge.
2. On GitHub open Releases, "Draft a new release", type the new tag, for example `v0.1.1`, with `main` as the target, and publish it.
3. GitHub builds the package, tests it on Windows and Linux, and waits. Approve the `pypi` step on the Actions page to publish.

If a published version turns out to be broken, "yank" it on PyPI, so that pip stops choosing it, and publish the next one.
