#!/usr/bin/env bash
# 서비스 A·B 와 Keycloak 을 중지한다.
pkill -f -- "-m service_a.app" || true
pkill -f -- "-m service_b.app" || true
pkill -f "keycloak-server/lib/quarkus-run.jar" || pkill -f "io.quarkus.bootstrap.runner.QuarkusEntryPoint" || true
echo "[✓] 중지 완료"
