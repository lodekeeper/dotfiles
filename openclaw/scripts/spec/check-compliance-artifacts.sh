#!/usr/bin/env bash
set -euo pipefail

usage() {
  cat <<'EOF'
Usage:
  scripts/spec/check-compliance-artifacts.sh --tracker <path> --pr-body <path>

Checks that spec/protocol PR metadata contains compliance references in BOTH:
  1) TRACKER.md ("## Spec Compliance Artifacts" section)
  2) PR body markdown ("## Spec Compliance" section)

Pass criteria:
  - Tracker section exists and includes either:
      - at least one `spec-compliance-*.md` reference, OR
      - explicit N/A (or NA) with a nonempty inline or Reason: explanation
  - PR section exists and includes:
      - `Artifact:` line with either `spec-compliance-*.md` reference OR `N/A`
      - if Artifact is N/A (or NA), a nonempty `Reason:` line is required
      - if Artifact is a file path, a nonempty `Verdict:` line is required

This checks metadata shape only, not artifact existence, provenance, or correctness.

Options:
  --tracker <path>   Path to notes/<feature>/TRACKER.md
  --pr-body <path>   Path to PR body markdown file
  -h, --help         Show this help
EOF
}

fail() {
  echo "❌ $*" >&2
  exit 1
}

ok() {
  echo "✅ $*"
}

extract_h2_section() {
  local file="$1"
  local heading_regex="$2"

  awk -v re="$heading_regex" '
    BEGIN { in_section = 0 }
    {
      line = $0
      lower = tolower(line)
      if (in_section == 0) {
        if (lower ~ re) {
          in_section = 1
          next
        }
      } else {
        if (line ~ /^##[[:space:]]+/) {
          exit
        }
        print line
      }
    }
  ' "$file"
}

has_spec_artifact_ref() {
  local text="$1"
  echo "$text" | grep -Eiq 'spec-compliance-[^[:space:])`]+\.md'
}

has_na_marker() {
  local text="$1"
  # Exclude embedded letters and path components, e.g. "native" or "notes/NA".
  echo "$text" | grep -Eiq '(^|[^[:alnum:]_./-])N/?A($|[^[:alnum:]_./-])'
}

has_nonempty_field() {
  local text="$1"
  local field="$2"
  echo "$text" | grep -Eiq "^[[:space:]*-]*${field}[[:space:]]*:[[:space:]]*[^[:space:]]"
}

has_na_with_reason() {
  local text="$1"
  has_na_marker "$text" || return 1
  # Accept a nonempty inline explanation or a separate populated Reason: field.
  has_nonempty_field "$text" Reason ||
    echo "$text" | grep -Eiq '(^|[^[:alnum:]_./-])N/?A[[:space:]]*\([^)]*[^[:space:]()][^)]*\)'
}

tracker=""
pr_body=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --tracker)
      [[ $# -ge 2 ]] || fail "Missing value for --tracker"
      tracker="$2"
      shift 2
      ;;
    --pr-body)
      [[ $# -ge 2 ]] || fail "Missing value for --pr-body"
      pr_body="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      fail "Unknown argument: $1"
      ;;
  esac
done

[[ -n "$tracker" ]] || fail "--tracker is required"
[[ -n "$pr_body" ]] || fail "--pr-body is required"
[[ -f "$tracker" ]] || fail "Tracker file not found: $tracker"
[[ -f "$pr_body" ]] || fail "PR body file not found: $pr_body"

# 1) Tracker checks
tracker_section="$(extract_h2_section "$tracker" '^##[[:space:]]+spec[[:space:]]+compliance[[:space:]]+artifacts.*$')"
[[ -n "${tracker_section//[[:space:]]/}" ]] || fail "Tracker is missing a populated '## Spec Compliance Artifacts' section: $tracker"

if has_spec_artifact_ref "$tracker_section"; then
  ok "Tracker includes spec-compliance artifact reference"
elif has_na_with_reason "$tracker_section"; then
  ok "Tracker includes explicit N/A/reason in Spec Compliance Artifacts"
else
  fail "Tracker Spec Compliance Artifacts section has no artifact reference or N/A reason"
fi

# 2) PR body checks
pr_section="$(extract_h2_section "$pr_body" '^##[[:space:]]+spec[[:space:]]+compliance[[:space:]]*$')"
[[ -n "${pr_section//[[:space:]]/}" ]] || fail "PR body is missing a populated '## Spec Compliance' section: $pr_body"

artifact_line="$(echo "$pr_section" | grep -Ei '^[[:space:]*-]*Artifact[[:space:]]*:' | head -n1 || true)"
[[ -n "$artifact_line" ]] || fail "PR body Spec Compliance section missing 'Artifact:' line"

if has_spec_artifact_ref "$artifact_line"; then
  has_nonempty_field "$pr_section" Verdict || fail "PR body Spec Compliance section missing nonempty 'Verdict:' line"
  ok "PR body includes Spec Compliance artifact reference + Verdict"
elif has_na_marker "$artifact_line"; then
  has_nonempty_field "$pr_section" Reason || fail "Artifact is N/A but PR Spec Compliance section is missing nonempty 'Reason:' line"
  ok "PR body includes Spec Compliance N/A + Reason"
else
  fail "PR body Artifact line must reference spec-compliance-*.md or N/A"
fi

ok "Compliance artifact presence check passed (tracker + PR body)"
