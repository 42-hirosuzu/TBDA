#!/usr/bin/env bash
set -euo pipefail

# ===== ユーザー設定（環境変数で上書き可） =====
INCLUDE_REGEX="${INCLUDE_REGEX:-^server/|^client/(src|tests)/|^scripts/|^docker-compose\.ya?ml$|^playwright\.config\.(ts|js)$|^tsconfig\.json$|^package\.json$|^pyproject\.toml$|^requirements.*\.txt$|^README\.md$|^\.env[^/]*$}"
MAX_BYTES="${MAX_BYTES:-1048576}"         # 1ファイル上限（0で無制限※推奨しない）
MAX_TEXT_FILES="${MAX_TEXT_FILES:-5000}"  # 本文を載せる最大件数
EXCLUDE_FILE="${EXCLUDE_FILE:-$(cd "$(dirname "$0")" && pwd)/snapshot.exclude}"  # 除外ルールの唯一の出所
# =========================================

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TS="$(date +"%Y%m%d_%H%M%S")"
LOGDIR="$ROOT/logs"
OUT_MD="$LOGDIR/ai_snapshot_${TS}.md"
mkdir -p "$LOGDIR"

# 除外ファイルを正規化（CRLF除去・空行/コメント除去・先頭*補正）
CLEAN_EX="$(mktemp)"
if [[ -e "$EXCLUDE_FILE" ]]; then
  sed -e 's/\r$//' "$EXCLUDE_FILE" \
  | awk 'NF && $1 !~ /^#/' \
  | sed -E 's/^\*/.*/' > "$CLEAN_EX"
else
  echo "ERROR: exclude file not found: $EXCLUDE_FILE" >&2
  exit 1
fi

# 1) ディレクトリ構造
{
  echo "■■■ Directory Structure ■■■"
} > "$OUT_MD"

if command -v tree >/dev/null 2>&1; then
  TREE_IGNORE="$(awk '/\/[[:space:]]*$/{gsub(/[[:space:]]/,""); gsub(/\/$/,""); n=split($0,a,"/"); print a[n]}' "$CLEAN_EX" | paste -sd'|' -)"
  if [[ -n "${TREE_IGNORE:-}" ]]; then
    (cd "$ROOT" && tree -a -I "$TREE_IGNORE") >> "$OUT_MD" || true
  else
    (cd "$ROOT" && tree -a) >> "$OUT_MD" || true
  fi
else
  echo "tree コマンドが見つかりません（Ubuntu: sudo apt-get update && sudo apt-get install -y tree）" >> "$OUT_MD"
fi

echo -e "\n----\n■■■ File Contents ■■■" >> "$OUT_MD"

# 2) ファイル列挙（除外ディレクトリは -prune で潜らない）
mapfile -t PRUNE_DIRS < <(awk '/\/[[:space:]]*$/{gsub(/[[:space:]]/,""); gsub(/\/$/,""); print}' "$CLEAN_EX")
prune_args=()
for d in "${PRUNE_DIRS[@]}"; do
  b="${d##*/}"; [[ -n "$b" ]] && prune_args+=( -path "*/$b" -o )
