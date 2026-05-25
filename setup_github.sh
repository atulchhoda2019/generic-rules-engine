#!/usr/bin/env bash
# Bootstrap the generic-rules-engine repo and Project board on GitHub.
# Prerequisites:
#   - gh CLI installed and authenticated (`gh auth status` should show you're logged in)
#   - run from inside the rules-engine/ directory
#
# Usage:
#   chmod +x setup_github.sh
#   ./setup_github.sh
#
# Override defaults via env vars:
#   REPO_NAME=my-name VISIBILITY=private ./setup_github.sh

set -euo pipefail

REPO_NAME="${REPO_NAME:-generic-rules-engine}"
VISIBILITY="${VISIBILITY:-public}"   # public | private | internal
PROJECT_TITLE="${PROJECT_TITLE:-Rules Engine Roadmap}"

# --- sanity checks --------------------------------------------------------
command -v gh >/dev/null || { echo "gh CLI not found. Install: https://cli.github.com/"; exit 1; }
gh auth status >/dev/null 2>&1 || { echo "gh not authenticated. Run: gh auth login"; exit 1; }

OWNER=$(gh api user --jq .login)
echo "==> Authenticated as $OWNER"

# --- 1. create repo and push ---------------------------------------------
if gh repo view "$OWNER/$REPO_NAME" >/dev/null 2>&1; then
    echo "==> Repo $OWNER/$REPO_NAME already exists, skipping creation."
else
    echo "==> Creating $VISIBILITY repo $OWNER/$REPO_NAME"
    gh repo create "$REPO_NAME" \
        --"$VISIBILITY" \
        --description "A generic Python rules engine supporting DSL, JSON/YAML, decision tables, and plugin functions." \
        --homepage "https://github.com/$OWNER/$REPO_NAME"
fi

if [ ! -d .git ]; then
    git init -q -b main
fi
git add -A
if git diff --cached --quiet; then
    echo "==> Nothing new to commit."
else
    git -c user.email="${GIT_AUTHOR_EMAIL:-$(gh api user --jq .email // empty)}" \
        -c user.name="${GIT_AUTHOR_NAME:-$OWNER}" \
        commit -q -m "Initial commit: scaffold generic rules engine"
fi

if ! git remote get-url origin >/dev/null 2>&1; then
    git remote add origin "https://github.com/$OWNER/$REPO_NAME.git"
fi
git push -u origin main

REPO_URL="https://github.com/$OWNER/$REPO_NAME"

# --- 2. labels ------------------------------------------------------------
echo "==> Creating labels (idempotent)"
declare -a LABELS=(
    "area:dsl|6E40C9|DSL parser/evaluator"
    "area:loaders|0E8A16|JSON, YAML, and decision-table loaders"
    "area:registry|FBCA04|Plugin-function registry"
    "area:engine|1D76DB|Core engine execution semantics"
    "area:cli|5319E7|Command-line entry point"
    "area:docs|0075CA|Documentation"
    "area:packaging|C2E0C6|pyproject, releases, PyPI"
    "good first issue|7057FF|Good for newcomers"
)
for spec in "${LABELS[@]}"; do
    IFS='|' read -r name color desc <<< "$spec"
    gh label create "$name" --color "$color" --description "$desc" --repo "$OWNER/$REPO_NAME" 2>/dev/null \
        || gh label edit "$name" --color "$color" --description "$desc" --repo "$OWNER/$REPO_NAME" >/dev/null
done

# --- 3. milestones --------------------------------------------------------
echo "==> Creating milestones"
declare -a MILESTONES=(
    "v0.1 — Core foundations"
    "v0.2 — Hardening & docs"
    "v0.3 — Packaging & release"
)
for title in "${MILESTONES[@]}"; do
    # gh has no `milestone create` subcommand; use the API.
    if ! gh api "repos/$OWNER/$REPO_NAME/milestones" --jq '.[].title' | grep -Fxq "$title"; then
        gh api "repos/$OWNER/$REPO_NAME/milestones" -f title="$title" >/dev/null
    fi
done

milestone_number() {
    gh api "repos/$OWNER/$REPO_NAME/milestones" --jq ".[] | select(.title==\"$1\") | .number"
}
M_V01=$(milestone_number "v0.1 — Core foundations")
M_V02=$(milestone_number "v0.2 — Hardening & docs")
M_V03=$(milestone_number "v0.3 — Packaging & release")

