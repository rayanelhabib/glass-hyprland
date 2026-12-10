-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
--  ◈ AUTOSTART (SERPANTINUM SHELL + HYPRLAND WINDOW MANAGEMENT)
-- ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

hl.on("hyprland.start", function()
    hl.exec_cmd("dbus-update-activation-environment --systemd WAYLAND_DISPLAY XDG_CURRENT_DESKTOP HYPRLAND_INSTANCE_SIGNATURE QT_QPA_PLATFORM")
    hl.exec_cmd("systemctl --user import-environment WAYLAND_DISPLAY XDG_CURRENT_DESKTOP HYPRLAND_INSTANCE_SIGNATURE QT_QPA_PLATFORM")
    hl.exec_cmd("hyprctl seterror disable")

    -- Hyprglass disabled for now (kept in scripts/hyprglass_startup.sh if requested later).
    -- hl.exec_cmd("~/.config/hypr/scripts/hyprglass_startup.sh")

    -- Window management daemons (preserved)
    -- Floating-window clamp daemon (keeps floaters off the top bar / screen edges)
    hl.exec_cmd("~/.config/hypr/scripts/window_clamp.sh")
    -- "Drop and stay" daemon (re-floats windows where you dropped them after a drag)
    hl.exec_cmd("~/.config/hypr/scripts/floating_drag.sh")
    -- Auto-clean stale Antigravity singletons after session crashes
    hl.exec_cmd("~/.config/hypr/scripts/fix_antigravity_locks.sh")

    -- Core session services
    -- Serpantinum provides its own built-in Polkit agent; keep hyprpolkitagent disabled to avoid conflict
    -- hl.exec_cmd("systemctl --user start hyprpolkitagent")
    hl.exec_cmd("playerctld")
    hl.exec_cmd("wl-paste --type text --watch cliphist store")
    hl.exec_cmd("wl-paste --type image --watch cliphist store")
    hl.exec_cmd([[bash -c 'amixer -c 2 sset "Mic Boost" 3 2>/dev/null; amixer -c 2 sset Capture cap 100% 2>/dev/null; wpctl set-volume @DEFAULT_AUDIO_SOURCE@ 1.30']])

    -- Serpantinum desktop shell daemon (bar, launcher, popups, OSD, idle, wallpapers, serpantinum-audio)
    hl.exec_cmd("serpantinumd start")
end)
