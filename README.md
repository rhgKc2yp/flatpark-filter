# FlatPark Filter

An unofficial application allowlist for [FlatPark](https://flatpark.org/).

See the [app list](flatpark-app-list.md) for included apps, configuration notes and sandbox permissions. GitHub Actions refreshes the metadata every three days; filter changes are manual.

## Setup

### Regular setup

For the current user:

```sh
curl -fsSL https://raw.githubusercontent.com/rhgKc2yp/flatpark-filter/main/setup-flatpark.sh | sh
```

System-wide:

```sh
curl -fsSL https://raw.githubusercontent.com/rhgKc2yp/flatpark-filter/main/setup-flatpark.sh | sudo sh -s -- --system
```

### Open Source and Source Available setup

The [open source filter](flatpark-open-source.filter) excludes proprietary and unclassified apps, based on FlatPark's own classifications.

```sh
curl -fsSL https://raw.githubusercontent.com/rhgKc2yp/flatpark-filter/main/setup-flatpark.sh | sh -s -- --open-source
```

For a system-wide installation, use `sudo sh -s -- --system --open-source` after the pipe.

The script adds the FlatPark remote with the selected filter and Flathub for runtimes if needed. No apps are installed. Run the same command to update the filter.

If FlatPark already has a different filter or no filter, review your installed apps before using `--replace-filter`. Changing the filter does not uninstall apps.

## Why FlatPark Filter?

Some included apps cannot be distributed on Flathub in their current form under its [submission requirements](https://docs.flathub.org/docs/for-app-authors/requirements). Others would need substantial upstream or packaging work.

Examples include CLI tools such as FFmpeg and yt-dlp, Wine apps such as LTspice, host-dependent tools such as bottom and Dangerzone, and development tools such as Cursor, Ghostty and Tabby. Complex source builds can also be a barrier, as with AnythingLLM and Stirling PDF. This does not mean each app was rejected by Flathub.

For IDEs and coding agents, FlatPark provides [mise](https://flatpark.org/docs/users/mise/) for installing toolchains inside the sandbox.

## Why isn't this filter part of FlatPark?

The core maintainer is unlikely to adopt these stricter criteria. If you want this to change, [open a proposal](https://github.com/flatpark/flatpark/issues/new?template=3-proposal.yml) and share your views.

## Criteria

- At least one year of upstream release history.
- The upstream build used by FlatPark was updated within the past two years.
- At least two long-term human contributors with a public contribution history. Bots and agents do not count.
- Apps already on Flathub are excluded, even under a different app ID. Exceptions may be made for distinct editions, release channels or frontends, and EOL Flathub packages.
- Chromium-based browsers are excluded due to concerns about changes to Chromium’s sandbox under Flatpak.

Commercial software is exempt from the contributor count. [Antigravity 2.0](https://flatpark.org/apps/com.google.Antigravity/) is exempt from the one-year requirement. [Cellar](https://flatpark.org/apps/org.flatpark.Cellar/) (Wine prefix management) and [Parkland](https://flatpark.org/apps/org.flatpark.Parkland/) (permissions, packages and mise) are also exceptions because of their integration with FlatPark.

The criteria are deliberately strict. Most open-source apps considered for this filter have only one core contributor, so relatively few make the list.

## Issues

- App problems: [FlatPark](https://github.com/flatpark/flatpark/issues).
- Filter problems and inclusion requests: [FlatPark Filter](https://github.com/rhgKc2yp/flatpark-filter/issues).

This is an independent project. [MIT License](LICENSE).
