# InsiderTradingGITActionsTerra

An AWS Lambda-based insider trading screener that analyzes recent insider trades across NASDAQ large- and mid-cap companies (`Market Cap >= $2B`), managed end-to-end with Terraform and GitHub Actions.

## Project Overview

This project monitors insider trading activity from the last 3 days on OpenInsider and emails formatted HTML alerts via AWS SES covering:
- **CEO Purchases**: When company CEOs buy their own stock
- **CFO Sales**: When company CFOs sell their stock
- **Large Buys**: Aggregated insider purchases exceeding `$900,000`
- **Large Sells**: Aggregated insider sales exceeding `$1,000,000`

## Project Structure

```text
.
├── .github/
│   └── workflows/
│       ├── main.yml                        # Validate (push/PR) & deploy Lambda (dispatch/workflow_call)
│       └── refresh-nasdaq-screener.yml     # Monthly NASDAQ CSV refresh + chained Lambda deploy
├── scripts/
│   └── refresh_nasdaq_screener.py          # Fetches >= $2B NASDAQ screener CSV with min-rows guard
├── src/
│   ├── lambda_function.py                  # Main Lambda handler (OpenInsider scrape + SES email)
│   ├── nasdaq_screener_largeandmedium.csv  # 2,080 NASDAQ large/mid-cap tickers (2,069 alphanumeric)
│   └── requirements.txt                    # Runtime deps (pandas, lxml, beautifulsoup4, requests)
├── terraform/
│   └── main.tf                             # Lambda, IAM, Log Group, EventBridge rule & permission
├── tests/
│   ├── conftest.py                         # Adds src/ to sys.path for pytest
│   ├── test_lambda_function.py             # Mocked unit tests for lambda_handler
│   └── test_refresh_nasdaq_screener.py     # Mocked unit tests for screener refresh script
├── AUDIT.md                                # Historical pre-modernization audit (resolved)
├── UPGRADE_PLAN.md                         # Modernization contract & final execution record
├── requirements-dev.txt                    # Dev/test deps (pytest, boto3, PyYAML)
└── README.md
```

## Features

- **Modern Lambda Runtime**: Python `3.13` on `arm64` (Amazon Linux 2023), `512 MB` memory, `900s` timeout
- **Least-Privilege IAM**: Inline `lambda_exec_policy` granting only CloudWatch Logs and `ses:SendEmail` / `ses:SendRawEmail`
- **Automated Daily Schedule**: EventBridge rule `InsiderTradingSchedule` (`cron(0 23 ? * MON-FRI *)`) managed in Terraform
- **Automated Monthly Universe Refresh**: GitHub Actions refreshes `src/nasdaq_screener_largeandmedium.csv` on the 1st of every month at `06:00 UTC` and automatically triggers a Lambda redeploy if the CSV changes
- **Mocked Unit Tests**: `pytest` suite (`12` tests) covering handler logic, OpenInsider header normalization, HTTP/SES error paths, and CSV refresh safeguards with zero live AWS or network calls

## GitHub Actions CI/CD Workflows

### Secrets & Variables
Configure these in **Settings → Secrets and variables → Actions**:
- **`AWS_ACCESS_KEY_ID`** *(secret)*: AWS access key for Terraform deployment
- **`AWS_SECRET_ACCESS_KEY`** *(secret)*: AWS secret key for Terraform deployment
- **`AWS_REGION`** *(optional variable)*: Target AWS region (defaults to `us-east-1`)

*(No `terraform/var.tf` is used; Terraform reads AWS credentials directly from the environment exported by `aws-actions/configure-aws-credentials@v4`.)*

### 1. Deploy to AWS Lambda (`.github/workflows/main.yml`)
- **`validate` job** (`push` / `pull_request` on `main`, `workflow_dispatch`, `workflow_call`):
  - Sets up Python `3.13`, installs `src/requirements.txt` and `requirements-dev.txt`, and runs `pytest -v`
  - Sets up Terraform `1.9.8`, runs `terraform fmt -check -recursive`, `terraform -chdir=terraform init -backend=false`, and `terraform -chdir=terraform validate`
- **`deploy` job** (`workflow_dispatch` and `workflow_call`, after `validate` passes):
  - Installs compiled `arm64` wheels for AL2023 Python `3.13`:
    `pip install --platform manylinux2014_aarch64 --implementation cp --python-version 3.13 --only-binary=:all: --target build/ -r src/requirements.txt`
  - Packages `build/`, `src/lambda_function.py`, and `src/nasdaq_screener_largeandmedium.csv` into `lambda_function_payload.zip` (excluding `boto3`/`botocore`, which Lambda provides)
  - Authenticates via `aws-actions/configure-aws-credentials@v4` and runs `terraform init` + `terraform apply -auto-approve`

