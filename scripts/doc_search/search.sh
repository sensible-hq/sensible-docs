#!/usr/bin/env bash
# Run search.py in a private virtual environment under ~/.cache/doc-search, creating it on first use.
# The environment is shared by every worktree; each worktree keeps its own index in .cache/doc-search/.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
home="${DOC_SEARCH_HOME:-$HOME/.cache/doc-search}"
venv="$home/venv"
stamp="$venv/.requirements.sha256"
want="$(sha256sum "$here/requirements.txt" | cut -d' ' -f1)"

if [[ ! -x "$venv/bin/python" || "$(cat "$stamp" 2>/dev/null)" != "$want" ]]; then
  echo "[doc-search] setting up $venv (one time, about a minute)" >&2
  mkdir -p "$home"
  # --without-pip because Debian's python3 lacks ensurepip; the system pip installs into the venv instead.
  [[ -x "$venv/bin/python" ]] || /usr/bin/env python3 -m venv --without-pip "$venv"
  python3 -m pip --python "$venv/bin/python" install -q -r "$here/requirements.txt" >&2
  echo "$want" > "$stamp"
fi

exec "$venv/bin/python" "$here/search.py" "$@"
