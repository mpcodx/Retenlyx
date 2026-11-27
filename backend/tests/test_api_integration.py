"""End-to-end API integration tests: auth, rotation, tenant isolation, datasets, ML, predictions."""

import io

import pytest


@pytest.mark.asyncio
async def test_auth_refresh_rotation_and_tenant_isolation(client):
    # 1. Register Org A
    resp_a = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "alice@orga.com",
            "password": "StrongPassword!123",
            "full_name": "Alice OrgA",
            "organization_name": "Org Alpha",
        },
    )
    assert resp_a.status_code == 201
    tokens_a = resp_a.json()
    headers_a = {"Authorization": f"Bearer {tokens_a['access_token']}"}

    # 2. Refresh token rotation
    ref_resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens_a["refresh_token"]}
    )
    assert ref_resp.status_code == 200
    new_tokens_a = ref_resp.json()
    assert new_tokens_a["refresh_token"] != tokens_a["refresh_token"]

    # Reusing old refresh token must fail
    reuse_resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens_a["refresh_token"]}
    )
    assert reuse_resp.status_code == 401

    # 3. Register Org B
    resp_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "bob@orgb.com",
            "password": "StrongPassword!123",
            "full_name": "Bob OrgB",
            "organization_name": "Org Beta",
        },
    )
    assert resp_b.status_code == 201
    tokens_b = resp_b.json()
    headers_b = {"Authorization": f"Bearer {tokens_b['access_token']}"}

    # 4. Org A creates a customer
    cust_resp = await client.post(
        "/api/v1/customers",
        headers=headers_a,
        json={
            "external_customer_id": "CUST-A-001",
            "full_name": "Alpha Customer",
            "tenure": 5,
            "contract": "Month-to-month",
            "payment_method": "Electronic check",
            "internet_service": "Fiber optic",
            "monthly_charges": 89.5,
            "total_charges": 447.5,
        },
    )
    assert cust_resp.status_code == 201
    cust_id = cust_resp.json()["id"]

    # 5. Strict Tenant Isolation: Org B cannot read or list Org A's customer
    list_b = await client.get("/api/v1/customers", headers=headers_b)
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    get_b = await client.get(f"/api/v1/customers/{cust_id}", headers=headers_b)
    assert get_b.status_code == 404

    # Cross-org header spoofing must be rejected with 403
    spoof_resp = await client.get(
        "/api/v1/customers",
        headers={**headers_b, "X-Organization-ID": tokens_a["organization_id"]},
    )
    assert spoof_resp.status_code == 403


@pytest.mark.asyncio
async def test_e2e_synthetic_dataset_training_approval_promotion_prediction(client, tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFACT_STORAGE_PATH", str(tmp_path / "artifacts"))
    monkeypatch.setenv("DATASET_STORAGE_PATH", str(tmp_path / "datasets"))
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"file:{tmp_path / 'mlruns'}")

    # Register user & org
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "ml@enterprise.com",
            "password": "StrongPassword!123",
            "full_name": "ML Lead",
            "organization_name": "Enterprise Co",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Generate synthetic dataset
    ds_resp = await client.post(
        "/api/v1/datasets/synthetic",
        headers=headers,
        json={"name": "Dev Telco", "n_samples": 240, "seed": 42},
    )
    assert ds_resp.status_code == 201
    ds = ds_resp.json()
    assert ds["is_synthetic"] is True
    dsv_id = ds["versions"][0]["id"]

    # Train models
    train_resp = await client.post(
        "/api/v1/ml/train",
        headers=headers,
        json={
            "dataset_version_id": dsv_id,
            "algorithms": ["logistic_regression", "random_forest"],
            "random_seed": 42,
            "cv_folds": 2,
        },
    )
    assert train_resp.status_code == 201
    assert train_resp.json()["status"] == "completed"

    # List models & approve + promote top candidate
    models_resp = await client.get("/api/v1/ml/models", headers=headers)
    assert models_resp.status_code == 200
    models = models_resp.json()
    assert len(models) == 2
    candidate_id = models[0]["id"]

    # Promoting before approval must fail
    premature = await client.post(f"/api/v1/ml/models/{candidate_id}/promote", headers=headers)
    assert premature.status_code == 400

    approve = await client.post(
        f"/api/v1/ml/models/{candidate_id}/approve",
        headers=headers,
        json={"approved": True, "notes": "Passed validation"},
    )
    assert approve.status_code == 200
    assert approve.json()["stage"] == "Approved"

    promote = await client.post(f"/api/v1/ml/models/{candidate_id}/promote", headers=headers)
    assert promote.status_code == 200
    assert promote.json()["stage"] == "Production"

    # Create customer and run single prediction
    c_resp = await client.post(
        "/api/v1/customers",
        headers=headers,
        json={
            "external_customer_id": "=CMD_INJECTION_TEST",
            "full_name": "Test Customer",
            "tenure": 3,
            "contract": "Month-to-month",
            "payment_method": "Electronic check",
            "internet_service": "Fiber optic",
            "tech_support": "No",
            "monthly_charges": 92.0,
            "total_charges": 276.0,
        },
    )
    assert c_resp.status_code == 201
    c_id = c_resp.json()["id"]

    pred_resp = await client.post(
        "/api/v1/predictions",
        headers=headers,
        json={"customer_id": c_id},
    )
    assert pred_resp.status_code == 201
    pred = pred_resp.json()
    assert pred["explanation"] is not None
    assert len(pred["recommendations"]) >= 1

    # Export CSV and verify CSV formula injection protection
    export_resp = await client.get("/api/v1/predictions/export/csv", headers=headers)
    assert export_resp.status_code == 200
    assert "'=CMD_INJECTION_TEST" in export_resp.text

    # Analytics overview reflects real counts
    overview = await client.get("/api/v1/analytics/overview", headers=headers)
    assert overview.status_code == 200
    assert overview.json()["total_customers"] == 1
    assert overview.json()["total_predictions"] == 1