### 2. Refresh NASDAQ Screener CSV (`.github/workflows/refresh-nasdaq-screener.yml`)
- **Schedule**: `cron: "0 6 1 * *"` (1st of every month at `06:00 UTC`), plus manual `workflow_dispatch` (optional `min_market_cap` input, default `"2000000000"`).
- **`refresh-csv` job**: Runs `scripts/refresh_nasdaq_screener.py --min-rows 500`, runs `pytest -v tests/`, and commits/pushes `src/nasdaq_screener_largeandmedium.csv` **only** if it changed.
- **`deploy` job**: If `changed == 'true'`, calls `.github/workflows/main.yml` via `workflow_call` with the newly pushed `commit_sha` and `secrets: inherit` to validate and redeploy the Lambda.

*(Note: Branch protection on `main` must allow `github-actions[bot]` to push monthly CSV updates.)*

## Local Development & Testing

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r src/requirements.txt -r requirements-dev.txt
pytest -v
```

To manually refresh the NASDAQ screener CSV locally:

```bash
python scripts/refresh_nasdaq_screener.py --min-rows 500 --output src/nasdaq_screener_largeandmedium.csv
```

The script fetches `Market Cap >= $2B` companies from the NASDAQ screener API, preserves the exact 11-column CSV schema, skips blank symbols, and refuses to overwrite the file if fewer than `--min-rows` records are returned.

## AWS Resources Managed by Terraform (`us-east-1`)

| Resource | Name / Identifier | Configuration |
| :--- | :--- | :--- |
| **Lambda Function** | `insidertradinglambdaterra` | `python3.13`, `arm64`, `512 MB` memory, `900s` timeout, zip package |
| **IAM Role & Inline Policy** | `lambda_exec_role` / `lambda_exec_policy` | Least-privilege CloudWatch Logs + `ses:SendEmail`, `ses:SendRawEmail` |
| **EventBridge Rule** | `InsiderTradingSchedule` | `ENABLED`, `cron(0 23 ? * MON-FRI *)` targeting `insidertradinglambdaterra` |
| **Lambda Permission** | `AllowExecutionFromEventBridge` | Allows `events.amazonaws.com` from `InsiderTradingSchedule` to invoke Lambda |
| **CloudWatch Log Group** | `/aws/lambda/insidertradinglambdaterra` | `14`-day retention |

**External prerequisites (must remain intact):**
- **S3 State Backend**: `insidertradingstatefile` (`key = "firstproject/one"`, `us-east-1`)
- **Verified SES Identities**: `rajtradebot8825@gmail.com` (sender), `gobikakanagu@gmail.com`, and `rajkamal8825@gmail.com` (recipients)

Legacy unmanaged duplicates (`insidertradinglambda`, `insidertradinglambdarole`, `/aws/lambda/insidertradinglambda`) and old 2022–2023 IoT/API leftovers (`sendSMS`, `sendSMS-role-ha0dm48t` + custom policy, `detect_high_temp`, `/aws/lambda/sendSMS`, `/aws/lambda/API-Python-Test`, `/aws/lambda/first-iot-raj`) were imported and destroyed through Terraform + GitHub Actions.

## AWS Validation Policy (Read-Only)

All infrastructure changes must go through **GitHub Actions**. Use the AWS CLI strictly for **read-only post-deployment validation** with `--profile antigravity-ro` (never the `default` profile and never mutating commands such as `create`, `put`, `update`, `delete`, or `apply`):

```bash
# Check Lambda runtime, architecture, memory, and timeout
aws --profile antigravity-ro lambda get-function-configuration \
  --function-name insidertradinglambdaterra --region us-east-1

# Check EventBridge rule target
aws --profile antigravity-ro events list-targets-by-rule \
  --rule InsiderTradingSchedule --region us-east-1

# Inspect recent CloudWatch log streams
aws --profile antigravity-ro logs describe-log-streams \
  --log-group-name /aws/lambda/insidertradinglambdaterra \
  --order-by LastEventTime --descending --limit 5 --region us-east-1
```

## Dependencies

- **Runtime (`src/requirements.txt`)**: `pandas>=2.2.3,<3.0`, `lxml>=5.3.0`, `beautifulsoup4>=4.12.3`, `requests>=2.32.3` (`boto3`/`botocore` are supplied by the AWS Lambda runtime)
- **Dev / Test (`requirements-dev.txt`)**: `pytest>=8.0`, `boto3>=1.35`, `PyYAML>=6.0`
- **External Data Sources**: OpenInsider (insider trade screening), NASDAQ Stock Screener API (monthly company universe refresh)
