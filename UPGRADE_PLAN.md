# Modernization Upgrade Plan

Contract derived strictly from `AUDIT.md` for `/Users/rajkamal/Documents/python/insidetrading/InsiderTradingGITActionsTerra`.

## Execution Status & Final Deviations (Completed 2026-12-20)

All items below have been executed and deployed via GitHub Actions, with the following finalized decisions:
- **Lambda Sizing**: Deployed on `python3.13` / `arm64` with **`512 MB` memory** and **`900s` timeout** (bumped from initial `256 MB` / `60s` after legacy CloudWatch logs showed `~129s` runtime and `147 MB` peak memory across ~2,069 tickers).
- **CI/CD Auth**: Uses existing `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` GitHub Actions secrets directly (OIDC deferred because no IAM OIDC role exists). Unused `terraform/var.tf` was removed.
- **NASDAQ Universe Automation**: Added `scripts/refresh_nasdaq_screener.py` (with `--min-rows 500` overwrite guard), refreshed `src/nasdaq_screener_largeandmedium.csv` (`2,080` companies, `2,069` alphanumeric), and added monthly `.github/workflows/refresh-nasdaq-screener.yml` (`cron: "0 6 1 * *"`) chained to `.github/workflows/main.yml` via `workflow_call` whenever the CSV changes.
- **Terraform Consolidation & Cleanup (via GitHub Actions)**:
  - Imported `InsiderTradingSchedule` (`cron(0 23 ? * MON-FRI *)`) and its target into Terraform state, cutting over to `insidertradinglambdaterra`.
  - Added `aws_lambda_permission.allow_eventbridge` and `aws_cloudwatch_log_group.lambda_logs` (`14`-day retention).
  - Imported and destroyed unmanaged legacy duplicates (`insidertradinglambda`, `insidertradinglambdarole` + attachments, `/aws/lambda/insidertradinglambda`) and unused 2022–2023 IoT/API leftovers (`sendSMS`, `sendSMS-role-ha0dm48t` + custom policy, `detect_high_temp` IoT rule, `/aws/lambda/sendSMS`, `/aws/lambda/API-Python-Test`, `/aws/lambda/first-iot-raj`).
- **Verification**: `pytest -v` passes (`12` mocked unit tests, zero live AWS/HTTP calls); post-deployment state verified read-only using `aws --profile antigravity-ro`.

## 1. Target Runtime & Architecture
- **Lambda Runtime**: `python3.13` (Amazon Linux 2023)
- **Architecture**: `arm64`
- **Rationale**: `python3.13` is GA on AWS Lambda AL2023 with prebuilt `manylinux2014_aarch64` wheels for compiled data packages (`pandas`, `numpy`, `lxml`) and full support in Terraform AWS provider `>= 5.80`. (`python3.14` is deferred due to lagging native wheel coverage.)

## 2. Terraform & IAM (`terraform/main.tf`, `terraform/var.tf`)
- Add a `terraform` block with:
  - `required_version = ">= 1.9"`
  - `required_providers { aws = { source = "hashicorp/aws", version = "~> 5.80" } }`
- Update `aws_lambda_function` **without renaming any Terraform resource addresses**:
  - `runtime = "python3.13"`
  - `architectures = ["arm64"]`
  - Preserve `handler = "lambda_function.lambda_handler"` and zip packaging.
  - Set explicit `timeout` and `memory_size` if currently omitted (e.g., `timeout = 60`, `memory_size = 256` to safely cover pandas import + scraping).
- Replace overly broad `AmazonSESFullAccess` managed policy attachment with a **least-privilege inline IAM policy** granting only the SES action(s) actually called by `src/lambda_function.py` (e.g., `ses:SendEmail` and/or `ses:SendRawEmail`), plus standard CloudWatch Logs permissions (`AWSLambdaBasicExecutionRole` or `logs:CreateLogGroup`/`CreateLogStream`/`PutLogEvents`) if not already attached.
- Keep existing variable names in `terraform/var.tf` unless clearly redundant, and avoid breaking existing state/references. Remove any hardcoded AWS credential anti-patterns if present in provider block (rely on standard AWS SDK / OIDC env auth).

## 3. GitHub Actions CI/CD (`.github/workflows/main.yml`)
- Upgrade all action pins to current major versions:
  - `actions/checkout@v4` (from `@v2`)
  - `actions/setup-python@v5` (from `@v2`) with `python-version: "3.13"`
  - `hashicorp/setup-terraform@v3` (from `@v1`) with `terraform_version: "1.9.8"`
  - Add `aws-actions/configure-aws-credentials@v4` using **GitHub OIDC** (removing static `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` secrets):
    - Top-level or job `permissions`: `id-token: write`, `contents: read`
    - `role-to-assume: ${{ secrets.AWS_ROLE_TO_ASSUME }}`
    - `aws-region: ${{ vars.AWS_REGION || 'us-east-1' }}` (align with existing region in repo)
