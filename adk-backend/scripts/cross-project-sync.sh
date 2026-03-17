#!/usr/bin/env bash
# cross-project-sync.sh — Sync lessons from another workspace into this one.
#
# Usage: ./scripts/cross-project-sync.sh /path/to/other/workspace [project-name]
#
# Copies memory/lessons.md content from the source workspace, tags all entries
# with the source project name, and merges into the local memory/lessons.md
# while avoiding duplicates.

set -euo pipefail

# --- Configuration ---

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCAL_WORKSPACE="${WORKSPACE_ROOT:-$(cd "$SCRIPT_DIR/.." && pwd)}"
LOCAL_LESSONS="${LOCAL_WORKSPACE}/memory/lessons.md"

# --- Argument parsing ---

if [[ $# -lt 1 ]]; then
    echo "Usage: $0 <source-workspace-path> [project-name]"
    echo ""
    echo "  source-workspace-path  Path to the source workspace containing memory/lessons.md"
    echo "  project-name           Name to tag imported lessons with (default: directory name)"
    echo ""
    echo "Example: $0 /home/user/other-project my-other-project"
    exit 1
fi

SOURCE_WORKSPACE="$1"
SOURCE_LESSONS="${SOURCE_WORKSPACE}/memory/lessons.md"

# Derive project name from directory if not provided
if [[ $# -ge 2 ]]; then
    PROJECT_NAME="$2"
else
    PROJECT_NAME="$(basename "$SOURCE_WORKSPACE")"
fi

# --- Validation ---

if [[ ! -d "$SOURCE_WORKSPACE" ]]; then
    echo "ERROR: Source workspace not found: $SOURCE_WORKSPACE"
    exit 1
fi

if [[ ! -f "$SOURCE_LESSONS" ]]; then
    echo "ERROR: No lessons file found at: $SOURCE_LESSONS"
    exit 1
fi

# Ensure local memory directory exists
mkdir -p "$(dirname "$LOCAL_LESSONS")"

# Create local lessons file if it doesn't exist
if [[ ! -f "$LOCAL_LESSONS" ]]; then
    echo "# Lessons Learned" > "$LOCAL_LESSONS"
    echo "" >> "$LOCAL_LESSONS"
    echo "Created local lessons file: $LOCAL_LESSONS"
fi

# --- Sync logic ---

echo "============================================"
echo "  Cross-Project Knowledge Sync"
echo "  $(date '+%Y-%m-%d %H:%M')"
echo "============================================"
echo ""
echo "Source:  $SOURCE_WORKSPACE"
echo "Project: @${PROJECT_NAME}"
echo "Target:  $LOCAL_LESSONS"
echo ""

# Read existing local content for duplicate detection
LOCAL_CONTENT="$(cat "$LOCAL_LESSONS")"

# Counters
IMPORTED=0
SKIPPED=0
TOTAL=0

# Temporary file for new entries
TEMP_FILE="$(mktemp)"
trap 'rm -f "$TEMP_FILE"' EXIT

CURRENT_CATEGORY=""

while IFS= read -r line; do
    # Track category headers
    if [[ "$line" =~ ^##[[:space:]](.+)$ ]]; then
        CURRENT_CATEGORY="${BASH_REMATCH[1]}"
        continue
    fi

    # Only process lesson entry lines (starting with "- [")
    if [[ ! "$line" =~ ^-[[:space:]]+\[ ]]; then
        continue
    fi

    TOTAL=$((TOTAL + 1))

    # Check if the entry already has a project tag
    if [[ "$line" =~ @${PROJECT_NAME} ]]; then
        TAGGED_LINE="$line"
    else
        # Add project tag before any trailing parenthetical context
        if [[ "$line" =~ ^(.*)\(Context:(.+)\)$ ]]; then
            TAGGED_LINE="${BASH_REMATCH[1]}@${PROJECT_NAME} (Context:${BASH_REMATCH[2]})"
        else
            TAGGED_LINE="${line} @${PROJECT_NAME}"
        fi
    fi

    # Check for duplicates (check both tagged and untagged versions)
    if echo "$LOCAL_CONTENT" | grep -qF "$line" 2>/dev/null; then
        SKIPPED=$((SKIPPED + 1))
        continue
    fi
    if echo "$LOCAL_CONTENT" | grep -qF "$TAGGED_LINE" 2>/dev/null; then
        SKIPPED=$((SKIPPED + 1))
        continue
    fi

    # Store with category for organized insertion
    echo "CATEGORY:${CURRENT_CATEGORY:-imported}" >> "$TEMP_FILE"
    echo "$TAGGED_LINE" >> "$TEMP_FILE"
    IMPORTED=$((IMPORTED + 1))

done < "$SOURCE_LESSONS"

# --- Apply imports ---

if [[ $IMPORTED -eq 0 ]]; then
    echo "No new entries to import."
    echo "  Total entries in source: $TOTAL"
    echo "  Skipped (duplicates):    $SKIPPED"
    echo ""
    echo "Sync complete. Nothing changed."
    exit 0
fi

# Group entries by category and append to lessons file
CURRENT_CAT=""
while IFS= read -r line; do
    if [[ "$line" =~ ^CATEGORY:(.+)$ ]]; then
        NEW_CAT="${BASH_REMATCH[1]}"
        if [[ "$NEW_CAT" != "$CURRENT_CAT" ]]; then
            CURRENT_CAT="$NEW_CAT"
            SECTION_HEADER="## ${CURRENT_CAT}"

            # Check if the category section already exists in local file
            if ! grep -qF "$SECTION_HEADER" "$LOCAL_LESSONS" 2>/dev/null; then
                echo "" >> "$LOCAL_LESSONS"
                echo "$SECTION_HEADER" >> "$LOCAL_LESSONS"
            fi
        fi
        continue
    fi

    # Append the entry to the file
    # Find the category section and append after it
    if grep -qF "## ${CURRENT_CAT}" "$LOCAL_LESSONS" 2>/dev/null; then
        # Use Python to insert after the section header (portable approach)
        python3 -c "
import sys
content = open('$LOCAL_LESSONS', 'r', encoding='utf-8').read()
header = '## ${CURRENT_CAT}'
idx = content.index(header) + len(header)
# Find end of line after header
nl = content.find('\n', idx)
if nl == -1:
    nl = len(content)
entry = '\n${line}'
content = content[:nl] + entry + content[nl:]
open('$LOCAL_LESSONS', 'w', encoding='utf-8').write(content)
" 2>/dev/null || echo "$line" >> "$LOCAL_LESSONS"
    else
        echo "$line" >> "$LOCAL_LESSONS"
    fi
done < "$TEMP_FILE"

# --- Report ---

echo "Sync Results:"
echo "  Total entries in source: $TOTAL"
echo "  Imported:                $IMPORTED"
echo "  Skipped (duplicates):    $SKIPPED"
echo ""
echo "All imported entries tagged with @${PROJECT_NAME}"
echo ""
echo "============================================"
echo "  Sync complete."
echo "============================================"
