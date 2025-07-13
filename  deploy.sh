cat > deploy.sh << 'EOF'
#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. Очистка Docker: образы, контейнеры, тома и кэш билдера ==="
docker system prune -a --volumes -f
docker builder prune -f

echo
echo "=== 2. Переходим в папку проекта и обновляем код ==="
cd mixai
git pull origin main

echo
echo "=== 3. Сборка и запуск приложения через Docker Compose ==="
docker compose -f docker/docker-compose.prod.yml up -d --build --force-recreate app

echo
echo "=== 4. Просмотр логов приложения ==="
docker compose -f docker/docker-compose.prod.yml logs -f app
EOF
