#!/bin/bash
# Repository snapshot script for TBDA web project
# Usage: ./repo_snapshot.sh [snapshot_name]

SNAPSHOT_NAME=${1:-"repo"}
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
SNAPSHOT_DIR="logs"
SNAPSHOT_FILE="${SNAPSHOT_DIR}/snapshot_${TIMESTAMP}.txt"
EXCLUDE_FILE="scripts/snapshot.exclude"

echo "Creating repository snapshot: ${SNAPSHOT_NAME}"
echo "Timestamp: ${TIMESTAMP}"
echo "Output: ${SNAPSHOT_FILE}"

# Create snapshot directory if it doesn't exist
mkdir -p "${SNAPSHOT_DIR}"

# Generate repository snapshot
{
    echo "=== TBDA Web Project Repository Snapshot ==="
    echo "Snapshot: ${SNAPSHOT_NAME}"
    echo "Timestamp: ${TIMESTAMP}"
    echo "Date: $(date)"
    echo ""
    
    echo "=== Project Overview ==="
    echo "Project: Parametric 3D Variants (FastAPI + three.js)"
    echo "Description: Browser slider → REST API → Grasshopper → GLB → three.js rendering"
    echo ""
    
    echo "=== Directory Structure ==="
    find . -type d | grep -v node_modules | grep -v __pycache__ | grep -v .git | sort
    echo ""
    
    echo "=== Key Files ==="
    echo "Server:"
    find server -name "*.py" | head -10
    echo ""
    echo "Client:"
    find client -name "*.ts" -o -name "*.js" -o -name "*.json" | head -10
    echo ""
    echo "Config:"
    find . -maxdepth 1 -name "*.yml" -o -name "*.yaml" -o -name "*.json" -o -name "*.md"
    echo ""
    
    echo "=== Dependencies ==="
    echo "Server (Python):"
    if [ -f "server/pyproject.toml" ]; then
        grep -A 20 "dependencies" server/pyproject.toml | head -15
    fi
    echo ""
    echo "Client (Node.js):"
    if [ -f "client/package.json" ]; then
        grep -A 10 "dependencies" client/package.json
    fi
    echo ""
    
    echo "=== Environment Configuration ==="
    echo "Docker Compose:"
    if [ -f "docker-compose.yml" ]; then
        cat docker-compose.yml
    fi
    echo ""
    
    echo "=== Recent Changes ==="
    if [ -d ".git" ]; then
        git log --oneline -10 2>/dev/null || echo "Git log not available"
    else
        echo "Not a git repository"
    fi
    echo ""
    
    echo "=== File Sizes ==="
    find . -type f -size +1M | head -10
    echo ""
    
} > "${SNAPSHOT_FILE}"

echo "Repository snapshot created: ${SNAPSHOT_FILE}"
echo "Snapshot size: $(wc -l < "${SNAPSHOT_FILE}") lines"
