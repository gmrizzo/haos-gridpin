# Release procedure

The intended repository is `https://github.com/gmrizzo/haos-gridpin`. Its public installation URL omits `.git` and yields the app ID `f5427031_gridpin`. Keep this URL stable so Home Assistant recognises existing installs and backups.

## Local checks

```bash
python3 -m unittest discover -s tests -v
docker buildx build --platform linux/amd64 --load -t haos-gridpin:test-amd64 gridpin
docker buildx build --platform linux/arm64 --load -t haos-gridpin:test-arm64 gridpin
python3 tests/smoke_image.py haos-gridpin:test-amd64 linux/amd64
python3 tests/smoke_image.py haos-gridpin:test-arm64 linux/arm64
```

The Docker tests use temporary containers and volumes, download the public Germany and Netherlands datasets, repeat those queries with the network disabled and test a locally generated address index. A native or emulated runner is needed for each architecture. For the first release, also test installation, configuration, an app restart and backup restore on a disposable HAOS instance. A local app build from `/local_apps/gridpin` uses a copy of the app folder with its `image` setting removed.

## Publish after approval

1. Review the code and push it to the supplied GitHub repository only when publication work is authorised. For a first release, stage the source privately until the package is ready for public installs. For a subsequent release, put the version bump on a release branch so the public default branch still points to a download that exists.
2. Update the version in `gridpin/config.yaml` and the app changelog. Run **Publish app image** manually from the reviewed ref with that version. It reruns both architecture tests and pushes `ghcr.io/gmrizzo/haos-gridpin:<version>` only from the intended repository. The workflow token supplies the GHCR credentials.
3. For the first release, set the package visibility to public under the package settings in GitHub. Verify an anonymous pull on both architectures. Make the repository public or promote the version to its public default branch only after the image is available. Keep older version tags for restoring backups.
4. On HAOS, confirm the repository badge adds the published repository, the app-page link opens the listing and the app installs and starts. Then create the matching GitHub release from the changelog.

## Dependency updates

Dependabot checks Docker images and GitHub Actions weekly once its configuration is on GitHub’s default branch. For a GridPin engine update, change the AMD64 engine tag and digest together with the ARM64 archive URL and checksum from the same upstream release. Check the available country codes and adjust the app switches and translations if needed. CI rejects mismatched upstream versions. Run both data-source tests before releasing a dependency update.
