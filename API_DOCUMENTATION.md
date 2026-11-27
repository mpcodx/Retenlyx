# ChurnIQ — API Documentation

Interactive OpenAPI/Swagger docs are served at `/api/docs` and ReDoc at `/api/redoc`.

## Authentication
- **JWT Bearer**: `Authorization: Bearer <access_token>`
- **API Key**: `X-API-Key: ciq_live_<secret>`

## Example Requests

### Register & Create Organization
```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@acme.com","password":"StrongPassword!123","full_name":"Admin","organization_name":"Acme Corp"}'
```

### Generate Synthetic Dataset
```bash
curl -X POST http://localhost:8000/api/v1/datasets/synthetic \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Telco Benchmark","n_samples":500,"seed":42}'
```

### Train Models
```bash
curl -X POST http://localhost:8000/api/v1/ml/train \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"dataset_version_id":"<UUID>","algorithms":["logistic_regression","random_forest","xgboost"]}'
```

### Single Prediction
```bash
curl -X POST http://localhost:8000/api/v1/predictions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"features":{"customerID":"C-101","tenure":3,"Contract":"Month-to-month","PaymentMethod":"Electronic check","InternetService":"Fiber optic","MonthlyCharges":92.0,"TotalCharges":276.0}}'
```
