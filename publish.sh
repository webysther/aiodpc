#!/usr/bin/env bash
# Publish a release of aiodpc: a GitHub release whose notes are the version's
# section of CHANGELOG.md. Publishing it runs .github/workflows/release.yml,
# which tests, builds and uploads the package to PyPI.
#
# Usage: ./publish.sh VERSION [--dry-run] | list | next
#        ./publish.sh paper [--dry-run]
#
#   ./publish.sh 0.2.0            publish v0.2.0
#   ./publish.sh 0.1.0            v0.1.0 exists: only update its notes
#   ./publish.sh 0.2.0 --dry-run  show the notes and run the checks, change nothing
#   ./publish.sh list             the releases on GitHub, from the newest
#   ./publish.sh next             the next patch, minor and major version
#   ./publish.sh paper            download the PDFs of the paper, as built by
#                                 .github/workflows/paper.yml from the pushed
#                                 commits, to paper-rN.pdf and
#                                 paper-rN-title-page.pdf (ignored by git)
#
# Before publishing, CHANGELOG.md must have a "## [VERSION]" section, and
# __version__ in src/aiodpc/__init__.py must be VERSION; "Unreleased" in its
# title is replaced by today's date and committed. Without that section, its
# "## [Unreleased]" section becomes it: dated, with its compare link, below a
# new empty "## [Unreleased]", and __version__ set to VERSION, in the same
# commit.
set -euo pipefail

readonly CHANGELOG=CHANGELOG.md
readonly VERSION_FILE=src/aiodpc/__init__.py
readonly REPOSITORY_URL=https://github.com/webysther/aiodpc
readonly UNRELEASED_HEADING="## [Unreleased]"
readonly BRANCH=main
# How many releases "list" shows
readonly LIST_LIMIT=20
readonly PAPER_CHANGELOG=docs/paper/CHANGELOG.md
readonly PAPER_WORKFLOW=paper.yml
# What the paper is built from: a change here is a new revision of the paper.
readonly PAPER_FILES=(docs/paper docs/study/figures .github/workflows/paper.yml)

usage() {
  awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"
  exit "${1:-0}"
}
die() {
  echo "error: $*" >&2
  exit 1
}
step() { printf '\n==> %s\n' "$*"; }

# In a dry run, report what would stop the release and go on.
problems=0
check() {
  if $dry_run; then
    echo "[dry-run] would stop: $*" >&2
    problems=$((problems + 1))
  else
    die "$*"
  fi
}
# In a dry run, print the commands that change something instead of running them.
run() {
  if $dry_run; then
    echo "[dry-run] $*"
  else
    "$@"
  fi
}

