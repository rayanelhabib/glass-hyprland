#!/usr/bin/env python3
"""Build a robust registry of installed applications.

Output is consumed by both the app launcher (SUPER+D) and the dock.  Each
entry contains the real icon (absolute path when one can be found) plus the
window-class information needed to match a running window back to its
.desktop file.
"""

import glob
import json
import os
import re
import shlex

HOME = os.path.expanduser("~")

APP_DIRS = [
    f"{HOME}/.local/share/applications",
    "/usr/local/share/applications",
    "/usr/share/applications",
    "/var/lib/flatpak/exports/share/applications",
    f"{HOME}/.local/share/flatpak/exports/share/applications",
    "/var/lib/snapd/desktop/applications",
    f"{HOME}/.nix-profile/share/applications",
    "/run/current-system/sw/share/applications",
]

PIXMAP_DIRS = [
    f"{HOME}/.local/share/pixmaps",
    "/usr/local/share/pixmaps",
    "/usr/share/pixmaps",
    "/var/lib/flatpak/exports/share/pixmaps",
    "/var/lib/snapd/desktop/icons",
]

ICON_ROOTS = [
    f"{HOME}/.icons",
    f"{HOME}/.local/share/icons",
    "/usr/local/share/icons",
    "/usr/share/icons",
    "/var/lib/flatpak/exports/share/icons",
]

ICON_SUBDIRS = (
    "apps",
    "applications",
    "devices",
    "places",
    "mimetypes",
    "status",
    "actions",
    "categories",
)

ICON_EXTS = (".png", ".svg", ".xpm", ".ico", ".jpg", ".jpeg", ".webp")

FIELD_CODE = re.compile(r"%[a-zA-Z]")
IMAGE_EXTS = {"png", "svg", "xpm", "ico", "jpg", "jpeg", "webp"}
CACHE_FILE = f"{HOME}/.cache/quickshell/app_registry.json"

_icon_index = None
_theme_roots = None


def size_rank(size):
    if size == "scalable":
        return 1_000_000
    match = re.match(r"(\d+)x(\d+)", size)
    return int(match.group(1)) if match else 0


def cache_signature():
    """Cheap fingerprint of every installed .desktop entry + icon folders."""
    parts = []
    for directory in APP_DIRS:
        if os.path.isdir(directory):
            for path in glob.glob(os.path.join(directory, "**/*.desktop"), recursive=True):
                try:
                    parts.append(f"{path}:{os.stat(path).st_mtime_ns}")
                except OSError:
                    pass
    for directory in PIXMAP_DIRS + ICON_ROOTS:
        try:
            parts.append(f"{directory}:{os.stat(directory).st_mtime_ns}")
        except OSError:
            pass
    parts.sort()
    return "\n".join(parts)


def clean_exec(value):
    """Strip .desktop field codes while keeping the actual command."""
    value = value.replace("%%", "%")
    value = FIELD_CODE.sub("", value)
    return " ".join(value.split()).strip()


def desktop_id(path, app_dir):
    rel = os.path.relpath(path, app_dir)
    if rel.endswith(".desktop"):
        rel = rel[: -len(".desktop")]
    return rel.replace(os.sep, "-")


def exec_program(exec_cmd):
    try:
        parts = shlex.split(exec_cmd)
    except ValueError:
        parts = exec_cmd.split()

    skip = {"env", "nice", "nohup", "setsid", "sh", "bash", "zsh", "fish"}
    for part in parts:
        if "=" in part and not part.startswith("/"):
            continue
        if part in skip:
            continue
        return os.path.basename(part)
    return ""