- Add a CI validation job (`test`) running on `push`/`pull_request` (and deploy dependency):
  - Install `src/requirements.txt` and `requirements-dev.txt`
  - Run `pytest -v`
  - Run `terraform fmt -check -recursive` and `terraform -chdir=terraform init -backend=false && terraform -chdir=terraform validate`
- Update Lambda zip packaging step for **AL2023 `arm64` / Python 3.13** compiled wheels:
  ```bash
  pip install \
    --platform manylinux2014_aarch64 \
    --implementation cp \
    --python-version 3.13 \
    --only-binary=:all: \
    --target build/ \
    -r src/requirements.txt
  ```
  Copy `src/lambda_function.py` and `src/nasdaq_screener_largeandmedium.csv` into `build/` before zipping. Do not bundle `boto3`/`botocore` (provided by Lambda runtime) or `.venv`/test files. Keep `workflow_dispatch` trigger for deployment (add `if:` / separate `deploy` job so PRs only validate and never deploy).

## 4. Python Dependencies & Code Modernization
- **`src/requirements.txt`**:
  - Update `pandas` to a Python 3.13 / `manylinux2014_aarch64` compatible range (e.g., `pandas>=2.2.3,<3.0`).
  - Explicitly include any parser/HTTP library actually used by `src/lambda_function.py` (e.g., `lxml>=5.3.0` and/or `beautifulsoup4>=4.12.3` if `pandas.read_html` is used; `requests>=2.32.3` if HTTP calls use `requests`). Do **not** include `boto3`, `botocore`, or `pytest` here.
- **`requirements-dev.txt`**:
  - Add `pytest>=8.0` and `boto3>=1.35` (for local/CI test execution).
- **`src/lambda_function.py`**:
  - Replace any `datetime.utcnow()` / naive UTC usage with `datetime.now(timezone.utc)` if present.
  - Fix deprecated pandas APIs for pandas 2.x / Python 3.13 (e.g., wrap literal HTML strings passed to `pandas.read_html()` in `io.StringIO(...)`, replace `DataFrame.append` with `pd.concat`, replace `iteritems` with `items`).
  - Ensure clean `boto3.client("ses")` usage (respecting `AWS_REGION`/env defaults, avoiding hardcoded credentials), catch `botocore.exceptions.ClientError` with clear logging, and add explicit timeouts on external HTTP requests while preserving core screening/email logic and CSV loading behavior.
  - Ensure `src/nasdaq_screener_largeandmedium.csv` path resolution works both in Lambda (`/var/task`) and under `pytest` (e.g., via `Path(__file__).resolve().parent` or preserving relative fallback).

## 5. Unit Test Suite (`tests/test_lambda_function.py`)
- Create `tests/test_lambda_function.py` using `pytest` and `unittest.mock` (and/or `botocore.stub.Stubber`).
- **Zero live AWS or HTTP/network calls** permitted.
- Cover:
  1. Happy-path invocation of real `lambda_handler` (and/or core helpers) with mocked HTTP / `read_html` response returning realistic insider-trade table data and mocked SES client (`send_email` / `send_raw_email`), asserting response structure and SES call arguments (`Source`, `Destination`, `Message`/subject/body).
  2. Empty / no-matching-trades path (verifies graceful return without crashing or sending empty erroneous emails, matching actual business logic).
  3. Error handling path (e.g., mocked HTTP failure / `ClientError` from SES).
- Do NOT mock the module/handler under test; mock only external boundaries (SES client, HTTP/network fetch, `read_html` network I/O, clock if needed).

## 6. Repo Hygiene & Docs
- Ensure `.gitignore` ignores `.venv/`, `.pytest_cache/`, `__pycache__/`, `*.pyc`, `build/`, `*.zip`, `terraform/.terraform/`, `terraform/*.tfstate*`.
- Add a brief OIDC setup note in `README.md` documenting the `AWS_ROLE_TO_ASSUME` GitHub secret and running `pytest`.

## 7. Verification Checklist
- `pytest -v` passes locally with zero network/AWS calls.
- `terraform fmt -check -recursive` passes (if `terraform` CLI is installed).
- `terraform -chdir=terraform init -backend=false && terraform -chdir=terraform validate` passes (if `terraform` CLI is installed).
- `.github/workflows/main.yml` is valid YAML, uses pinned `@v3`/`@v4`/`@v5` actions, configures OIDC permissions, and contains no static AWS access key references.
