#!/usr/bin/env python3
"""Regenerate the documentation from the official FlatPark registry and stars.

Only flatpark-app-list.md is written. Filters are read-only input.
"""
import argparse
import datetime as dt
import html
import json
from pathlib import Path
import re
import shlex
import shutil
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

import yaml

ROOT = Path(__file__).resolve().parent
REGISTRY_URL = "https://github.com/flatpark/flatpark/archive/refs/heads/main.zip"
STARS_URL = "https://dl.flatpark.org/stats/stars.json"
APP_URL = "https://flatpark.org/apps/"
ID = re.compile(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


def fetch(url, dest):
    request = urllib.request.Request(url, headers={"User-Agent": "flatpark-filter-docs"})
    with urllib.request.urlopen(request, timeout=120) as response, dest.open("wb") as out:
        if not response.geturl().startswith("https://"):
            raise ValueError("Non-HTTPS redirect")
        shutil.copyfileobj(response, out)


def filter_ids(path):
    rules = [line.strip() for line in path.read_text().splitlines()
             if line.strip() and not line.lstrip().startswith("#")]
    if rules[:2] != ["deny *", "allow runtime/*"]:
        raise ValueError(f"{path.name}: unexpected header")
    ids = []
    for line in rules[2:]:
        if not line.startswith("allow app/") or not ID.fullmatch(line[10:]):
            raise ValueError(f"{path.name}: invalid rule {line!r}")
        ids.append(line[10:])
    if len(set(ids)) != len(ids):
        raise ValueError(f"{path.name}: duplicate app ID")
    return ids


def inline(node):
    """Render the supported AppStream inline elements without changing prose."""
    text = node.text or ""
    for child in node:
        content = inline(child)
        if child.tag == "code":
            content = "`" + content + "`"
        elif child.tag == "em":
            content = "*" + content + "*"
        elif child.tag in ("strong", "b"):
            content = "**" + content + "**"
        elif child.tag == "a" and child.get("href"):
            content = f"[{content}]({child.get('href')})"
        text += content + (child.tail or "")
    return text


def english(node):
    return node.get("{http://www.w3.org/XML/1998/namespace}lang", "en") in ("en", "en-US")


def about(xml):
    description = next((x for x in xml.findall("description") if english(x)), None)
    if description is None:
        return []
    lines = []
    for block in description:
        if not english(block):
            continue
        if block.tag == "p":
            lines.append(inline(block).strip())
        elif block.tag in ("ul", "ol"):
            items = [inline(x).strip() for x in block.findall("li") if english(x)]
            lines.append("\n".join(f"{i + 1}. {v}" if block.tag == "ol" else f"- {v}"
                                   for i, v in enumerate(items)))
    return lines


def stars_repo(desc):
    if desc["build"].get("extends"):
        return ""
    declared = desc.get("catalog", {}).get("stars_repo")
    if declared is not None and declared != "":
        return declared if isinstance(declared, str) and REPO.fullmatch(declared) else ""
    match = re.match(r"https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)",
                     desc.get("source_url") or "")
    return match.group(1).removesuffix(".git") if match else ""


def permission_risks(args):
    labels = set()
    for arg in args:
        if arg == "--talk-name=org.freedesktop.Flatpak":
            labels.add("host commands")
        elif arg == "--allow=multiarch":
            labels.add("reduced isolation")
        elif arg.startswith("--filesystem="):
            fs = arg.split("=", 1)[1].split(":", 1)[0]
            if fs in {"home", "host", "host-os", "host-etc", "host-root", "/media",
                      "/run/media", "/mnt", "xdg-data/flatpak", "xdg-run/gvfs"} or fs.startswith(
                          ("~/.var/app", "~/.ssh", "~/.kube", "/var/lib/flatpak")):
                labels.add("broad/sensitive filesystem access")
        elif arg in ("--device=all", "--socket=session-bus", "--socket=system-bus"):
            labels.add("broad device/bus access")
        elif arg in ("--socket=ssh-auth", "--socket=gpg-agent", "--allow=devel",
                     "--talk-name=org.freedesktop.secrets", "--talk-name=org.kde.kwalletd5",
                     "--talk-name=org.kde.kwalletd6",
                     "--talk-name=org.freedesktop.impl.portal.PermissionStore"):
            labels.add("sensitive host service or debug access")
    return labels


def risk_info(desc, manifest):
    args = manifest.get("finish-args", []) or []
    default = permission_risks(args)
    for perm in desc.get("policy", {}).get("dangerous_permissions", []) or []:
        if isinstance(perm, dict):
            default.update(permission_risks([perm["permission"]]) or {"FlatPark-declared sensitive permission"})
    optional = set()
    overrides = desc.get("catalog", {}).get("optional_overrides", [])
    for override in overrides:
        optional.update(permission_risks(override.get("args", [])))
        if override.get("input") == "folders":
            optional.add("user-selected folder access")
    declarations = []
    for item in desc.get("packaging", []) or []:
        kind = item.get("kind")
        if kind not in ("host-command", "sandbox-off"):
            continue
        detail = item["detail"]
        detail = detail["en"] if isinstance(detail, dict) else detail
        # A host-command declaration may describe an opt-in feature (Claude
        # Cowork). The relevant grant, not the declaration alone, decides scope.
        opt_in = (kind == "host-command" and "host commands" not in default
                  and "host commands" in optional)
        target = optional if opt_in else default
        target.add("reduced isolation")
        declarations.append((kind, "optional" if opt_in else "default", detail))
    return default, optional, declarations


def load_apps(archive, ids, stars):
    names = archive.namelist()
    roots = {n.split("/registry/", 1)[0] + "/registry/" for n in names
             if n.endswith("/flatpark.yml") and "/registry/" in n}
    if len(roots) != 1:
        raise ValueError("Expected one FlatPark registry in archive")
    root = roots.pop()
    apps = []
    for appid in ids:
        prefix = root + appid + "/"
        desc = yaml.safe_load(archive.read(prefix + "flatpark.yml"))
        xml = ET.fromstring(archive.read(prefix + appid + ".metainfo.xml"))
        manifest = yaml.safe_load(archive.read(prefix + desc["build"]["manifest"]))
        if desc["id"] != appid or xml.findtext("id") != appid:
            raise ValueError(f"Metadata ID mismatch: {appid}")
        name = desc["name"]
        repo = stars_repo(desc)
        star = stars.get(repo.lower()) if repo else None
        if star is not None:
            if not isinstance(star, dict) or type(star.get("count")) is not int or star["count"] < 0 or not REPO.fullmatch(star.get("repo", "")):
                raise ValueError(f"Invalid stars entry: {repo}")
        default, optional, declarations = risk_info(desc, manifest)
        apps.append(dict(id=appid, name=name, summary=desc["summary"], desc=desc, xml=xml,
                         star=star, repo=repo, default=default, optional=optional,
                         declarations=declarations, manifest=manifest))
    return apps


def cell(value):
    return str(value).replace("|", "&#124;").replace("\n", " ")


def link(app, flags=False):
    name = cell(app["name"]).replace("[", "\\[").replace("]", "\\]")
    value = f"[{name}]({APP_URL}{app['id']}/)"
    if flags:
        if app["default"]:
            value += (" **⚠ Reduced isolation**" if app["default"] & {"reduced isolation", "host commands"}
                      else " **⚠ Default access**")
        if app["optional"]:
            value += (" **⚠ Optional reduced isolation**" if app["optional"] & {"reduced isolation", "host commands"}
                      else " **⚠ Optional access**")
    return value


def generate(apps, date, open_ids):
    ranked = sorted((a for a in apps if a["star"] is not None),
                    key=lambda a: (-a["star"]["count"], a["name"].casefold(), a["id"]))
    other = sorted((a for a in apps if a["star"] is None), key=lambda a: a["name"].casefold())
    non_github = [a for a in other if a["id"] in open_ids and not a["repo"]
                  and a["desc"].get("source_url", "").startswith("https://")
                  and not a["desc"]["source_url"].startswith("https://github.com/")]
    other = [a for a in other if a not in non_github]
    extensions = sum(bool(a["desc"]["build"].get("shared") or a["desc"]["build"].get("extends")) for a in apps)
    out = [
        "# FlatPark Filter: included apps",
        "",
        "<!-- Generated by refresh-app-list.py. Do not edit by hand. -->",
        "",
        f"Registry and stars refreshed: {date} (UTC). {len(apps)} entries: {len(apps)-extensions} apps and package variants, plus {extensions} shared runtime extension.",
        "",
        "Star counts come from the [FlatPark star snapshot](https://dl.flatpark.org/stats/stars.json), not live GitHub queries. They refer to the repositories selected by FlatPark, which can include a mirror, public support repository or shared upstream project. Variants can have the same count. Unpublished counts are not treated as zero.",
        "",
        f"See the [README](README.md#criteria) for inclusion criteria. This list covers the [regular filter](flatpark.filter); the [open source filter](flatpark-open-source.filter) allows {len(open_ids)} of these app IDs. Refreshing this list does not change either filter.",
        "",
        "**⚠ Default access** marks broad or sensitive host access in the shipped package. **⚠ Reduced isolation** marks host-command access or other relaxed sandbox restrictions. **⚠ Optional access** and **⚠ Optional reduced isolation** mark access that requires documented overrides. See [access and isolation details](#access-and-isolation) and the [FlatPark app pages](https://flatpark.org/apps/) for details.",
        "",
        "| Rank | App | GitHub stars | No GitHub stars | Open source on other platforms |",
        "| ---: | --- | ---: | --- | --- |",
    ]
    for i in range(max(len(ranked), len(other), len(non_github))):
        a = ranked[i] if i < len(ranked) else None
        b = other[i] if i < len(other) else None
        c = non_github[i] if i < len(non_github) else None
        source = f"{link(c, True)} ([source]({c['desc']['source_url']}))" if c else ""
        star = f"[{a['star']['count']:,}](https://github.com/{a['star']['repo']})" if a else ""
        out.append(f"| {i+1 if a else ''} | {link(a, True) if a else ''} | {star} | {link(b, True) if b else ''} | {source} |")
    out += ["", "## Access and isolation", "",
            "These flags distinguish shipped permissions from optional overrides. A host-command grant can allow commands outside the Flatpak sandbox. The reduced-isolation label follows FlatPark's packaging declarations and permissions that relax sandbox isolation; ordinary desktop file access is not marked. Permission reasons and packaging explanations below come from the registry.",
            ""]
    for a in sorted(apps, key=lambda a: a["name"].casefold()):
        if not (a["default"] or a["optional"]):
            continue
        out += [f"### {link(a)}", ""]
        if a["default"]:
            out.append("- **⚠ Default:** " + "; ".join(sorted(a["default"])) + ".")
        if a["optional"]:
            out.append("- **⚠ Optional:** " + "; ".join(sorted(a["optional"])) + ".")
        for kind, scope, detail in a["declarations"]:
            out.append(f"- **{scope.capitalize()} reduced isolation ({kind}):** {detail}")
        for perm in a["desc"].get("policy", {}).get("dangerous_permissions", []) or []:
            if isinstance(perm, dict):
                out.append(f"- `{perm['permission']}`: {perm['reason']}")
        out.append("")
    out += ["## FlatPark notes", "",
            "Optional overrides, required host setup and known limitations are reproduced from the English registry metadata. The commands shown are user-installation examples. Optional overrides are not required for normal use; some expand sandbox permissions substantially. Read the current app page before enabling them.", ""]
    for a in sorted(apps, key=lambda a: a["name"].casefold()):
        c = a["desc"].get("catalog", {})
        if not any(c.get(k) for k in ("host_setup", "known_limitations", "optional_overrides", "known_bugs")):
            continue
        out += [f"### {link(a)}", ""]
        for field, label in (("host_setup", "Required host setup"), ("known_limitations", "Known limitations")):
            for entry in c.get(field, []):
                out.append(f"- **{label}:** {entry['en']}")
        for entry in c.get("optional_overrides", []):
            args = list(entry.get("args", []))
            if entry.get("input") == "folders":
                args.append("--filesystem=/path/to/folder")
            command = shlex.join(["flatpak", "override", "--user", *args, a["id"]])
            out += [f"- **Optional overrides:** {entry['detail']['en']}", f"  - `{command}`"]
            if entry.get("input") == "folders":
                out.append("  - Replace `/path/to/folder` with your chosen folder; repeat the flag for additional folders.")
        for issue in c.get("known_bugs", []):
            out.append(f"- **Known bug:** [FlatPark #{issue}](https://github.com/flatpark/flatpark/issues/{issue})")
        out.append("")
    out += ["## Additional configuration and usage", "",
            "English About descriptions from FlatPark's AppStream metainfo, including configuration and usage notes. Expand an entry to read the original text; the linked app page has the latest information.", ""]
    for a in sorted(apps, key=lambda a: a["name"].casefold()):
        paragraphs = about(a["xml"])
        out += ["<details>", f"<summary>{html.escape(a['name'])} — {html.escape(a['summary'])}</summary>", "",
                f"[FlatPark app page]({APP_URL}{a['id']}/)", ""]
        for paragraph in paragraphs:
            out += [paragraph, ""]
        out += ["</details>", ""]
    return "\n".join(out).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry-zip", type=Path, help="Local official FlatPark source ZIP instead of download")
    parser.add_argument("--stars-file", type=Path, help="Local FlatPark stars.json instead of download")
    parser.add_argument("--date", type=dt.date.fromisoformat, help="Snapshot date for offline reproduction")
    parser.add_argument("--check", action="store_true", help="Require existing output to match generated Markdown")
    args = parser.parse_args()
    ids = filter_ids(ROOT / "flatpark.filter")
    open_ids = filter_ids(ROOT / "flatpark-open-source.filter")
    if not set(open_ids).issubset(ids):
        raise ValueError("Open source filter is not a subset of the main filter")
    # Keep mise in the directory as the existing shared extension, not an app rule.
    ordered_ids = ids + (["org.flatpark.Mise"] if "org.flatpark.Mise" not in ids else [])
    date = args.date or dt.datetime.now(dt.timezone.utc).date()
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        archive = args.registry_zip or work / "flatpark.zip"
        stats = args.stars_file or work / "stars.json"
        if not args.registry_zip:
            fetch(REGISTRY_URL, archive)
        if not args.stars_file:
            fetch(STARS_URL, stats)
        stars = json.loads(stats.read_text())
        if not isinstance(stars, dict) or not stars:
            raise ValueError("Empty or invalid FlatPark stars snapshot")
        with zipfile.ZipFile(archive) as source:
            apps = load_apps(source, ordered_ids, stars)
        if not any(a["star"] is not None for a in apps):
            raise ValueError("No matching stars; refusing to overwrite the list")
        rendered = generate(apps, date, set(open_ids))
    output = ROOT / "flatpark-app-list.md"
    if args.check:
        if output.read_text() != rendered:
            raise SystemExit("Generated app list differs")
    else:
        tmp = output.with_suffix(".md.tmp")
        tmp.write_text(rendered, encoding="utf-8")
        tmp.replace(output)
    print(f"Validated {len(ids)} app rules; generated {len(apps)} entries.")


if __name__ == "__main__":
    main()
