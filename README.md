# FlatPark Filter

An unofficial, curated application allowlist for [FlatPark](https://flatpark.org/).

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

## Criteria

- At least one year of upstream release history.
- The upstream build used by FlatPark was updated within the past two years.
- At least two long-term human contributors with a public contribution history. Bots and agents do not count.
- Apps already on Flathub are excluded, even under a different app ID. Exceptions may be made for distinct editions, release channels or frontends, and EOL Flathub packages.
- Chromium-based browsers are excluded due to concerns about changes to Chromium’s sandbox under Flatpak.

Commercial software is exempt from the contributor count. [Antigravity 2.0](https://flatpark.org/apps/com.google.Antigravity/) is exempt from the one-year requirement. [Cellar](https://flatpark.org/apps/org.flatpark.Cellar/) (Wine prefix management) and [Parkland](https://flatpark.org/apps/org.flatpark.Parkland/) (permissions, packages and mise) are also exceptions because of their integration with FlatPark.

Established apps with at least 5,000 GitHub stars may be exempt from the contributor count only. Current exceptions: [FlClash](https://flatpark.org/apps/com.follow.clash/), [croc](https://flatpark.org/apps/io.github.schollz.Croc/), [QtScrcpy](https://flatpark.org/apps/io.github.barry_ran.QtScrcpy/), [PicGo](https://flatpark.org/apps/com.molunerfinn.picgo/), [Video2X](https://flatpark.org/apps/io.github.k4yt3x.Video2X/), [YoutubeDownloader](https://flatpark.org/apps/me.tyrrrz.YoutubeDownloader/), [electerm](https://flatpark.org/apps/org.electerm.Electerm/), [NoteGen](https://flatpark.org/apps/com.codexu.NoteGen/), [Fluent Reader](https://flatpark.org/apps/me.hyliu.fluentreader/), [Xtreme Download Manager](https://flatpark.org/apps/com.xtremedownloadmanager.XDM/), [Vibe](https://flatpark.org/apps/io.github.thewh1teagle.vibe/), [eSearch](https://flatpark.org/apps/com.esearch.app/), [Sigma File Manager](https://flatpark.org/apps/com.sigmafilemanager.app/), [JHenTai](https://flatpark.org/apps/top.jtmonster.jhentai/), [Pomotroid](https://flatpark.org/apps/com.splode.pomotroid/), [Altair GraphQL Client](https://flatpark.org/apps/com.xkoji.altair/), [Heynote](https://flatpark.org/apps/com.heynote.app/). All other criteria still apply.

The criteria are deliberately strict. Most open-source apps considered for this filter have only one core contributor, so relatively few make the list.

## Issues

- App problems: [FlatPark](https://github.com/flatpark/flatpark/issues).
- Filter problems and inclusion requests: [FlatPark Filter](https://github.com/rhgKc2yp/flatpark-filter/issues).

This is an independent project. [MIT License](LICENSE).
