#!/bin/bash
# Lists the labelling sets under a folder (default ~/querra-data/real), newest first, one per line:
#   <path relative to the folder>  ·  <frames> frames, <reviewed> reviewed
# A set is a folder with frames in images/all (tools/label_drafts.py draft makes them).
BASE="${1:-$HOME/querra-data/real}"
[ -d "$BASE" ] || exit 0
cd "$BASE" || exit 0
find . -maxdepth 4 -type d -path '*/images/all' 2>/dev/null | while read -r d; do
  set_dir="${d%/images/all}"; set_dir="${set_dir#./}"
  n=$(find "$d" -maxdepth 1 -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' \) | wc -l | tr -d ' ')
  [ "$n" -gt 0 ] || continue
  r=0; [ -f "$set_dir/reviewed.txt" ] && r=$(grep -c . "$set_dir/reviewed.txt" | tr -d ' ')
  printf '%s\t%s  ·  %s frames, %s reviewed\n' "$(stat -f %m "$set_dir")" "$set_dir" "$n" "$r"
done | sort -rn | cut -f2-
