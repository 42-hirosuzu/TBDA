# Parametric 3D Variants - Development Makefile
# Windows環境対応（PowerShell使用）

.PHONY: setup dev dev-server dev-client test docker clean help

# 初回セットアップ
setup:
	@echo "Setting up development environment..."
	@cd server && python -m venv .venv2
	@cd server && .\.venv2\Scripts\python -m pip install -e .[dev]
	@cd client && npm install
	@echo "Setup complete! Run 'make dev' to start development servers."

# 開発サーバ起動（サーバのみ）
dev-server:
	@echo "Starting FastAPI server on http://localhost:8787"
	@cd server && .\.venv2\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8787

# 開発クライアント起動
dev-client:
	@echo "Starting Vite client on http://localhost:5173"
	@cd client && npm run dev

# 両方同時起動（推奨）
dev:
	@echo "Starting development servers..."
	@echo "Server: http://localhost:8787"
	@echo "Client: http://localhost:5173"
	@echo "Press Ctrl+C to stop"
	@powershell -Command "Start-Process powershell -ArgumentList '-NoExit', '-Command', 'cd server; .\.venv2\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8787'"
	@powershell -Command "Start-Process powershell -ArgumentList '-NoExit', '-Command', 'cd client; npm run dev'"

# E2Eテスト
test:
	@echo "Running E2E tests..."
	@cd client && npx playwright test

# E2Eテスト（ヘッドあり）
test-headed:
	@echo "Running E2E tests with browser..."
	@cd client && npx playwright test --headed

# Docker起動
docker:
	@echo "Starting Docker containers..."
	@docker compose up --build

# Docker停止
docker-stop:
	@echo "Stopping Docker containers..."
	@docker compose down

# クリーンアップ
clean:
	@echo "Cleaning up..."
	@powershell -Command "if (Test-Path server\.venv2) { Remove-Item -Recurse -Force server\.venv2 }"
	@powershell -Command "if (Test-Path client\node_modules) { Remove-Item -Recurse -Force client\node_modules }"
	@powershell -Command "if (Test-Path client\dist) { Remove-Item -Recurse -Force client\dist }"
	@powershell -Command "if (Test-Path assets\cache) { Remove-Item -Recurse -Force assets\cache\* }"
	@echo "Cleanup complete!"

# プロジェクト情報
info:
	@echo "=== Parametric 3D Variants Project ==="
	@echo "Description: Browser slider → REST API → Grasshopper → GLB → three.js"
	@echo "Tech Stack: FastAPI + Vite + TypeScript + three.js + Docker"
	@echo ""
	@echo "Available commands:"
	@echo "  make setup      - 初回セットアップ"
	@echo "  make dev        - 開発サーバ起動（両方）"
	@echo "  make dev-server - サーバのみ起動"
	@echo "  make dev-client - クライアントのみ起動"
	@echo "  make test       - E2Eテスト実行"
	@echo "  make test-headed- E2Eテスト（ブラウザ表示）"
	@echo "  make docker     - Docker起動"
	@echo "  make docker-stop- Docker停止"
	@echo "  make clean      - クリーンアップ"
	@echo "  make info       - この情報表示"

# ヘルプ（デフォルト）
help: info
