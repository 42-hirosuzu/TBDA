#!/usr/bin/env bash
set -euo pipefail

# ディレクトリ存在チェック
[ -d scripts ] || { echo "scripts/ ディレクトリが見つかりません。ルートで実行してください。"; exit 1; }

# 既存の exclude をバックアップ
if [ -f scripts/snapshot.exclude ]; then
  cp -f scripts/snapshot.exclude scripts/snapshot.exclude.bak
fi

# ★ 全見せ版：最小限の除外だけにする（依存物・生成物・ゴミ）
cat > scripts/snapshot.exclude <<'EOF'
# --- Full Visibility (minimal ignore) ---
.git/
.git/**

node_modules/
**/node_modules/**

dist/
build/
out/
.cache/
.vite/
coverage/

.venv/
**/__pycache__/**

.DS_Store
Thumbs.db
*.log
*.lock
*.tmp
EOF

# repo_snapshot.sh の既定 INCLUDE_REGEX を ".*" に（なければ作らない。実行時に指定）
# 既存のスクリプトは触らず、今回は環境変数で全見せを実行
INCLUDE_REGEX='.*' SKIP_SHA=1 bash scripts/repo_snapshot.sh || {
  echo
  echo "⚠️ repo_snapshot.sh の実行に失敗しました。スクリプトの場所/権限を確認してください。"
  echo "   手動実行例: INCLUDE_REGEX='.*' bash scripts/repo_snapshot.sh"
  exit 1
}

echo "✅ 全見せ版スナップショットの作成を実行しました。"
echo "  - 除外ファイル: scripts/snapshot.exclude"
echo "  - 旧版バックアップ: scripts/snapshot.exclude.bak（存在する場合）"