def get_theme_roots():
    """Return (root, priority) pairs for every icon theme installed.

    Priority 0 = the "hicolor" fallback theme, which holds the *real*
    application artwork (e.g. brave-desktop.png, google-chrome.png).
    Priority 1 = the user's own icon themes, which hold themed artwork.
    """
    global _theme_roots
    if _theme_roots is not None:
        return _theme_roots

    roots = []
    bases = [f"{HOME}/.local/share/icons", f"{HOME}/.icons"] + list(ICON_ROOTS)

    for base in bases:
        if not os.path.isdir(base):
            continue
        candidates = []
        if os.path.isfile(os.path.join(base, "index.theme")):
            candidates.append(base)
        else:
            try:
                for entry in sorted(os.listdir(base)):
                    path = os.path.join(base, entry)
                    if os.path.isdir(path) and os.path.isfile(os.path.join(path, "index.theme")):
                        candidates.append(path)
            except OSError:
                pass

        for path in candidates:
            priority = 0 if os.path.basename(path).lower() == "hicolor" else 1
            roots.append((path, priority))

    roots.sort(key=lambda item: item[1])
    _theme_roots = roots
    return roots


def build_icon_index():
    """Lazily index every icon on the system (only walks once per run)."""
    index = {}
    for root, _priority in get_theme_roots():
        if not os.path.isdir(root):
            continue
        for dirpath, _dirnames, filenames in os.walk(root):
            for filename in filenames:
                ext = os.path.splitext(filename)[1].lower()
                if ext not in ICON_EXTS:
                    continue
                full = os.path.join(dirpath, filename)
                index.setdefault(filename, full)
                index.setdefault(os.path.splitext(filename)[0], full)
    return index


def lookup_icon_file(name):
    """Resolve an icon *name* (no slash) to a real file, if possible."""
    global _icon_index

    candidates = []

    def add_candidate(candidate):
        if candidate and candidate not in candidates:
            candidates.append(candidate)

    add_candidate(name)
    root_name, ext = os.path.splitext(name)
    if ext.lower().lstrip(".") in IMAGE_EXTS:
        add_candidate(root_name)
    else:
        for extension in (".png", ".svg", ".xpm"):
            add_candidate(name + extension)
        add_candidate(root_name)
        add_candidate(root_name.replace("_", "-"))
        add_candidate(name.replace("_", "-"))

    # 1. Standalone pixmaps (Brave, Spotify, kitty, ...)
    for directory in PIXMAP_DIRS:
        for candidate in candidates:
            path = os.path.join(directory, candidate)
            if os.path.isfile(path):
                return os.path.realpath(path)

    # 2. Theme folders, real artwork (hicolor) first, largest size first
    for icon_root, _priority in get_theme_roots():
        if not os.path.isdir(icon_root):
            continue
        try:
            sizes = sorted(os.listdir(icon_root), key=size_rank, reverse=True)
        except OSError:
            continue
        for size in sizes:
            for subdir in ICON_SUBDIRS:
                for candidate in candidates:
                    path = os.path.join(icon_root, size, subdir, candidate)
                    if os.path.isfile(path):
                        return os.path.realpath(path)

    # 3. Full index as last resort (covers unusual layouts)
    if _icon_index is None:
        _icon_index = build_icon_index()

    for candidate in candidates:
        path = _icon_index.get(candidate)
        if path:
            return os.path.realpath(path)

    lowered = {key.lower(): value for key, value in _icon_index.items()}
    for candidate in candidates:
        candidate_low = candidate.lower()
        value = lowered.get(candidate_low)
        if value:
            return os.path.realpath(value)
    return ""


def resolve_icon(icon, desktop_dir):
    if not icon:
        return ""
    icon = icon.strip().strip('"').strip("'")
    if not icon or icon.startswith("${"):
        return ""

    icon = os.path.expanduser(icon)
    if os.path.isabs(icon):
        return os.path.realpath(icon) if os.path.isfile(icon) else ""

    if "/" in icon:
        for base in [desktop_dir] + APP_DIRS:
            path = os.path.join(base, icon)
            if os.path.isfile(path):
                return os.path.realpath(path)
        return ""

    return lookup_icon_file(icon)


