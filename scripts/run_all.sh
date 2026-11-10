#!/usr/bin/env bash
# Keycloak(8080) + 서비스 A(5001) + 서비스 B(5002) 를 백그라운드로 실행한다.
# 사용법: scripts/run_all.sh          (중지: scripts/stop_all.sh)
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p logs

export JAVA_HOME="${JAVA_HOME:-/Library/Java/JavaVirtualMachines/temurin-17.jdk/Contents/Home}"
export KC_BOOTSTRAP_ADMIN_USERNAME=admin KC_BOOTSTRAP_ADMIN_PASSWORD=admin

if ! curl -sf http://localhost:8080/realms/master >/dev/null; then
  echo "[*] Keycloak 시작 (http://localhost:8080) ..."
  nohup keycloak-server/bin/kc.sh start-dev --http-port 8080 > logs/keycloak.log 2>&1 &
  until curl -sf http://localhost:8080/realms/master >/dev/null; do sleep 2; done
fi
echo "[✓] Keycloak 실행 중"

.venv/bin/python scripts/setup_keycloak.py 2>/dev/null | tail -1

for svc in a b; do
  port=$([ "$svc" = a ] && echo 5001 || echo 5002)
  if ! curl -s -o /dev/null "http://localhost:$port/login"; then
    nohup .venv/bin/python -m "service_$svc.app" > "logs/service_$svc.log" 2>&1 &
  fi
done
sleep 2
echo "[✓] Service A: http://localhost:5001   Service B: http://localhost:5002"
echo "    테스트 계정: alice / alice1234,  bob / bob1234   (Keycloak 관리자: admin / admin)"