version=""
dry_run=false
for arg in "$@"; do
  case $arg in
    -n | --dry-run) dry_run=true ;;
    -h | --help) usage ;;
    -*)
      echo "Unknown option: $arg" >&2
      usage 2
      ;;
    *)
      [[ -z $version ]] || usage 2
      version=${arg#v}
      ;;
  esac
done
[[ -n $version ]] || usage 2

# Download the PDFs of the paper that GitHub Actions built from the last
# pushed commit that changed it; build them first when no run did.
publish_paper() {
  local revision commit run_id downloads
  revision=$(sed -n 's/^## r\([0-9][0-9]*\) .*/\1/p' "$PAPER_CHANGELOG" | head -n 1)
  [[ -n $revision ]] || die "$PAPER_CHANGELOG has no revision: add a '## r1 - DATE' section"

  step "Checking the repository"
  [[ -z $(git status --porcelain -- "${PAPER_FILES[@]}") ]] ||
    check "uncommitted changes to the paper: commit them as a new revision first"
  git fetch --quiet origin "$BRANCH"
  git merge-base --is-ancestor HEAD "origin/$BRANCH" ||
    check "HEAD is not on origin/$BRANCH: push first, GitHub Actions builds the PDFs"
  commit=$(git log -1 --format=%H -- "${PAPER_FILES[@]}")
  echo "Revision r$revision, last changed by $(git log -1 --format='%h %s' "$commit")"

  if ! gh workflow view "$PAPER_WORKFLOW" >/dev/null 2>&1; then
    check "the Paper workflow is not on GitHub: push .github/workflows/$PAPER_WORKFLOW"
    echo >&2
    die "dry run: $problems problem(s) would stop the download"
  fi
  run_id=$(gh run list --workflow "$PAPER_WORKFLOW" --commit "$commit" \
    --status success --limit 1 --json databaseId --jq '.[0].databaseId // empty')
  if [[ -z $run_id ]]; then
    step "No build of $(git rev-parse --short "$commit") yet: building origin/$BRANCH"
    if $dry_run; then
      echo "[dry-run] gh workflow run $PAPER_WORKFLOW --ref $BRANCH, then wait for it"
    else
      local head
      head=$(git rev-parse "origin/$BRANCH")
      gh workflow run "$PAPER_WORKFLOW" --ref "$BRANCH"
      for _ in {1..20}; do
        run_id=$(gh run list --workflow "$PAPER_WORKFLOW" --commit "$head" \
          --event workflow_dispatch --limit 1 --json databaseId \
          --jq '.[0].databaseId // empty')
        [[ -n $run_id ]] && break
        sleep 3
      done
      [[ -n $run_id ]] || die "the Paper workflow did not start: check GitHub Actions"
      gh run watch "$run_id" --exit-status
    fi
  fi

  if ((problems)); then
    echo >&2
    die "dry run: $problems problem(s) would stop the download"
  fi
  step "Downloading the PDFs of revision r$revision"
  if $dry_run; then
    echo "[dry-run] gh run download ${run_id:-RUN} --name paper:" \
      "paper-r$revision.pdf, paper-r$revision-title-page.pdf"
    echo
    echo "Dry run: nothing was changed."
    return
  fi
  downloads=$(mktemp -d)
  gh run download "$run_id" --name paper --dir "$downloads"
  mv "$downloads/manuscript.pdf" "paper-r$revision.pdf"
  mv "$downloads/title-page.pdf" "paper-r$revision-title-page.pdf"
  rm -rf "$downloads"
  echo "Done: paper-r$revision.pdf and paper-r$revision-title-page.pdf"
}

# The versions of the tags on GitHub, from the newest.
published_versions() {
  git ls-remote --tags --refs origin 'v*' |
    awk '{ sub(/^refs\/tags\/v/, "", $2); print $2 }' |
    { grep -E '^[0-9]+\.[0-9]+\.[0-9]+$' || true; } |
    sort -t . -k1,1nr -k2,2nr -k3,3nr
}

# The next patch, minor and major version after the latest on GitHub; the
# one that __version__ already holds is marked.
next_versions() {
  local latest major minor patch code_version kind next
  latest=$(published_versions | head -n 1)
  IFS=. read -r major minor patch <<<"${latest:-0.0.0}"
  code_version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$VERSION_FILE")
  for kind in patch minor major; do
    case $kind in
      patch) next=$major.$minor.$((patch + 1)) ;;
      minor) next=$major.$((minor + 1)).0 ;;
      major) next=$((major + 1)).0.0 ;;
    esac
    if [[ $next == "$code_version" ]]; then
      printf '%s %s   (%s)\n' "$kind:" "$next" "$VERSION_FILE"
    else
      printf '%s %s\n' "$kind:" "$next"
    fi
  done
}

cd "$(dirname "$0")"
command -v gh >/dev/null || die "the GitHub CLI (gh) is required"
gh auth status >/dev/null 2>&1 || die "gh is not logged in: run 'gh auth login'"

case $version in
  paper | list | next)
    case $version in
      paper) publish_paper ;;
      list) gh release list --limit "$LIST_LIMIT" ;;
      next) next_versions ;;
    esac
    exit 0
    ;;
esac

[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] ||
  die "invalid version '$version', expected X.Y.Z (e.g. 0.2.0)"
readonly tag="v$version"
readonly heading="## [$version]"
release_date=$(date +%F)
readonly release_date

# The section of a heading in the changelog, without its heading.
changelog_notes() {
  awk -v heading="$1" '
    index($0, heading) == 1 { found = 1; next }
    /^## \[/ || /^\[[0-9]/ || /^\[Unreleased\]:/ { found = 0 }
    found
  ' "$CHANGELOG" | sed '/./,$!d'
}

# Turn the [Unreleased] section of the changelog into the section of the
# version, dated today, with its compare link, below a new empty [Unreleased]
# section comparing the version with HEAD; and set the version of the package.
open_release_section() {
  local previous updated
  previous=$(sed -n 's/^## \[\([0-9][0-9.]*\)\].*/\1/p' "$CHANGELOG" | head -n 1)
  [[ -n $previous ]] || die "$CHANGELOG has no earlier version to compare $version with"
  updated=$(mktemp)
  awk -v from="$UNRELEASED_HEADING" -v to="$heading - $release_date" \
    -v unreleased="[Unreleased]: $REPOSITORY_URL/compare/v$version...HEAD" \
    -v link="[$version]: $REPOSITORY_URL/compare/v$previous...v$version" '
      $0 == from { print; print ""; $0 = to }
      /^\[Unreleased\]:/ { print unreleased; $0 = link; linked = 1 }
      !linked && /^\[[0-9]/ { print unreleased; print link; linked = 1 }
      { print }
    ' "$CHANGELOG" >"$updated"
  mv "$updated" "$CHANGELOG"
  updated=$(mktemp)
  awk -v version="$version" '
    /^__version__ = "/ { $0 = "__version__ = \"" version "\"" }
    { print }
  ' "$VERSION_FILE" >"$updated"
  mv "$updated" "$VERSION_FILE"
}

