# Job Search Platform with Agentic AI

Serverless job-search platform on AWS (ap-southeast-2), defined entirely in Terraform. The full
design is in `high-level-implementation-document-final.pdf`.

## Layout

- `backend/` - Python 3.12 FastAPI API Lambda and worker Lambda (shared arm64 container image)
- `frontend/` - Next.js 16 static export (React 19, TanStack Query 5, Tailwind CSS 4, Supabase JS)
- `infra/bootstrap/` - one-time account bootstrap: Terraform state bucket, GitHub OIDC provider,
  `gha-plan` and `gha-apply` roles
- `infra/app/` - application infrastructure: DynamoDB, SSM parameters, Lambda/API Gateway, EventBridge
  Scheduler, Bedrock Knowledge Base on S3 Vectors, Guardrail, SES, CloudFront/S3, alarms, dashboard
  and budget
- `jobs_seed.json` - curated job catalogue loaded through `POST /api/admin/jobs`
- `openapi.json` - exported FastAPI OpenAPI contract (source for the generated TypeScript types)
- `.github/workflows/` - `ci.yml` (PR checks) and `deploy.yml` (merge to main)

## Local development

Backend (uses the in-memory store when no table name is set; model, SES and knowledge base are
stubbed):

    cd backend
    python -m venv .venv
    .venv/Scripts/pip install -r requirements-dev.txt
    .venv/Scripts/ruff check .
    .venv/Scripts/python -m pytest -q
    .venv/Scripts/python -m uvicorn app.api:app --reload --port 8000

Frontend:

    cd frontend
    pnpm install
    pnpm dev

No API base URL is needed: in production CloudFront serves the site and proxies `/api/*` to the
HTTP API on the same origin.

## Contract

`backend` owns the API contract. Export and regenerate TypeScript types after changing routes or
models:

    cd backend
    python -c "import json; from app.main import app; open('../openapi.json','w').write(json.dumps(app.openapi(), indent=2, sort_keys=True) + '\n')"
    cd ../frontend
    node scripts/generate-api.mjs

CI fails if `openapi.json` or `frontend/src/lib/api-types.ts` is out of date.

## First deployment

1. Apply the bootstrap stack once with administrator credentials (local state, never committed):

       cd infra/bootstrap
       terraform init
       terraform apply

   Note the outputs: state bucket name, OIDC provider ARN, `gha-plan` and `gha-apply` role ARNs.

2. Create a `prod` environment in GitHub and set repository variables:
   - `AWS_REGION` (default `ap-southeast-2`)
   - `TF_PLAN_ROLE_ARN`, `TF_APPLY_ROLE_ARN`
   - `SUPABASE_URL`, `SUPABASE_ANON_KEY` (public)
   - `SES_FROM_EMAIL` (verified SES identity), `ALARM_EMAIL`

   And repository/environment secrets:
   - `ORIGIN_HEADER` (random secret value; must match the CloudFront origin header)
   - `SUPABASE_SERVICE_KEY`
   - `UNSUBSCRIBE_SIGNING_KEY`

3. In Supabase (Sydney project): enable email/password or magic links, add the CloudFront hostname to
   the allowed redirect URLs, and set `app_metadata.role = "admin"` on your own user.

4. Push to `main`. The deploy workflow creates the ECR repository, builds and pushes the arm64 image
   tagged with the commit SHA, applies the full stack, syncs secrets to SSM, publishes the static
   site, and smoke tests `/` and `/api/health`.

5. Verify the SES sender address (and any sandbox test recipients), then load the catalogue:

       curl -X POST "https://<cloudfront-domain>/api/admin/jobs" \
         -H "Authorization: Bearer <admin-token>" \
         -H "Content-Type: application/json" \
         --data @jobs_seed.json

## Rollback

Run the `deploy` workflow manually with `image_tag` set to the previous commit SHA. Both Lambdas
switch back together; the site is left untouched.

## SSM parameters

`/job-search/` holds:
- `SUPABASE_SERVICE_KEY`, `UNSUBSCRIBE_SIGNING_KEY`, `ORIGIN_HEADER` (SecureString, values set out of
  band so they never enter Terraform state)
- `AGENT_ENABLED`, `EMAIL_ENABLED` (kill switches, read with a 60-second cache)
