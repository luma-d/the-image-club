#!/usr/bin/env bash
# One-command deploy: rebuild from content/*.md, push source + publish Pages.
# Usage: ./deploy.sh "what changed"
#
# Auth: the token is read from the GITHUB_TOKEN environment variable and handed
# to git through a one-shot credential helper. It is never written into the
# remote URL, never stored in a file, and never printed in log output.
set -euo pipefail
cd "$(dirname "$0")"

REMOTE="https://github.com/luma-d/the-image-club.git"

if [ -z "${GITHUB_TOKEN:-}" ]; then
  echo "deploy.sh: GITHUB_TOKEN is not set in this environment." >&2
  echo "Export the token for this shell, then re-run ./deploy.sh." >&2
  exit 1
fi

# Empty helper first clears any configured store (keychain, store, cache) so
# the token is not cached on disk; the second helper feeds it for this call only.
git_remote() {
  git \
    -c credential.helper= \
    -c credential.helper='!f() { echo username=x-access-token; echo "password=$GITHUB_TOKEN"; }; f' \
    "$@"
}

python3 build.py
git add -A
git commit -m "${1:-content update}" || echo "(nothing to commit)"

BRANCH=$(git symbolic-ref --short HEAD 2>/dev/null || echo "detached HEAD")
echo "==> source: ${BRANCH} @ $(git rev-parse --short HEAD) -> ${REMOTE} master"
git_remote push "$REMOTE" HEAD:refs/heads/master

COMMIT=$(git commit-tree "$(git rev-parse HEAD:docs)" -m "GitHub Pages site")
echo "==> site:   docs/ @ ${COMMIT} -> ${REMOTE} gh-pages"
git_remote push -f "$REMOTE" "${COMMIT}:refs/heads/gh-pages"

echo
echo "==> remote tips after push:"
git_remote ls-remote --heads "$REMOTE"
echo
echo "Deployed: https://luma-d.github.io/the-image-club/"