def parse_desktop(path, app_dir):
    values = {}
    in_entry = False

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as desktop:
            for raw_line in desktop:
                line = raw_line.strip()
                if line == "[Desktop Entry]":
                    in_entry = True
                    continue
                if line.startswith("["):
                    in_entry = False
                    continue
                if not in_entry or "=" not in line or line.startswith("#"):
                    continue

                key, value = line.split("=", 1)
                if key in (
                    "Name",
                    "GenericName",
                    "Comment",
                    "Exec",
                    "TryExec",
                    "Icon",
                    "StartupWMClass",
                    "Type",
                    "NoDisplay",
                    "Hidden",
                    "Terminal",
                    "Categories",
                    "Keywords",
                ):
                    values.setdefault(key, value)
    except (OSError, UnicodeError):
        return None

    if values.get("Type", "Application") != "Application":
        return None
    if values.get("Hidden", "").lower() in ("true", "1"):
        return None
    if values.get("NoDisplay", "").lower() in ("true", "1"):
        return None
    if not values.get("Name") or not values.get("Exec"):
        return None

    exec_cmd = clean_exec(values["Exec"])
    if not exec_cmd:
        return None

    icon_raw = values.get("Icon", "")
    icon_path = resolve_icon(icon_raw, app_dir)

    wm_class = values.get("StartupWMClass", "").strip()
    fallback_match = exec_program(exec_cmd) or desktop_id(path, app_dir)
    match = (wm_class or fallback_match).lower()

    return {
        "id": desktop_id(path, app_dir),
        "launchId": os.path.basename(path),
        "name": values["Name"],
        "comment": values.get("Comment", ""),
        "exec": exec_cmd,
        "icon": icon_raw,
        "iconPath": icon_path,
        "wmClass": wm_class,
        "match": match,
        "keywords": values.get("Keywords", ""),
        "categories": values.get("Categories", ""),
        "desktopFile": os.path.realpath(path),
    }


def read_cache(signature):
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as cache:
            data = json.load(cache)
        if data.get("signature") == signature and isinstance(data.get("apps"), list):
            return data["apps"]
    except (OSError, ValueError, TypeError):
        pass
    return None


def write_cache(signature, apps):
    try:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        temporary = CACHE_FILE + f".{os.getpid()}.tmp"
        with open(temporary, "w", encoding="utf-8") as cache:
            json.dump({"signature": signature, "apps": apps}, cache)
        os.replace(temporary, CACHE_FILE)
    except OSError:
        pass


def desktop_score(app):
    """Rank candidates when several .desktop files share the same name.

    The canonical entry is the one whose file id looks like the app
    ("code.desktop" over "code-url-handler.desktop"), and whose id matches
    the executable it launches.
    """
    app_id = app["id"].lower()
    launch_id = app["launchId"].lower()
    exec_base = (app["match"] or "").lower()
    name = app["name"].strip().lower()

    score = 0
    if app_id == exec_base:
        score += 100
    if app_id == name:
        score += 60
    if launch_id == exec_base + ".desktop":
        score += 40
    if app_id.endswith("-url-handler"):
        score -= 200
    if app_id.endswith("-url-handler") or app_id.endswith("-handler"):
        score -= 50
    # Prefer shorter ids (canonical over suffixed variants)
    score -= len(app_id)
    return score


def fetch_apps():
    signature = cache_signature()
    cached = read_cache(signature)
    if cached is not None:
        return cached

    apps = {}
    by_name = {}

    for directory in APP_DIRS:
        if not os.path.isdir(directory):
            continue
        for path in sorted(glob.glob(os.path.join(directory, "**/*.desktop"), recursive=True)):
            app = parse_desktop(path, directory)
            if not app:
                continue

            # Same desktop id in several dirs: first one wins (APP_DIRS is
            # ordered with the most specific directories first).
            if app["id"] in apps:
                continue

            name_key = app["name"].strip().lower()
            existing = by_name.get(name_key)
            if existing is not None:
                # Keep only the best candidate for a given name
                if desktop_score(app) > desktop_score(existing):
                    apps.pop(existing["id"], None)
                    apps[app["id"]] = app
                    by_name[name_key] = app
                continue

            by_name[name_key] = app
            apps[app["id"]] = app
            apps[app["id"]] = app

    result = list(apps.values())
    result.sort(key=lambda item: item["name"].lower())
    write_cache(signature, result)
    return result


if __name__ == "__main__":
    print(json.dumps(fetch_apps()))
