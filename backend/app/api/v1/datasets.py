"""Dataset upload, synthetic generation, validation, and EDA endpoints."""

import uuid
from pathlib import Path
from typing import List

import pandas as pd

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import TenantContext, get_tenant_context, log_audit_event, require_roles
from app.core.config import settings
from app.core.database import get_db
from app.ml.ingestion.cleaner import read_and_clean_raw_csv
from app.ml.ingestion.eda import generate_eda_summary
from app.ml.ingestion.loader import compute_file_sha256, load_csv_dataset
from app.ml.ingestion.synthetic import generate_synthetic_telco_dataset
from app.ml.validation.validator import normalize_dataframe_columns, validate_churn_dataset
from app.models.customer import Customer
from app.models.dataset import Dataset, DatasetVersion
from app.schemas.dataset import DatasetOut, DatasetVersionOut, SyntheticDatasetRequest

router = APIRouter(prefix="/datasets", tags=["Datasets"])


@router.post("/upload", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(...),
    description: str = Form(default=""),
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Upload a CSV dataset, version it, and run schema/quality validation + EDA."""
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Only .csv files are supported"
        )

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit",
        )

    org_dir = settings.dataset_dir / str(ctx.organization.id)
    org_dir.mkdir(parents=True, exist_ok=True)
    target_path = org_dir / f"{uuid.uuid4()}.csv"
    target_path.write_bytes(content)

    try:
        df, cleaning_report = read_and_clean_raw_csv(content)
        # Save cleaned canonical CSV so downstream training/EDA always reads clean data
        df.to_csv(target_path, index=False)
        file_hash = compute_file_sha256(target_path)
    except Exception as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid CSV: {exc}")

    validation_report = validate_churn_dataset(df, require_target=False)
    validation_report["cleaning_report"] = cleaning_report
    eda_summary = generate_eda_summary(df)

    dataset = Dataset(
        organization_id=ctx.organization.id,
        name=name,
        description=description or None,
        source_type="csv",
        is_synthetic=False,
    )
    db.add(dataset)
    await db.flush()

    version = DatasetVersion(
        organization_id=ctx.organization.id,
        dataset_id=dataset.id,
        version_number=1,
        file_path=str(target_path),
        file_hash=file_hash,
        row_count=len(df),
        column_count=len(df.columns),
        validation_status=validation_report["status"],
        validation_report=validation_report,
        eda_summary=eda_summary,
        uploaded_by_user_id=ctx.user.id if ctx.user else None,
    )
    db.add(version)
    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="dataset.uploaded",
        resource_type="dataset",
        resource_id=str(dataset.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
        details={"rows": len(df), "validation_status": validation_report["status"]},
    )
    await db.commit()

    res = await db.execute(
        select(Dataset).options(selectinload(Dataset.versions)).where(Dataset.id == dataset.id)
    )
    return res.scalar_one()


@router.post("/synthetic", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
async def create_synthetic_dataset(
    payload: SyntheticDatasetRequest,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer"])),
    db: AsyncSession = Depends(get_db),
):
    """Generate a clearly-marked synthetic Telco dataset for development and testing."""
    n_samples = max(100, min(payload.n_samples, 20000))
    org_dir = settings.dataset_dir / str(ctx.organization.id)
    org_dir.mkdir(parents=True, exist_ok=True)
    target_path = org_dir / f"synth_{uuid.uuid4()}.csv"

    df = generate_synthetic_telco_dataset(
        n_samples=n_samples, seed=payload.seed, output_path=target_path
    )
    _, file_hash = load_csv_dataset(target_path)
    validation_report = validate_churn_dataset(df, require_target=True)
    eda_summary = generate_eda_summary(df)

    dataset = Dataset(
        organization_id=ctx.organization.id,
        name=f"[SYNTHETIC] {payload.name}",
        description="Synthetic dataset generated for pipeline verification only (not real customer data).",
        source_type="synthetic",
        is_synthetic=True,
    )
    db.add(dataset)
    await db.flush()

    version = DatasetVersion(
        organization_id=ctx.organization.id,
        dataset_id=dataset.id,
        version_number=1,
        file_path=str(target_path),
        file_hash=file_hash,
        row_count=len(df),
        column_count=len(df.columns),
        validation_status=validation_report["status"],
        validation_report=validation_report,
        eda_summary=eda_summary,
        uploaded_by_user_id=ctx.user.id if ctx.user else None,
    )
    db.add(version)
    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="dataset.synthetic_generated",
        resource_type="dataset",
        resource_id=str(dataset.id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
        details={"rows": len(df), "seed": payload.seed},
    )
    await db.commit()

    res = await db.execute(
        select(Dataset).options(selectinload(Dataset.versions)).where(Dataset.id == dataset.id)
    )
    return res.scalar_one()


@router.get("", response_model=List[DatasetOut])
async def list_datasets(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """List all datasets belonging to the active organization."""
    res = await db.execute(
        select(Dataset)
        .options(selectinload(Dataset.versions))
        .where(Dataset.organization_id == ctx.organization.id, Dataset.deleted_at.is_(None))
        .order_by(desc(Dataset.created_at))
    )
    return list(res.scalars().all())


@router.get("/{dataset_id}/validation")
async def get_dataset_validation(
    dataset_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    """Return validation report and EDA summary for the latest version of a dataset."""
    res = await db.execute(
        select(DatasetVersion)
        .where(
            DatasetVersion.dataset_id == dataset_id,
            DatasetVersion.organization_id == ctx.organization.id,
        )
        .order_by(desc(DatasetVersion.version_number))
    )
    version = res.scalars().first()
    if not version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    return {
        "dataset_version_id": str(version.id),
        "version_number": version.version_number,
        "validation_status": version.validation_status,
        "validation_report": version.validation_report,
        "eda_summary": version.eda_summary,
    }


@router.post("/{dataset_id}/validate", response_model=DatasetVersionOut)
async def revalidate_dataset(
    dataset_id: uuid.UUID,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Re-run data validation and EDA on the latest version of a dataset."""
    res = await db.execute(
        select(DatasetVersion)
        .where(
            DatasetVersion.dataset_id == dataset_id,
            DatasetVersion.organization_id == ctx.organization.id,
        )
        .order_by(desc(DatasetVersion.version_number))
    )
    version = res.scalars().first()
    if not version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    df, _ = load_csv_dataset(Path(version.file_path))
    report = validate_churn_dataset(df, require_target=False)
    eda = generate_eda_summary(df)
    version.validation_status = report["status"]
    version.validation_report = report
    version.eda_summary = eda
    await db.commit()
    await db.refresh(version)
    return version


@router.post("/{dataset_id}/import-customers")
async def import_customers_from_dataset(
    dataset_id: uuid.UUID,
    request: Request,
    ctx: TenantContext = Depends(require_roles(["owner", "admin", "ml_engineer", "analyst"])),
    db: AsyncSession = Depends(get_db),
):
    """Import customer records (including observed_churn if labeled) from dataset into Customers."""
    res = await db.execute(
        select(DatasetVersion)
        .where(
            DatasetVersion.dataset_id == dataset_id,
            DatasetVersion.organization_id == ctx.organization.id,
        )
        .order_by(desc(DatasetVersion.version_number))
    )
    version = res.scalars().first()
    if not version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")

    df, _ = load_csv_dataset(Path(version.file_path))
    norm_df = normalize_dataframe_columns(df).head(500)

    existing_res = await db.execute(
        select(Customer.external_customer_id).where(
            Customer.organization_id == ctx.organization.id,
            Customer.deleted_at.is_(None),
        )
    )
    existing_ids = set(existing_res.scalars().all())

    imported = 0
    for idx, row in norm_df.iterrows():
        ext_id = str(row.get("customerID") or f"IMP-{str(dataset_id)[:6]}-{idx + 1}").strip()
        if ext_id in existing_ids:
            continue
        existing_ids.add(ext_id)

        observed = None
        if "Churn" in norm_df.columns and str(row.get("Churn", "")).strip() != "":
            val = str(row["Churn"]).strip().lower()
            if val in ("yes", "1", "true"):
                observed = True
            elif val in ("no", "0", "false"):
                observed = False

        def _clean_str(col_name: str):
            val = row.get(col_name)
            return str(val) if pd.notna(val) and str(val).strip() != "" else None

        def _clean_int(col_name: str) -> int:
            val = row.get(col_name)
            return int(float(val)) if pd.notna(val) else 0

        def _clean_float(col_name: str) -> float:
            val = row.get(col_name)
            return float(val) if pd.notna(val) else 0.0

        db.add(
            Customer(
                organization_id=ctx.organization.id,
                external_customer_id=ext_id,
                gender=_clean_str("gender"),
                senior_citizen=_clean_int("SeniorCitizen"),
                partner=_clean_str("Partner"),
                dependents=_clean_str("Dependents"),
                tenure=_clean_int("tenure"),
                phone_service=_clean_str("PhoneService"),
                multiple_lines=_clean_str("MultipleLines"),
                internet_service=_clean_str("InternetService"),
                online_security=_clean_str("OnlineSecurity"),
                online_backup=_clean_str("OnlineBackup"),
                device_protection=_clean_str("DeviceProtection"),
                tech_support=_clean_str("TechSupport"),
                streaming_tv=_clean_str("StreamingTV"),
                streaming_movies=_clean_str("StreamingMovies"),
                contract=_clean_str("Contract"),
                paperless_billing=_clean_str("PaperlessBilling"),
                payment_method=_clean_str("PaymentMethod"),
                monthly_charges=_clean_float("MonthlyCharges"),
                total_charges=_clean_float("TotalCharges"),
                observed_churn=observed,
            )
        )
        imported += 1

    await log_audit_event(
        db,
        organization_id=ctx.organization.id,
        action="dataset.customers_imported",
        resource_type="dataset",
        resource_id=str(dataset_id),
        actor_user_id=ctx.user.id if ctx.user else None,
        request=request,
        details={"imported_count": imported},
    )
    await db.commit()
    return {"imported_count": imported}
