#!/bin/bash
# Sanctorium fan control – run on the Unraid host (not inside the container).
#
#   fans.sh status         show every motherboard fan header: mode, duty %, rpm
#   fans.sh full [pwmN..]  force fans to 100 % (all headers, or only the ones listed, e.g. pwm1 pwm2)
#   fans.sh auto           give control back (restores the settings saved by `full`)
#
# Fan names: FAN_NAMES="fan1=CPU fan,fan2=System fan 1" (same format as the container setting).
# Needs the board's sensor driver (Dynamix System Temperature plugin -> Detect -> Load drivers).
# GPU fans are left alone. Settings don't survive a reboot – the BIOS fan curve comes back.
set -euo pipefail

STATE=/tmp/sanctorium-fans.state
FAN_NAMES="${FAN_NAMES-fan1=CPU fan,fan2=System fan 1,fan3=System fan 2}"
SKIP_CHIPS='^(i915|xe|amdgpu|nouveau|nvme|k10temp|drivetemp|acpitz)$'

[ "$(id -u)" -eq 0 ] || { echo "Run as root (the Unraid terminal is root)."; exit 1; }

headers() { # prints: <hwmon dir> <pwmN> <chip name>
  for h in "${HWMON_ROOT:-/sys/class/hwmon}"/hwmon*; do
    chip=$(cat "$h/name" 2>/dev/null || echo "?")
    [[ "$chip" =~ $SKIP_CHIPS ]] && continue
    for p in "$h"/pwm[0-9]; do
      [ -e "$p" ] && [ -e "${p}_enable" ] && echo "$h $(basename "$p") $chip"
    done
  done
}

fan_name() { # $1 = header number -> friendly name, or "fanN"
  local f names
  IFS=',' read -ra names <<< "$FAN_NAMES"
  for f in "${names[@]}"; do
    if [ "${f%%=*}" = "fan$1" ]; then echo "${f#*=}"; return 0; fi
  done
  echo "fan$1"
}

mode_name() {
  case "$1" in
    0) echo "full speed (no control)";; 1) echo "manual";; 2) echo "auto (thermal cruise)";;
    3) echo "auto (fan speed cruise)";; 4) echo "auto (SmartFan III)";; 5) echo "auto (SmartFan IV)";;
    *) echo "mode $1";;
  esac
}

status() {
  local found=0
  printf '%-14s %-8s %-6s %-24s %6s %8s\n' NAME CHIP HEADER MODE DUTY RPM
  while read -r h p chip; do
    found=1
    n=${p#pwm}
    en=$(cat "$h/${p}_enable" 2>/dev/null || echo "?")
    duty=$(cat "$h/$p" 2>/dev/null || echo 0)
    rpm=$(cat "$h/fan${n}_input" 2>/dev/null || echo "-")
    printf '%-14s %-8s %-6s %-24s %5s%% %8s\n' "$(fan_name "$n")" "$chip" "$p" "$(mode_name "$en")" "$(( duty * 100 / 255 ))" "$rpm"
  done < <(headers)
  if [ "$found" -eq 0 ]; then
    echo "No controllable fan headers found."
    echo "Load the board's sensor driver: Settings > System Temperature (Dynamix plugin) > Detect > Load drivers."
    exit 1
  fi
  echo "(To check a name: run 'full pwmN' and see which fan speeds up.)"
}

full() {
  local want=("$@") changed=0
  if pgrep -f autofan >/dev/null 2>&1; then
    echo "Warning: Dynamix Auto Fan Control is running and may set the fans back. Disable it in its settings first."
  fi
  [ -f "$STATE" ] || : > "$STATE"
  while read -r h p chip; do
    if [ "${#want[@]}" -gt 0 ] && [[ ! " ${want[*]} " =~ \ $p\  ]]; then continue; fi
    # remember the original mode/duty once, so `auto` can restore it
    grep -q "^$h/$p " "$STATE" || echo "$h/$p $(cat "$h/${p}_enable") $(cat "$h/$p")" >> "$STATE"
    echo 1 > "$h/${p}_enable"
    echo 255 > "$h/$p"
    echo "$(fan_name "${p#pwm}") ($p) -> 100 %"
    changed=1
  done < <(headers)
  [ "$changed" -eq 1 ] || { echo "Nothing changed (no matching fan headers)."; exit 1; }
  echo "Done. Check with: $0 status   (RPM needs a few seconds to settle)"
}

auto() {
  if [ -s "$STATE" ]; then
    while read -r path en duty; do
      [ -e "$path" ] || continue
      echo "$duty" > "$path" 2>/dev/null || true
      echo "$en" > "${path}_enable"
      echo "$(basename "$path") -> restored ($(mode_name "$en"))"
    done < "$STATE"
    rm -f "$STATE"
  else
    echo "No saved settings (fans.sh full wasn't used since boot); switching headers to automatic mode."
    while read -r h p chip; do
      echo 2 > "$h/${p}_enable" 2>/dev/null && echo "$chip $p -> auto" || echo "$chip $p: could not set auto"
    done < <(headers)
  fi
}

case "${1:-status}" in
  status) status ;;
  full) shift; full "$@" ;;
  auto) auto ;;
  *) echo "usage: $0 status | full [pwmN ...] | auto"; exit 2 ;;
esac
