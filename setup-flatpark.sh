#!/bin/sh
set -eu
export LC_ALL=C

main() {
    filter_name=flatpark.filter

    scope=--user
    replace=no
    fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }

    for arg in "$@"; do
        case "$arg" in
            --user|--system) scope=$arg ;;
            --replace-filter) replace=yes ;;
            --open-source) filter_name=flatpark-open-source.filter ;;
            -h|--help)
                echo "Usage: setup-flatpark.sh [--user | --system] [--open-source] [--replace-filter]"
                exit 0 ;;
            *) fail "Unknown option: $arg" ;;
        esac
    done

    command -v flatpak >/dev/null 2>&1 || fail 'Install Flatpak first: https://flatpak.org/setup/'
    if [ "$scope" = --system ]; then
        [ "$(id -u)" -eq 0 ] || fail 'Run --system with sudo.'
        filter_dir=/etc/flatpak/filters
    else
        [ "$(id -u)" -ne 0 ] || fail 'Run --user as your normal user.'
        filter_dir=${XDG_CONFIG_HOME:-$HOME/.config}/flatpak/filters
    fi
    FILTER_URL=https://raw.githubusercontent.com/rhgKc2yp/flatpark-filter/main/$filter_name
    filter_path=$filter_dir/$filter_name
    case "$filter_path" in /*) ;; *) fail 'Filter path must be absolute.' ;; esac

    # Download and validate before making any configuration changes.
    command -v curl >/dev/null 2>&1 || fail 'Install curl first.'
    work=$(mktemp -d)
    tmp=
    trap 'rm -rf "$work"; if [ -n "$tmp" ]; then rm -f "$tmp"; fi' EXIT
    trap 'exit 1' HUP INT TERM
    source_file=$work/$filter_name
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
        --connect-timeout 15 --max-time 120 --output "$source_file" "$FILTER_URL" || fail 'Could not download the filter.'
    # Allow an empty app list, but reject wildcard or duplicate app entries.
    awk '
        /^[[:space:]]*($|#)/ { next }
        ++n == 1 { if ($0 != "deny *") bad=1; next }
        n == 2 { if ($0 != "allow runtime/*") bad=1; next }
        /^allow app\/[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)+$/ {
            if (seen[$2]++) bad=1
            next
        }
        { bad=1 }
        END { if (bad || n < 2) exit 1 }
    ' "$source_file" || fail 'Invalid allowlist.'

    remotes=$(flatpak remotes "$scope" --show-disabled --columns=name,url,filter,options)
    existing=$(printf '%s\n' "$remotes" | awk -F '\t' '$1=="flatpark" {print; exit}')
    if [ -n "$existing" ]; then
        url=$(printf '%s\n' "$existing" | cut -f2)
        filter=$(printf '%s\n' "$existing" | cut -f3)
        options=$(printf '%s\n' "$existing" | cut -f4)
        case "$url" in
            https://dl.flatpark.org|https://dl.flatpark.org/) ;;
            *) fail 'The existing flatpark remote has a different URL.' ;;
        esac
        case ",$options," in
            *,disabled,*) fail 'Enable the existing flatpark remote first.' ;;
        esac
        if [ "$filter" != "$filter_path" ] && [ "$replace" != yes ]; then
            fail 'FlatPark has a different or no filter. Use --replace-filter if intended.'
        fi
    fi

    # FlatPark apps use Flathub runtimes. Do not filter the Flathub remote.
    flatpak remote-add "$scope" --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo

    install -d -m 0755 "$filter_dir"
    tmp=$(mktemp "$filter_dir/.$filter_name.XXXXXX")
    install -m 0644 "$source_file" "$tmp"
    mv -f "$tmp" "$filter_path"

    if [ -n "$existing" ]; then
        flatpak remote-modify "$scope" --filter="$filter_path" flatpark
    else
        flatpak remote-add "$scope" --filter="$filter_path" flatpark https://dl.flatpark.org/flatpark.flatpakrepo
    fi
    flatpak update "$scope" --appstream flatpark
    printf 'FlatPark configured. List apps: flatpak remote-ls %s --app flatpark\n' "$scope"
}

main "$@"