# --- 4. issues ------------------------------------------------------------
echo "==> Creating seed issues"
create_issue() {
    local title="$1" milestone="$2" labels="$3" body="$4"
    if gh issue list --repo "$OWNER/$REPO_NAME" --state all --search "in:title \"$title\"" --json title --jq '.[].title' | grep -Fxq "$title"; then
        echo "    - exists: $title"
        return
    fi
    gh issue create --repo "$OWNER/$REPO_NAME" \
        --title "$title" \
        --body "$body" \
        --milestone "$milestone" \
        --label "$labels" >/dev/null
    echo "    + filed:  $title"
}

create_issue "Harden the DSL: fuzz parser and validator" "v0.2 — Hardening & docs" "area:dsl" \
"Property-test that the DSL parser/validator never lets an unsafe AST through:
- All disallowed node types are rejected.
- All non-whitelisted call names are rejected.
- Strings containing AND/OR/NOT are not mangled.

Add a Hypothesis-based test suite under \`tests/test_dsl_fuzz.py\`."

create_issue "Add evaluation tracing for debugging rules" "v0.2 — Hardening & docs" "area:engine" \
"Today \`engine.run\` returns the audit trail of which rules fired but not *why*. Add an opt-in tracer that records, for each evaluation, the condition's truth value and the action's mutations. Surface via \`engine.run(..., trace=True)\`."

create_issue "Loader: support TOML rules files" "v0.1 — Core foundations" "area:loaders,good first issue" \
"Add \`loaders/toml.py\` mirroring \`loaders/json_yaml.py\`, plus a test fixture. \`tomllib\` is in the stdlib on Python 3.11+; fall back to \`tomli\` on older versions."

create_issue "Decision table: support 'set:' columns that reference other facts" "v0.1 — Core foundations" "area:loaders" \
"Right now decision-table \`set:\` cells are parsed as literal JSON/strings. Allow cells prefixed with \`=\` to be DSL expressions evaluated against the current facts, e.g. \`= subtotal * tax_rate\`."

create_issue "Registry: support async plugin functions" "v0.2 — Hardening & docs" "area:registry" \
"Detect coroutine functions and provide an \`await engine.run_async(facts)\` entry point. Sync rules should still work alongside async ones in the same RuleSet."

create_issue "CLI: explain mode showing which rules matched and why" "v0.2 — Hardening & docs" "area:cli" \
"Add \`rules-engine explain --rules ... --facts ...\` that prints, for each rule, whether it matched and the values of every fact it referenced. Useful for debugging large rule files."

create_issue "Docs: write a Getting Started guide" "v0.2 — Hardening & docs" "area:docs,good first issue" \
"Walk a reader from \`pip install\` to running each of the four rule styles. Put it at \`docs/getting-started.md\` and link from the README."

create_issue "Docs: document the DSL grammar and safety guarantees" "v0.2 — Hardening & docs" "area:docs" \
"Codify the grammar from \`src/rules_engine/dsl.py\` into \`docs/dsl.md\`, with examples, the call allowlist, and an explicit threat model (no eval, no attribute access, no imports)."

create_issue "Packaging: publish v0.1.0 to PyPI" "v0.3 — Packaging & release" "area:packaging" \
"Configure \`trusted publishing\` on PyPI and add a release workflow under \`.github/workflows/release.yml\` triggered on tag \`v*\`. Build with \`hatch\` and upload via \`pypa/gh-action-pypi-publish\`."

create_issue "Engine: detect conflicting rules and warn" "v0.3 — Packaging & release" "area:engine" \
"When two rules with the same priority both set the same fact to different values in ALL_MATCH mode, surface a warning. Allow an opt-out via \`Engine(conflict_policy='allow')\`."

# --- 5. Projects (v2) board ----------------------------------------------
echo "==> Creating Project board: $PROJECT_TITLE"
PROJECT_NUMBER=$(gh project list --owner "$OWNER" --format json --jq ".projects[] | select(.title==\"$PROJECT_TITLE\") | .number" 2>/dev/null || true)
if [ -z "${PROJECT_NUMBER}" ]; then
    PROJECT_NUMBER=$(gh project create --owner "$OWNER" --title "$PROJECT_TITLE" --format json --jq .number)
    echo "    + created project #$PROJECT_NUMBER"
else
    echo "    - project already exists (#$PROJECT_NUMBER)"
fi

echo "==> Adding all repo issues to project #$PROJECT_NUMBER"
for issue_url in $(gh issue list --repo "$OWNER/$REPO_NAME" --state open --limit 100 --json url --jq '.[].url'); do
    gh project item-add "$PROJECT_NUMBER" --owner "$OWNER" --url "$issue_url" >/dev/null || true
done

PROJECT_URL="https://github.com/users/$OWNER/projects/$PROJECT_NUMBER"

echo ""
echo "Done."
echo "  Repo:    $REPO_URL"
echo "  Project: $PROJECT_URL"