done
((${#prune_args[@]})) && unset 'prune_args[-1]'

ALL_FILES="$(mktemp)"
if ((${#prune_args[@]})); then
  find "$ROOT" \( "${prune_args[@]}" \) -prune -o -type f \
    -not -path "$ROOT/logs/*" \
    -not -path "$ROOT/scripts/ai_snapshot.sh" \
    -printf '%P\n' > "$ALL_FILES"
else
  find "$ROOT" -type f \
    -not -path "$ROOT/logs/*" \
    -not -path "$ROOT/scripts/ai_snapshot.sh" \
    -printf '%P\n' > "$ALL_FILES"
fi
TOTAL_ALL=$(wc -l < "$ALL_FILES" | tr -d ' ')

# 3) 除外（正規表現）
FILTERED_FILES="$(mktemp)"
if [[ -s "$CLEAN_EX" ]]; then
  grep -Ev -f "$CLEAN_EX" "$ALL_FILES" > "$FILTERED_FILES" || true
else
  cp "$ALL_FILES" "$FILTERED_FILES"
fi
TOTAL_AFTER_EX=$(wc -l < "$FILTERED_FILES" | tr -d ' ')

# 4) INCLUDE_REGEX で対象に寄せる（ゼロなら後でフォールバック）
INC_FILES="$(mktemp)"
if [[ -n "${INCLUDE_REGEX:-}" ]]; then
  grep -E "${INCLUDE_REGEX}" "$FILTERED_FILES" > "$INC_FILES" || true
else
  cp "$FILTERED_FILES" "$INC_FILES"
fi
TOTAL_AFTER_INC=$(wc -l < "$INC_FILES" | tr -d ' ')

# 5) 候補集合の決定（必ず何かは出す）
#   - 優先: include結果
#   - 0件なら: filtered全体
#   - それも0なら: 全体
CAND_FILES="$(mktemp)"
if [[ "$TOTAL_AFTER_INC" -gt 0 ]]; then
  cp "$INC_FILES" "$CAND_FILES"
elif [[ "$TOTAL_AFTER_EX" -gt 0 ]]; then
  cp "$FILTERED_FILES" "$CAND_FILES"
else
  cp "$ALL_FILES" "$CAND_FILES"
fi

# 6) テキスト判定で出力（拡張子では絞らない：バイナリは自動スキップ）
#    - grep -Iq でバイナリを弾く
#    - MAX_BYTES/件数制限を守る
is_text() { grep -Iq . "$1" 2>/dev/null; }  # 0なら「テキストっぽい」
printed=0
while IFS= read -r rel; do
  [[ -z "$rel" ]] && continue
  file="$ROOT/$rel"; [[ -f "$file" ]] || continue

  # 速度・実用優先: まず人間が読みたい範囲に重み付け（server/client/src/scripts優先）
  score=0
  [[ "$rel" =~ ^server/ ]] && score=$((score+3))
  [[ "$rel" =~ ^client/src/ ]] && score=$((score+3))
  [[ "$rel" =~ ^scripts/ ]] && score=$((score+2))
  [[ "$rel" =~ \.(py|ts|tsx|js|jsx|json|yml|yaml|toml|ini|conf|env|md|txt|html|css|sql)$ ]] && score=$((score+2))
  printf "%05d\t%s\n" "$((9999-score))" "$rel"
done < "$CAND_FILES" | sort | cut -f2- > "$CAND_FILES.sorted"

while IFS= read -r rel; do
  [[ -z "$rel" ]] && continue
  file="$ROOT/$rel"; [[ -f "$file" ]] || continue

  size=$(stat -c%s "$file" 2>/dev/null || stat -f%z "$file" 2>/dev/null || echo 0)
  if [[ "$MAX_BYTES" -ne 0 && "$size" -gt "$MAX_BYTES" ]]; then
    # 大きすぎるテキストはスキップ表示のみ
    {
      echo ""
      echo "Directory: $(dirname "$rel")"
      echo "File:      $(basename "$rel")"
      echo "---------------------------------"
      echo "[skipped: ${size} bytes > MAX_BYTES=${MAX_BYTES}]"
      echo ""
      echo "----"
    } >> "$OUT_MD"
    ((printed++))
  else
    if is_text "$file"; then
      {
        echo ""
        echo "Directory: $(dirname "$rel")"
        echo "File:      $(basename "$rel")"
        echo "---------------------------------"
        sed 's/\r$//' "$file"
        echo ""
        echo "----"
      } >> "$OUT_MD"
      ((printed++))
    fi
  fi
  [[ "$printed" -ge "$MAX_TEXT_FILES" ]] && break
done < "$CAND_FILES.sorted"

# 7) 最終統計
{
  echo ""
  echo "----"
  echo "■■■ STATS / FILTER CHECK ■■■"
  echo "All files listed:            $TOTAL_ALL"
  echo "After exclude file:          $TOTAL_AFTER_EX"
  echo "After INCLUDE_REGEX:         $TOTAL_AFTER_INC"
  echo "Files with printed content:  $printed (limit MAX_TEXT_FILES=$MAX_TEXT_FILES, MAX_BYTES=$MAX_BYTES)"
  echo "Exclude file used:           $EXCLUDE_FILE"
  echo "INCLUDE_REGEX used:          ${INCLUDE_REGEX}"
} >> "$OUT_MD"

echo "Saved: $OUT_MD (All:$TOTAL_ALL AfterEx:$TOTAL_AFTER_EX AfterInc:$TOTAL_AFTER_INC Printed:$printed)"
rm -f "$CLEAN_EX" "$ALL_FILES" "$FILTERED_FILES" "$INC_FILES" "$CAND_FILES" "$CAND_FILES.sorted"
