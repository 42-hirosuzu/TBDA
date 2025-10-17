# Parametric 3D Variants - Development Makefile
# Cross-platform dev target (WSL/macOS/Linux/Windows)

SHELL := /usr/bin/env bash

PORT_SERVER ?= 8787
PORT_CLIENT ?= 5173
OPEN_BROWSER ?= 1  # set 0 to skip browser opening

.PHONY: setup dev dev-server dev-client test docker clean help info docker-stop test-headed

# 初回セットアップ
setup:
	@echo "Setting up development environment..."
	@cd server && python -m venv .venv2 || true
	@cd server && .\.venv2\Scripts\python -m pip install -e .[dev] || true
	@cd client && npm install
	@echo "Setup complete! Run 'make dev' to start development servers."

# 開発サーバ起動（サーバのみ）
dev-server:
	@echo "Starting FastAPI server on http://localhost:$(PORT_SERVER)"
	@cd server && .\.venv2\Scripts\python -m uvicorn app.main:app --reload --host 0.0.0.0 --port $(PORT_SERVER) || python3 -m uvicorn app.main:app --port $(PORT_SERVER) --reload --app-dir server

# 開発クライアント起動
dev-client:
	@echo "Starting Vite client on http://localhost:$(PORT_CLIENT)"
	@cd client && npm run dev

# 両方同時起動（クロスプラットフォーム）
dev:
	@echo "Starting development servers..."
	@echo "Server: http://localhost:$(PORT_SERVER)"
	@echo "Client: http://localhost:$(PORT_CLIENT)"
	( \
		python3 -m uvicorn app.main:app --port $(PORT_SERVER) --reload --app-dir server \
	) & \
	SRV=$$!; \
	( cd client && npm run dev -- --host ) & \
	CLI=$$!; \
	if [ "$(OPEN_BROWSER)" = "1" ]; then \
	  URL="http://localhost:$(PORT_CLIENT)"; \
	  if command -v wslview >/dev/null 2>&1; then wslview $$URL || true; \
	  elif command -v xdg-open >/dev/null 2>&1; then xdg-open $$URL || true; \
	  elif command -v open >/dev/null 2>&1; then open $$URL || true; \
	  elif command -v powershell.exe >/dev/null 2>&1; then powershell.exe start $$URL || true; \
	  fi; \
	fi; \
	trap 'kill $$CLI $$SRV 2>/dev/null' INT TERM; \
	wait $$CLI $$SRV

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
	@bash -lc 'rm -rf server/.venv2 client/node_modules client/dist assets/cache/* 2>/dev/null || true'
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
