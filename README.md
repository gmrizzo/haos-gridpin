# GridPin for Home Assistant OS

Run the [GridPin](https://gridpin.dev/) geocoder as a Home Assistant OS app on AMD64 or ARM64. Choose one or more Community country datasets, or supply your own GridPin address index. Address lookups run locally after the datasets are available.

## Install

[![Add the GridPin repository to Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fgmrizzo%2Fhaos-gridpin)

After adding the repository, open [GridPin in the App store](https://my.home-assistant.io/redirect/supervisor_app/?app=f5427031_gridpin) and select **Install**. Choose a data source in **Configuration**, save, then start the app. You can also add `https://github.com/gmrizzo/haos-gridpin` through the App store’s repository menu.

| Data source | Setup |
|---|---|
| `community` | Enable one or more countries. The first start downloads and verifies only the selected datasets. |
| `custom` | Copy your GridPin address index to `app_configs/f5427031_gridpin/sheet.bin` and start the app. |

See the [app documentation](gridpin/DOCS.md) for country sizes, local API examples, file replacement, backups and migrations from a local app.

## Project

- [Release procedure](RELEASING.md)
- [Licence](LICENSE) and [upstream attributions](ATTRIBUTIONS.md)

This is a community packaging project for the [GridPin engine](https://github.com/gridpin/gridpin).
