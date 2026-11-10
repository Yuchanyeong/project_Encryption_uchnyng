# Encryption_project

암호학 수업(박기석 교수) Keycloak SSO 과제. 작업 전 항상 아래 문서를 기준으로 삼는다.
과제 요구사항, 프로젝트 결정 사항, 강의 1–8강 정리, 과제와 강의의 연결이 모두 들어 있다.

@docs/COURSE_SUMMARY.md

## 실행
- Keycloak: `scripts/run_all.sh` (또는 `JAVA_HOME=/Library/Java/JavaVirtualMachines/temurin-17.jdk/Contents/Home keycloak-server/bin/kc.sh start-dev --http-port 8080`)
- Keycloak 설정: `.venv/bin/python scripts/setup_keycloak.py`
- 테스트: `.venv/bin/pytest -q`
- 강의 PDF 1·2강은 열기 비밀번호가 걸려 있다. 읽을 때는 `pdftoppm -upw <비밀번호>`로 렌더링한다 (비밀번호는 사용자에게 확인).
