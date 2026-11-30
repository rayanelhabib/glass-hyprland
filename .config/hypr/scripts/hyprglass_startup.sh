#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# hyprglass loader — runs OUTSIDE Hyprland's config-reload path.
#
# WHY THIS IS A SCRIPT AND NOT LUA:
#   Calling hl.plugin.load() from config/plugins.lua makes Hyprland 0.56.1
#   recurse forever (reload -> postConfigReload -> handlePluginLoads -> reload)
#   and segfault, killing the entire session. See the comment in
#   config/plugins.lua. Loading from here keeps the compositor's config
#   plugin list stable, so `hyprctl reload` stays safe.
#
# The look is reproduced from the old custom "qsglass"/"qsglassbar" presets by
# setting hyprglass's own config keys directly (they are plain Hyprlang values).
# A named preset would win over these keys at render time, so default_preset is
# deliberately left empty and the values below are the source of truth.
# ─────────────────────────────────────────────────────────────────────────────

PLUGIN="/home/rayan/.local/share/hyprglass/hyprglass.so"
LOG="/tmp/hyprglass_startup.log"

# Built-in preset used for the top bar so its text stays readable over busy
# wallpapers. The old custom "qsglassbar" preset is gone (custom presets can
# only be registered from Lua, which is what caused the crash), so this picks
# the closest built-in. Change to "glass", "clear" or "high_contrast", or set
# to "" to make the top bar match the other layers exactly.
TOPBAR_PRESET="subtle"

log() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*" >>"$LOG"; }

# Wait for the compositor to answer IPC (autostart can race session startup).
for _ in $(seq 1 50); do
    hyprctl version >/dev/null 2>&1 && break
    sleep 0.2
done
if ! hyprctl version >/dev/null 2>&1; then
    log "compositor not reachable, aborting"
    exit 0
fi

[ -f "$PLUGIN" ] || { log "plugin missing: $PLUGIN"; exit 0; }

# Already loaded (e.g. re-run after a reload)? Then just (re)apply the config.
if ! hyprctl plugin list 2>/dev/null | grep -qi "hyprglass"; then
    log "loading plugin"
    hyprctl plugin load "$PLUGIN" >/dev/null 2>&1
fi

# Wait for the plugin to register its config values before writing to them.
for _ in $(seq 1 50); do
    hyprctl getoption plugin:hyprglass:enabled >/dev/null 2>&1 && break
    sleep 0.2
done

# This Hyprland build parses its config with the Lua engine, so runtime values
# cannot be set with `hyprctl setconfig`/`hyprctl keyword` (both answer
# "keyword can't work with non-legacy parsers. Use eval."). They must be applied
# through the Lua evaluator, which takes a nested table.
# Global: windows keep their normal look, glass is for the quickshell layers.
# default_preset is deliberately NOT set (preset resolution must fall through to
# the dark:/light: overrides and then the global keys below).
PRESET_VALUE=""
[ -n "$TOPBAR_PRESET" ] && PRESET_VALUE="qs-topbar:$TOPBAR_PRESET"

hyprctl eval "hl.config({ plugin = { hyprglass = {
    enabled = 0,
    manage_window_blur = 1,
    default_theme = \"dark\",
    blur_strength = 0.45,
    blur_iterations = 2,
    lens_distortion = 0.05,
    refraction_strength = 1.2,
    chromatic_aberration = 0.0,
    fresnel_strength = 0.15,
    specular_strength = 0.5,
    glass_opacity = 0.92,
    edge_thickness = 0.01,
    tint_color = 0,
    dark = { brightness = 1.0, contrast = 1.0, saturation = 1.0, adaptive_dim = 0.0, adaptive_boost = 0.0 },
    light = { brightness = 1.0, contrast = 1.0, saturation = 1.0, adaptive_dim = 0.0, adaptive_boost = 0.0 },
    layers = {
        enabled = 1,
        namespaces = \"qs-master, qs-topbar, qs-floating-overlay, qs-popups\",
        namespace_mask_thresholds = \"qs-master=0.01\",
        live_refresh = 1,
        namespace_presets = \"$PRESET_VALUE\",
    },
} } })" >/dev/null 2>&1

log "configured (topbar preset=${TOPBAR_PRESET:-none}, base=explicit global keys)"