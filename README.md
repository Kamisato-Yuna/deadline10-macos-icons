# Deadline 10 macOS Retina Icon Pack

**Bring Deadline 10 into focus on Retina.** Sharper icons, cleaner controls, and an update path you can replay.

High-resolution app and Dock icons, vector Qt resource icons, and focused HiDPI fixes for the Deadline 10 macOS client.

<p align="center"><img src="docs/images/icons.png" alt="Toolbar and menu icons: stock bitmaps beside crisp vector replacements at 2x Retina" width="720"></p>

<p align="center">
  <a href="https://github.com/Kamisato-Yuna/deadline10-macos-icons"><img alt="Platform: macOS" src="https://img.shields.io/badge/platform-macOS-111111?logo=apple&amp;logoColor=white"></a>
  <a href="https://github.com/Kamisato-Yuna/deadline10-macos-icons"><img alt="Deadline 10" src="https://img.shields.io/badge/Deadline-10-3454D1"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
</p>

## Quick start

```sh
git clone https://github.com/Kamisato-Yuna/deadline10-macos-icons.git
cd deadline10-macos-icons
sudo sh install.sh
```

macOS only. The installer needs administrator privileges for the default client location.

## At a glance

| What | How |
|---|---|
| Target | Deadline 10 client on macOS |
| Contents | App icons, named Qt resource replacements, and a PyQt runtime fix |
| Reference client | Qt 5.12 · PyQt5 5.14.2 · Python 3.10 |
| Install | `sudo sh install.sh` |
| Undo | `sudo sh revert.sh` restores the newest timestamped backup |

**Contents:** [Highlights](#highlights) · [Before and after](#before-and-after) · [Verify](#verify) · [Revert](#revert) · [Client updates](#client-updates) · [Compatibility](#compatibility) · [License](#license)

## Highlights

- **Retina resource icons.** Replaces mapped 16 px bitmap UI icons with crisp vector assets and higher-resolution color variants.
- **App and Dock icons.** Replaces a 48 px source icon with 1024 px artwork, and refreshes app, Dock, and menu-bar assets.
- **Cleaner Qt controls.** HiDPI-aware toolbar icons, centered menu icons, unclipped group-box titles, rounded progress bars, and browse buttons resized from 25 × 20 to 34 × 26.
- **Reference-client coverage.** The manifest has 303 entries across two resource modules (268 + 35) and 124 unique payloads by SHA-256. On the reference client, 66 UI `.pyc` icon references point to replacement SVGs.

## Before and after

<p align="center"><img src="docs/images/dock.png" alt="A 48 px source icon beside its 1024 px replacement" width="820"></p>

*Dock icon: 48 px source artwork → 1024 px replacement.*

<p align="center"><img src="docs/images/progress.png" alt="Hard-edged progress bars beside rounded bars with narrow separators and a vertical gradient" width="760"></p>

*Progress bars: hard edges and 2 px gaps → rounded bars with 1 px separators and a vertical gradient.*

## Client updates

> **Updates stay replayable.** The installer matches resource names in the installed client and ships no patched client `.pyc` files. After a client update, run `sudo sh install.sh` again. Matching entries are reapplied; missing names are reported and skipped.

The installer updates only resources and UI references it can match. If a client update renames or removes resources, those entries are skipped and the manifest may need an update.

## Install

For a client installed somewhere else:

```sh
sudo sh install.sh --root "/path/to/Deadline10"
```

Restart `DeadlineMonitor10`, `DeadlineWorker10`, and `DeadlineLauncher10` after installation. The installer refreshes the macOS icon cache and restarts Dock. Do not install while a client update is in progress.

## Verify

`verify.sh` is read-only. It checks resource replacements, UI references, runtime files, and selected icons.

```sh
sh verify.sh
```

For a custom install root:

```sh
DEADLINE_ROOT="/path/to/Deadline10" sh verify.sh
```

## Revert

Each install saves a timestamped backup under `<Deadline root>/.deadline-appearance-backup/<stamp>/`. Revert restores the client files recorded in the newest backup, including replaced app-bundle `.icns` files and any pre-existing `deadline_hidpi.py` or `sitecustomize.py`.

```sh
sudo sh revert.sh
```

For a custom install root:

```sh
sudo env DEADLINE_ROOT="/path/to/Deadline10" sh revert.sh
```

If no `sitecustomize.py` existed before installation, revert removes the installed shim only when it finds the `deadline_hidpi` marker. macOS-generated files, such as icon caches, are outside the file restore.

## How it works

The pack ships icon assets, resource-name mappings, and a PyQt runtime module. The installer applies matching resource replacements and updates matching icon references in the installed client's UI bytecode.

The runtime fix uses Qt's device-pixel ratio when drawing toolbar icons. It also adjusts menu icons, group-box titles, progress bars, and browse-button sizing.

## Compatibility

- **Platform:** macOS only. Windows and Linux are not supported.
- **Disable runtime fixes:** Set `DEADLINE_NO_HIDPI_FIX=1` in the Deadline process environment. Icon and resource replacements remain installed.
- **Stale Dock icon:** Restart Dock or log out and back in if macOS still shows an old icon.

## Contributing

Bug reports and focused pull requests are welcome. Include the macOS and Deadline versions and a clear reproduction. Do not submit client backups or patched client `.pyc` files.

## License

MIT. See [LICENSE](LICENSE).

## 中文简介

为 macOS 上的 Deadline 10 提供 Retina 高清图标与 Qt 界面优化。<br>
安装器按资源名称匹配；客户端更新后可重新运行。<br>
安装会备份并修改客户端文件，可运行 `sudo sh revert.sh` 还原最近一次安装。
