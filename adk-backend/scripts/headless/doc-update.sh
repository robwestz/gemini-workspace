#!/usr/bin/env bash
# Usage: ./scripts/headless/doc-update.sh [file-or-directory]
# Generates contextual docs based on decision journal.
#
# Arguments:
#   $1 - File or directory path to document (default: current directory)
#
# Output: Markdown documentation written to stdout or .context.md files

set -euo pipefail

WORKSPACE_ROOT="${WORKSPACE_ROOT:-C:/Users/robin/workspace/gemini-workspace}"
DECISIONS_DIR="${WORKSPACE_ROOT}/memory/decisions"
TARGET="${1:-.}"

if [[ ! -d "$DECISIONS_DIR" ]]; then
    echo "No decisions directory found at $DECISIONS_DIR"
    echo "Start recording decisions to enable contextual documentation."
    exit 0
fi

DECISION_COUNT=$(find "$DECISIONS_DIR" -name "*.md" -type f 2>/dev/null | wc -l)
echo "# Contextual Documentation"
echo ""
echo "*Generated $(date +%Y-%m-%d\ %H:%M) from ${DECISION_COUNT} decision records.*"
echo ""

# Function to find relevant decisions for a file
find_decisions_for_file() {
    local file="$1"
    local basename
    basename=$(basename "$file")
    local stem="${basename%.*}"

    echo "## \`$file\`"
    echo ""

    local found=0
    while IFS= read -r decision_file; do
        local content
        content=$(cat "$decision_file" 2>/dev/null || true)

        # Check if the decision mentions this file or its stem
        if echo "$content" | grep -qi "$stem" 2>/dev/null; then
            local title
            title=$(head -1 "$decision_file" | sed 's/^# //')
            local date_line
            date_line=$(grep -m1 "^\*\*Date:\*\*" "$decision_file" 2>/dev/null | sed 's/\*\*Date:\*\* //')

            echo "### $title"
            echo "*${date_line:-unknown date}*"
            echo ""

            # Extract decision section
            sed -n '/^## Decision$/,/^## /p' "$decision_file" 2>/dev/null | head -10 | grep -v "^## "
            echo ""
            found=1
        fi
    done < <(find "$DECISIONS_DIR" -name "*.md" -type f 2>/dev/null | sort)

    if [[ $found -eq 0 ]]; then
        echo "No related decisions found for this file."
        echo ""
    fi
}

# Process target
if [[ -f "$TARGET" ]]; then
    find_decisions_for_file "$TARGET"
elif [[ -d "$TARGET" ]]; then
    echo "Scanning directory: $TARGET"
    echo ""

    # Process key source files
    while IFS= read -r src_file; do
        find_decisions_for_file "$src_file"
    done < <(find "$TARGET" -maxdepth 3 -type f \( -name "*.py" -o -name "*.ts" -o -name "*.js" \) 2>/dev/null | head -20 | sort)

    if [[ $DECISION_COUNT -gt 0 ]]; then
        echo "---"
        echo ""
        echo "## All Decisions"
        echo ""
        while IFS= read -r decision_file; do
            local_title=$(head -1 "$decision_file" | sed 's/^# //')
            local_date=$(grep -m1 "^\*\*Date:\*\*" "$decision_file" 2>/dev/null | sed 's/\*\*Date:\*\* //' || echo "unknown")
            echo "- **${local_title}** (${local_date}) — \`$(basename "$decision_file")\`"
        done < <(find "$DECISIONS_DIR" -name "*.md" -type f 2>/dev/null | sort -r)
        echo ""
    fi
else
    echo "Target not found: $TARGET"
    exit 1
fi
