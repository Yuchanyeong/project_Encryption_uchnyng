"""Keycloak realm / client / user 설정 스크립트 (Admin REST API 사용, 여러 번 실행해도 안전).

실행:  .venv/bin/python scripts/setup_keycloak.py
전제:  Keycloak이 http://localhost:8080 에서 admin/admin 으로 실행 중
결과:  keycloak/realm-export.json 에 설정 결과를 내보낸다 (PPT·제출용 기록).
"""
import json
import pathlib
import sys

import requests

KC = "http://localhost:8080"
REALM = "crypto-sso"
ADMIN_USER, ADMIN_PASS = "admin", "admin"
ROOT = pathlib.Path(__file__).resolve().parent.parent

# 데모용 고정 시크릿 (로컬 실습 전용)
CLIENTS = {
    "service-a": {
        "port": 5001,
        "secret": "service-a-secret",
        "name": "Service A - ECDSA 서명 게시판",
        # 6강 ECDSA: A의 ID 토큰은 ES256(ECDSA P-256 + SHA-256)으로 서명
        "token_alg": "ES256",
    },
    "service-b": {
        "port": 5002,
        "secret": "service-b-secret",
        "name": "Service B - Adaptor Signature 마켓",
        # 2·3강 RSA 서명: B의 ID 토큰은 RS256(RSA PKCS#1 v1.5 + SHA-256)으로 서명
        "token_alg": "RS256",
    },
}
USERS = [
    ("alice", "alice1234", "Alice", "Kim", "alice@example.com"),
    ("bob", "bob1234", "Bob", "Lee", "bob@example.com"),
]


def admin_token() -> str:
    r = requests.post(
        f"{KC}/realms/master/protocol/openid-connect/token",
        data={"grant_type": "password", "client_id": "admin-cli",
              "username": ADMIN_USER, "password": ADMIN_PASS},
        timeout=10,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def main() -> None:
    s = requests.Session()
    s.headers["Authorization"] = f"Bearer {admin_token()}"
    base = f"{KC}/admin/realms"

    # 1) Realm
    if s.get(f"{base}/{REALM}").status_code == 404:
        s.post(base, json={"realm": REALM, "enabled": True}).raise_for_status()
        print(f"[+] realm '{REALM}' 생성")
    s.put(f"{base}/{REALM}", json={
        "realm": REALM,
        "enabled": True,
        "displayName": "Crypto SSO Lab",
        "loginWithEmailAllowed": True,
        "ssoSessionIdleTimeout": 1800,   # SSO 세션 유휴 30분
        "ssoSessionMaxLifespan": 36000,  # SSO 세션 최대 10시간
        "accessTokenLifespan": 300,
    }).raise_for_status()

    # 2) ES256 서명 키 (ecdsa-generated, P-256). RS256 키는 realm 기본으로 이미 존재.
    realm_id = s.get(f"{base}/{REALM}").json()["id"]
    comps = s.get(f"{base}/{REALM}/components",
                  params={"type": "org.keycloak.keys.KeyProvider"}).json()
    if not any(c["providerId"] == "ecdsa-generated" for c in comps):
        s.post(f"{base}/{REALM}/components", json={
            "name": "ecdsa-p256-generated",
            "providerId": "ecdsa-generated",
            "providerType": "org.keycloak.keys.KeyProvider",
            "parentId": realm_id,
            "config": {"priority": ["100"], "enabled": ["true"], "active": ["true"],
                       "ecdsaEllipticCurveKey": ["P-256"]},
        }).raise_for_status()
        print("[+] ES256(P-256) 키 생성")

    # 3) Clients
    for cid, c in CLIENTS.items():
        origin = f"http://localhost:{c['port']}"
        rep = {
            "clientId": cid,
            "name": c["name"],
            "enabled": True,
            "protocol": "openid-connect",
            "publicClient": False,                 # confidential client
            "clientAuthenticatorType": "client-secret",
            "secret": c["secret"],
            "standardFlowEnabled": True,           # Authorization Code Flow
            "directAccessGrantsEnabled": False,
            "implicitFlowEnabled": False,
            "rootUrl": origin,
            "baseUrl": "/",
            "redirectUris": [f"{origin}/*"],
            "webOrigins": [origin],
            "frontchannelLogout": True,
            "attributes": {
                "pkce.code.challenge.method": "S256",
                "post.logout.redirect.uris": f"{origin}/*",
                "frontchannel.logout.url": f"{origin}/frontchannel-logout",
                "frontchannel.logout.session.required": "true",
                "id.token.signed.response.alg": c["token_alg"],
                "access.token.signed.response.alg": c["token_alg"],
            },
        }
        found = s.get(f"{base}/{REALM}/clients", params={"clientId": cid}).json()
        if found:
            s.put(f"{base}/{REALM}/clients/{found[0]['id']}", json=rep).raise_for_status()
            print(f"[=] client '{cid}' 갱신")
        else:
            s.post(f"{base}/{REALM}/clients", json=rep).raise_for_status()
            print(f"[+] client '{cid}' 생성")

    # 4) Users
    for username, pw, first, last, email in USERS:
        found = s.get(f"{base}/{REALM}/users",
                      params={"username": username, "exact": "true"}).json()
        rep = {"username": username, "enabled": True, "firstName": first,
               "lastName": last, "email": email, "emailVerified": True,
               "requiredActions": []}
        if found:
            uid = found[0]["id"]
            s.put(f"{base}/{REALM}/users/{uid}", json=rep).raise_for_status()
        else:
            s.post(f"{base}/{REALM}/users", json=rep).raise_for_status()
            uid = s.get(f"{base}/{REALM}/users",
                        params={"username": username, "exact": "true"}).json()[0]["id"]
            print(f"[+] user '{username}' 생성")
        s.put(f"{base}/{REALM}/users/{uid}/reset-password",
              json={"type": "password", "value": pw, "temporary": False}).raise_for_status()

    # 5) 설정 내보내기 (시크릿 포함 데모 설정이므로 실습 전용)
    exp = s.post(f"{base}/{REALM}/partial-export",
                 params={"exportClients": "true", "exportGroupsAndRoles": "false"})
    exp.raise_for_status()
    out = ROOT / "keycloak" / "realm-export.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(exp.json(), indent=2, ensure_ascii=False))
    print(f"[✓] 완료. 내보낸 설정: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    try:
        main()
    except requests.HTTPError as e:
        print("HTTP 오류:", e.response.status_code, e.response.text[:500], file=sys.stderr)
        sys.exit(1)
