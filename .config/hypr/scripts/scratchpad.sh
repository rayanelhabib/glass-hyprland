#!/usr/bin/env bash
# Instant Floating Kitty Scratchpad Toggle for Hyprland (Super + Shift + Enter)
# Keeps a persistent floating terminal session parked in special:scratchpad.

CLASS="kitty-scratchpad"
WS="scratchpad"

if hyprctl clients -j | jq -e --arg cls "$CLASS" 'any(.[]; .class == $cls)' >/dev/null 2>&1; then
  hyprctl dispatch togglespecialworkspace "$WS" >/dev/null
else
  # Launch scratchpad Kitty directly into special:scratchpad and reveal it cleanly
  kitty --class "$CLASS" \
    -o remember_window_size=no \
    -o background_opacity=0.94 &
  disown
  # Wait briefly for the window to register in Hyprland, then ensure special workspace is visible
  for _ in $(seq 1 25); do
    if hyprctl clients -j | jq -e --arg cls "$CLASS" 'any(.[]; .class == $cls)' >/dev/null 2>&1; then
      break
    fi
    sleep 0.05
  done
  active_special=$(hyprctl monitors -j | jq -r '.[] | select(.focused == true) | .specialWorkspace.name // ""')
  if [[ "$active_special" != "special:${WS}" ]]; then
    hyprctl dispatch togglespecialworkspace "$WS" >/dev/null
  fi
fi
