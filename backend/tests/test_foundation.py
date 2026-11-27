"""Foundation tests: config, security, ORM metadata, and health endpoints."""

import pytest

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_api_key,
    hash_password,
    sanitize_csv_cell,
    verify_password,
)
from app.models import Base


def test_password_hashing_and_verification():
    hashed = hash_password("EnterprisePass!2026")
    assert hashed != "EnterprisePass!2026"
    assert verify_password("EnterprisePass!2026", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_jwt_access_and_refresh_tokens():
    access = create_access_token("user-123", organization_id="org-456", role="admin")
    payload = decode_token(access)
    assert payload["sub"] == "user-123"
    assert payload["org_id"] == "org-456"
    assert payload["type"] == "access"

    refresh = create_refresh_token("user-123", organization_id="org-456")
    r_payload = decode_token(refresh)
    assert r_payload["type"] == "refresh"
    assert "jti" in r_payload


def test_api_key_generation_and_csv_sanitization():
    full_key, key_hash, prefix = generate_api_key()
    assert full_key.startswith("ciq_live_")
    assert len(key_hash) == 64
    assert full_key.startswith(prefix)

    assert sanitize_csv_cell("=CMD()") == "'=CMD()"
    assert sanitize_csv_cell("+1234") == "'+1234"
    assert sanitize_csv_cell("-1234") == "'-1234"
    assert sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert sanitize_csv_cell("normal_customer_id") == "normal_customer_id"


def test_orm_tables_registered():
    expected_tables = {
        "organizations",
        "users",
        "roles",
        "memberships",
        "refresh_tokens",
        "api_keys",
        "audit_logs",
        "customers",
        "datasets",
        "dataset_versions",
        "training_runs",
        "model_versions",
        "predictions",
        "prediction_explanations",
        "retention_recommendations",
        "retention_actions",
        "reports",
    }
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))


@pytest.mark.asyncio
async def test_health_endpoint(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["service"] == "Retenlyx"
