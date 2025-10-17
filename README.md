# Parametric 3D Variants

ブラウザのスライダー操作 → REST API 経由で **Grasshopper 定義（.gh）**を実行 → GLB を返し、three.jsで表示を更新。

## 🚀 クイックスタート

### **Makefile使用（推奨）**
```bash
# 初回セットアップ
make setup

# 開発サーバ起動（両方同時）
make dev

# E2Eテスト
make test

# Docker起動
make docker
```

### **手動起動**
```bash
# 1) サーバ起動
cd server
python -m venv .venv2
.\.venv2\Scripts\python -m pip install -e .[dev]
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8787

# 2) クライアント起動（別ターミナル）
cd client
npm i
npm run dev
```

## 📋 Makefileコマンド

| コマンド | 説明 |
|---------|------|
| `make setup` | 初回セットアップ（仮想環境・依存関係） |
| `make dev` | 開発サーバ起動（サーバ+クライアント） |
| `make dev-server` | サーバのみ起動 |
| `make dev-client` | クライアントのみ起動 |
| `make test` | E2Eテスト実行 |
| `make test-headed` | E2Eテスト（ブラウザ表示） |
| `make docker` | Docker起動 |
| `make docker-stop` | Docker停止 |
| `make clean` | クリーンアップ |
| `make info` | プロジェクト情報表示 |

## 🎯 アクセス

- **フロント**: http://localhost:5173
- **API**: http://localhost:8787
- **API仕様**: http://localhost:8787/docs

## 🧪 テスト

### **Makefile使用**
```bash
make test              # ヘッドレス実行
make test-headed        # ブラウザ表示
```

### **npm使用**
```bash
cd client
npm run test:e2e        # ヘッドレス実行
npm run test:e2e:headed # ブラウザ表示
npm run test:e2e:ui     # Playwright UI
npm run test:e2e:debug  # デバッグモード
```

### **Python使用**
```bash
cd server
python -m pytest tests/ -v  # ユニットテスト
```

## 📋 機能

### ✅ 実装済み
- **同期/非同期処理**: 軽い定義は同期、重い定義は非同期ポーリング
- **ETag対応**: `If-None-Match`で304 Not Modified
- **決定論的ID**: 同じパラメータ→同一variantId
- **レート制限**: slowapi使用
- **認証**: Bearer Token（開発時は`dev-token-123`）
- **CORS**: フロントオリジン許可
- **ユニットテスト**: FastAPI APIテスト
- **E2Eテスト**: Playwrightブラウザテスト

### 🔧 設定（server/.env）
```env
ASSET_CACHE_DIR=./assets/cache
DEFINITIONS_DIR=./gh
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
AUTH_TOKENS=dev-token-123,prod-token-456
RATE_LIMIT_STORAGE=memory://
COMPUTE_MODE=mock
COMPUTE_URL=http://localhost:8081
COMPUTE_KEY=your-rhino-compute-key
LOG_LEVEL=INFO
DEBUG=true
```

## 🎯 使い方

1. **ブラウザで http://localhost:5173 を開く**
2. **スライダーを動かす** → `POST /definitions/cabinet/variants`
3. **GLB生成** → `GET /variants/{id}/mesh`
4. **three.jsで描画更新**

## 📊 API仕様

- `GET /definitions` - 定義一覧
- `GET /definitions/{defId}/parameters` - パラメータスキーマ
- `POST /definitions/{defId}/variants` - バリアント作成（201/202）
- `GET /variants/{variantId}` - 状態取得
- `GET /variants/{variantId}/mesh` - GLB配布（ETag対応）

## 🔮 Rhino Compute について

- **開発**: ローカルで無料（Rhino起動/評価版可）
- **本番**: Windows Server で **$0.10/コア/時**（稼働時間課金）
  - 例: 2コア×8h×30日 ≈ $48/月（1インスタンス）

## 🛠️ 技術スタック

- **サーバ**: FastAPI + uvicorn + slowapi + numpy + trimesh
- **フロント**: Vite + TypeScript + three.js
- **テスト**: Playwright + pytest
- **コンテナ**: Docker + docker-compose
- **認証**: Bearer Token
- **キャッシュ**: ETag + If-None-Match
- **ビルド**: Makefile + npm scripts

## 📁 プロジェクト構造

```
web/
├── server/                 # FastAPI サーバ
│   ├── app/               # アプリケーション
│   │   ├── main.py        # メインAPI
│   │   ├── compute_client.py  # Rhino Compute連携
│   │   └── ...
│   ├── tests/             # ユニットテスト
│   ├── pyproject.toml     # Python依存関係
│   └── .env               # 環境設定
├── client/                # Vite + TypeScript + three.js
│   ├── src/main.ts        # メインアプリ
│   ├── tests/e2e.spec.ts  # E2Eテスト
│   └── package.json       # Node.js依存関係
├── gh/                    # Grasshopper定義格納
├── assets/cache/          # GLBキャッシュ
├── logs/                  # ログファイル
├── scripts/               # 開発スクリプト
├── Makefile               # 開発コマンド
├── docker-compose.yml     # Docker設定
└── README.md              # このファイル
```

## 🚀 GitHub セットアップ

### **1) リポジトリ作成**
```bash
# GitHubでリポジトリ作成後
git remote add origin https://github.com/your-username/parametric-3d-variants.git
```

### **2) 初回プッシュ**
```bash
git add .
git commit -m "Initial commit: Parametric 3D Variants"
git branch -M main
git push -u origin main
```

### **3) 継続開発**
```bash
git add .
git commit -m "feat: add new feature"
git push
```

## 📚 参考

- [FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/)
- [slowapi (レート制限)](https://github.com/laurentslima/slowapi)
- [three.js GLTFLoader](https://threejs.org/docs/examples/en/loaders/GLTFLoader.html)
- [Rhino Compute](https://www.rhino3d.com/compute)
- [HTTP ETag/If-None-Match](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/If-None-Match)
- [Playwright Testing](https://playwright.dev/)
- [pytest](https://docs.pytest.org/)