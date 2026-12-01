#!/bin/bash
# Optional helper: print an hwpx/hwp to PDF with Hancom Office HWP for macOS (viewer edition is enough).
# Opens the file, File > Print > Save as PDF, then moves the PDF to <out.pdf>.
# usage: hprint.sh <form.hwpx> <out.pdf>
# Requirements: macOS, Hancom Office HWP, Korean UI (menu labels below are Korean),
#               Accessibility permission for the terminal running this script (System Events UI scripting).
# Notes:
# - Korean or space-containing file names break window-title matching, so a temporary ASCII copy is opened.
# - An empty 'Open' dialog in Hancom blocks printing, so it is closed with Esc first.
# - The default save location of the print dialog has varied (Downloads / Home); Home, Desktop and Documents
#   are searched. Downloads is not searched because terminals often lack permission for it.
# - If another window is printing (sheet open), waits until it finishes.
set -u
SRC="$1"; OUT="$2"
TMPD="${TMPDIR:-/tmp}/hprint.$$"; mkdir -p "$TMPD"
EXT="${SRC##*.}"; BN="hp$$.${EXT}"; ON="hp$$.pdf"
cp "$SRC" "$TMPD/$BN"
HS='tell application "System Events" to tell process "Hancom Office HWP"'

for i in $(seq 1 60); do  # wait for other print sheets to close
  n=$(osascript -e "$HS
  set k to 0
  repeat with w in windows
    set k to k + (count of sheets of w)
  end repeat
  return k
end tell" 2>/dev/null)
  [ -z "$n" ] || [ "$n" = "0" ] && break
  sleep 5
done
osascript -e "$HS
  repeat with w in windows
    if name of w is \"열기\" then
      set frontmost to true
      key code 53
    end if
  end repeat
end tell" >/dev/null 2>&1
open -a "Hancom Office HWP" "$TMPD/$BN"
for i in $(seq 1 40); do
  w=$(osascript -e "$HS to get name of window 1" 2>/dev/null)
  case "$w" in "$BN"*) break;; esac
  sleep 1
done
case "$w" in "$BN"*) ;; *) echo "front Hancom window is not $BN: $w"; exit 2;; esac
sleep 3
osascript <<OSA || exit 3
$HS
  set frontmost to true
  delay 1
  if name of window 1 does not start with "$BN" then error "wrong window"
  click menu item "인쇄..." of menu 1 of menu bar item "파일" of menu bar 1
  repeat 40 times
    if exists sheet 1 of window 1 then exit repeat
    delay 0.5
  end repeat
  delay 4
  set g to group 2 of splitter group 1 of sheet 1 of window 1
  click menu button 1 of g
  delay 1
  click menu item "PDF로 저장…" of menu 1 of menu button 1 of g
  repeat 30 times
    if exists sheet 1 of sheet 1 of window 1 then exit repeat
    delay 0.5
  end repeat
  delay 2
  set sp to splitter group 1 of sheet 1 of sheet 1 of window 1
  set value of text field "별도 저장:" of sp to "$ON"
  delay 0.5
  click button "저장" of sp
  delay 5
  if name of window 1 starts with "$BN" then click menu item "문서 닫기" of menu 1 of menu bar item "파일" of menu bar 1
end tell
OSA
for i in $(seq 1 20); do
  for d in "$HOME" "$HOME/Desktop" "$HOME/Documents"; do
    if [ -f "$d/$ON" ]; then mkdir -p "$(dirname "$OUT")"; mv -f "$d/$ON" "$OUT"; rm -rf "$TMPD"; ls -la "$OUT"; exit 0; fi
  done
  sleep 1
done
echo "PDF not found ($ON). If it was saved to Downloads, move it manually (check the save-location popup)."; exit 4
