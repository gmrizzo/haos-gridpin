# GridPin documentation

## Choose a data source

Open the GridPin app’s **Configuration** tab. Select `community` or `custom`, save, then start or restart the app. One data source is active at a time.

### Community datasets

Enable only the countries you need. The initial selection is empty. A first start needs internet access to download the enabled datasets from `dl.gridpin.dev`. The bundled GridPin CLI checks each file against the pinned release checksums and reuses a verified file on subsequent starts. The app log shows which countries are ready and reports download errors.

| Country | Code | Approximate size |
|---|---|---:|
| Australia | `au` | 130 MB |
| Belgium | `be` | 62 MB |
| Brazil | `br` | 677 MB |
| Canada | `ca` | 183 MB |
| Czechia | `cz` | 52 MB |
| France | `fr` | 365 MB |
| Germany | `de` | 256 MB |
| Italy | `it` | 247 MB |
| Mexico | `mx` | 156 MB |
| Netherlands | `nl` | 103 MB |
| New Zealand | `nz` | 29 MB |
| Poland | `pl` | 106 MB |
| Serbia | `rs` | 32 MB |
| Spain | `es` | 185 MB |
| United States | `us` | 1.45 GB |

Country switches control which files GridPin serves. Downloaded files remain in persistent storage for reuse. Files from an older upstream data release also remain available to that release. Allow additional disk space when upgrading or replacing a file. [Upstream country coverage](https://gridpin.dev/countries)

### Your own GridPin file

1. Stop the app before replacing an existing file.
2. With a local file manager such as Studio Code Server or Samba, copy a compatible GridPin **address index** to `app_configs/f5427031_gridpin/sheet.bin`. A locally installed development copy uses `app_configs/local_gridpin/sheet.bin`. Make the file readable by GridPin.
3. Set **Data source** to `custom`, save and start the app. It opens `/config/sheet.bin` read-only. This mode requires no country dataset downloads.

Use the GridPin release bundled with the app to build a new index. The `.bin` must be a GridPin address index. The app log reports files that are missing, have an incompatible format or are marked as layers such as points of interest. [GridPin CLI reference](https://gridpin.dev/cli)

## Query the local API

The repository app listens at `http://f5427031-gridpin:8080` on the Home Assistant app network. For example, from a client on that network:

```bash
curl --fail 'http://f5427031-gridpin:8080/health'
curl --fail 'http://f5427031-gridpin:8080/v1/reverse?lat=52.3728&lon=4.8936&k=1'
```

The latter queries a public point in Amsterdam and returns its nearest indexed address when the Netherlands dataset is active. The response includes street, town and distance in metres. Apply a distance limit suitable for the automation when using nearest-address results.

If migrating from `local_gridpin`, install the repository app alongside the old one, configure it and check `/health`. Point the existing client from `local-gridpin` to `f5427031-gridpin`. Switch the client back to the original hostname to roll back.

## Backup and recovery

Include the GridPin app in Home Assistant backups to retain the selected settings, downloaded datasets and the app’s configuration folder, including its `sheet.bin`. Partial downloads are excluded. The Supervisor needs access to the matching GHCR image if it must pull the image for a restore on a fresh HAOS installation. After restoring, check the selected data source and the local `/health` endpoint.