notes_file=$(mktemp)
trap 'rm -f "$notes_file"' EXIT
from_unreleased=false
changelog_notes "$heading" >"$notes_file"
if [[ -z $(tr -d '[:space:]' <"$notes_file") ]]; then
  changelog_notes "$UNRELEASED_HEADING" >"$notes_file"
  [[ -n $(tr -d '[:space:]' <"$notes_file") ]] ||
    die "$CHANGELOG has no notes for $version: add a '$UNRELEASED_HEADING' section"
  from_unreleased=true
fi

step "Notes of $tag"
cat "$notes_file"

# An existing release only gets its notes updated.
if gh release view "$tag" >/dev/null 2>&1; then
  $from_unreleased && die "$tag is already published, and $CHANGELOG has no '$heading' section"
  step "$tag is already published: updating its notes"
  run gh release edit "$tag" --notes-file "$notes_file"
  $dry_run || echo "Done: $(gh release view "$tag" --json url --jq .url)"
  exit 0
fi

step "Checking the repository"
[[ $(git branch --show-current) == "$BRANCH" ]] ||
  check "not on the $BRANCH branch"
[[ -z $(git status --porcelain) ]] ||
  check "uncommitted changes: commit or stash them first"
git fetch --quiet origin "$BRANCH"
git merge-base --is-ancestor "origin/$BRANCH" HEAD ||
  check "$BRANCH is behind origin/$BRANCH: pull first"
code_version=$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$VERSION_FILE")
if $from_unreleased; then
  echo "The $UNRELEASED_HEADING section becomes $version; $VERSION_FILE: $code_version -> $version"
else
  [[ $code_version == "$version" ]] ||
    check "$VERSION_FILE has version $code_version, not $version"
fi
git ls-remote --exit-code --tags origin "refs/tags/$tag" >/dev/null &&
  check "the tag $tag already exists on GitHub"

step "Running the checks"
bin=""
[[ -x .venv/bin/python ]] && bin=.venv/bin/
"${bin}ruff" format --check .
"${bin}ruff" check .
"${bin}mypy"
"${bin}pytest" -q

if ((problems)); then
  echo >&2
  die "dry run: $problems problem(s) would stop the release"
fi

if $from_unreleased; then
  step "Turning the $UNRELEASED_HEADING section of $CHANGELOG into $version"
  if $dry_run; then
    echo "[dry-run] '$UNRELEASED_HEADING' -> '$heading - $release_date', its compare link," \
      "__version__ = \"$version\" in $VERSION_FILE, commit"
  else
    open_release_section
    git commit --quiet -m "Release $version" -- "$CHANGELOG" "$VERSION_FILE"
  fi
elif grep -qxF "$heading - Unreleased" "$CHANGELOG"; then
  step "Dating the $version section of $CHANGELOG"
  if $dry_run; then
    echo "[dry-run] '$heading - Unreleased' -> '$heading - $release_date', commit"
  else
    dated=$(mktemp)
    awk -v from="$heading - Unreleased" -v to="$heading - $release_date" \
      '$0 == from { $0 = to } { print }' "$CHANGELOG" >"$dated"
    mv "$dated" "$CHANGELOG"
    git commit --quiet -m "Release $version" -- "$CHANGELOG"
  fi
fi

step "Publishing $tag"
run git push --quiet origin "$BRANCH"
run gh release create "$tag" --title "$tag" --notes-file "$notes_file" \
  --target "$(git rev-parse HEAD)"
if $dry_run; then
  echo
  echo "Dry run: nothing was changed."
  exit 0
fi

step "Waiting for the PyPI publication"
run_id=""
for _ in {1..20}; do
  run_id=$(gh run list --workflow release.yml --branch "$tag" --limit 1 \
    --json databaseId --jq '.[0].databaseId // empty')
  [[ -n $run_id ]] && break
  sleep 3
done
[[ -n $run_id ]] || die "the Release workflow did not start: check GitHub Actions"
gh run watch "$run_id" --exit-status
echo
echo "Published: https://pypi.org/project/aiodpc/$version/"
