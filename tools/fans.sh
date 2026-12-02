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
  local -a done_h=() done_p=() before=()
  while read -r h p chip; do
    if [ "${#want[@]}" -gt 0 ] && [[ ! " ${want[*]} " =~ \ $p\  ]]; then continue; fi
    n=${p#pwm}
    # remember the original mode/duty once, so `auto` can restore it
    grep -q "^$h/$p " "$STATE" || echo "$h/$p $(cat "$h/${p}_enable") $(cat "$h/$p")" >> "$STATE"
    before+=("$(cat "$h/fan${n}_input" 2>/dev/null || echo -)")
    # 1st choice: mode 0 = "no fan speed control, full power" (hwmon ABI; what the BIOS fan test does)
    if echo 0 > "$h/${p}_enable" 2>/dev/null && [ "$(cat "$h/${p}_enable")" = "0" ]; then
      how="full-power mode"
    else
      # fallback: manual mode at maximum duty
      echo 1 > "$h/${p}_enable" 2>/dev/null || true
      echo 255 > "$h/$p" 2>/dev/null || true
      how="manual 255"
      if [ "$(cat "$h/${p}_enable")" != "1" ] || [ "$(cat "$h/$p")" -lt 250 ]; then
        how="REJECTED by the chip (enable=$(cat "$h/${p}_enable") duty=$(cat "$h/$p"))"
      fi
    fi
    echo "$(fan_name "$n") ($p): $how"
    done_h+=("$h"); done_p+=("$p"); changed=1
  done < <(headers)
  [ "$changed" -eq 1 ] || { echo "Nothing changed (no matching fan headers)."; exit 1; }

  # verify: did the fans actually speed up?
  echo "Waiting ${FAN_SETTLE:-6}s for the fans to spin up..."
  sleep "${FAN_SETTLE:-6}"
  local i slow=0
  for i in "${!done_h[@]}"; do
    h=${done_h[$i]}; p=${done_p[$i]}; n=${p#pwm}
    after=$(cat "$h/fan${n}_input" 2>/dev/null || echo -)
    [ "$after" = "-" ] || [ "${before[$i]}" = "-" ] || [ "${before[$i]}" -eq 0 ] && {
      echo "  $(fan_name "$n"): no rpm reading (nothing connected?)"; continue; }
    pct=$(( (after - before[i]) * 100 / before[i] ))
    echo "  $(fan_name "$n"): ${before[$i]} -> $after rpm (${pct}%)"
    [ "$pct" -ge 10 ] || slow=1
  done
  if [ "$slow" -eq 1 ]; then
    cat <<'EOT'
Some fans did not speed up. Possible reasons:
  - The fan was already at its maximum (compare with the rpm in the BIOS fan test).
  - The BIOS/ACPI keeps control of the fan chip and overrides the OS (common on Gigabyte boards).
    Check `dmesg | grep -i it87`, and in the BIOS set Smart Fan control for that header to "Manual"
    or a flat curve, then try again.
  - Dynamix Auto Fan Control (or another tool) is setting the fans back.
EOT
  fi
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
