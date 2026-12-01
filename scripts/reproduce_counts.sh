#!/usr/bin/env bash
# One-command, outcome-blind rebuild of every reported dataset count.
#
#   scripts/reproduce_counts.sh [WORKDIR]
#
# Clones the committed tree of this checkout into WORKDIR/repo (uncommitted
# edits are not used), fetches the pinned pilot data commit from the private
# data repository, downloads the three private raw releases there with gh into
# WORKDIR/assets (outside git), and
# runs scripts/reproduce_counts.py in a fresh standard-library venv. Writes
# WORKDIR/out/counts.json and WORKDIR/out/audit.md; exits non-zero on any
# digest or manifest problem. Needs git, gh (authenticated) and Python 3.10+.
set -euo pipefail

src=$(git -C "$(dirname "$0")/.." rev-parse --show-toplevel)
work=$(realpath -m "${1:-$src/../polymarket-liquidity-rebuild}")
slug=diegourda/polymarket-liquidity-public
data_slug=diegourda/polymarket-liquidity
pilot_commit=7f926bf41ba95c566b5c196053b8b6a116b32c07
tags=(public-postchange-20261123-raw reward-baselines-202611-raw reward-change-captures-raw)

case "$src/" in
  "$work/repo/"*) echo "WORKDIR/repo would hold this checkout; pick another WORKDIR" >&2; exit 2 ;;
esac
mkdir -p "$work/assets"
rm -rf "$work/repo" "$work/venv"
git clone -q --no-local "$src" "$work/repo"
if ! git -C "$work/repo" cat-file -e "$pilot_commit^{commit}" 2>/dev/null; then
  git -C "$work/repo" -c credential.helper= -c 'credential.helper=!gh auth git-credential' \
    fetch -q "https://github.com/$data_slug.git" data
fi
git -C "$work/repo" cat-file -e "$pilot_commit^{commit}"

for tag in "${tags[@]}"; do
  gh release download "$tag" -R "$data_slug" -D "$work/assets/$tag" --skip-existing
  gh api "repos/$data_slug/releases/tags/$tag" > "$work/assets/$tag.release.json"
done

python3 -m venv "$work/venv"
cd "$work/repo"
"$work/venv/bin/python" -E -s -m scripts.reproduce_counts \
  --repo "$work/repo" --assets "$work/assets" --out "$work/out"
