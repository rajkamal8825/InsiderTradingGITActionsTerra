# AWS Lambda Insider Trading Screener - Audit Report

> **Status: Resolved (2026-12-20)** — All findings in this historical pre-modernization audit have been remediated, deployed to AWS via Terraform + GitHub Actions, and verified read-only (`--profile antigravity-ro`). See [UPGRADE_PLAN.md](./UPGRADE_PLAN.md) and [README.md](./README.md) for the finalized state.

## 1. Repo File Inventory

### Terraform
- `terraform/main.tf`: AWS Lambda, IAM role, and SES configuration
- `terraform/var.tf`: Terraform variables for AWS credentials

### CI/CD
- `.github/workflows/main.yml`: GitHub Actions workflow for deployment

### Python Code & Dependencies
- `src/lambda_function.py`: Main Lambda handler for insider trade analysis
- `src/requirements.txt`: Python dependencies (pandas)

### Data Assets
- `src/nasdaq_screener_largeandmedium.csv`: List of NASDAQ companies to monitor

### Documentation
- `README.md`: Project overview and setup instructions

## 2. Current Lambda Python Runtime, Architecture, Handler Path, and Packaging

- **Runtime**: Python 3.8 (line 1 in `terraform/main.tf`)
- **Architecture**: x86_64 (default AWS Lambda architecture)
- **Handler**: `lambda_function.lambda_handler` (line 1 in `terraform/main.tf`)
- **Memory**: Not explicitly configured in Terraform (default 128MB)
- **Timeout**: Not explicitly configured in Terraform (default 3 seconds)
- **Packaging**: Zip file package (line 1 in `terraform/main.tf`)
- **IAM Policy**: `arn:aws:iam::aws:policy/AmazonSESFullAccess` (line 1 in `terraform/main.tf`)
- **AWS Provider Version**: Not explicitly specified (default Terraform AWS provider version)

## 3. GitHub Actions Workflow Issues

- **Workflow Trigger**: `workflow_dispatch` (line 3 in `.github/workflows/main.yml`)
- **Actions Used**: 
  - `actions/checkout@v2` (line 5)
  - `actions/setup-python@v2` (line 10)
  - `hashicorp/setup-terraform@v1` (line 17)
- **Credentials**: Static AWS credentials via secrets (lines 13-15 in `.github/workflows/main.yml`)
- **Workflow File**: `.github/workflows/main.yml`

## 4. Deprecated Python Packages or APIs

- **Datetime Usage**: No direct usage of `datetime.utcnow` in `src/lambda_function.py`
- **Deprecated APIs**: 
  - `pandas.read_html` (used for web scraping) - potentially unstable or deprecated
  - `pandas.DataFrame.to_html` (used for HTML generation) - no known issues but consider alternatives
- **Pinned Versions**: `pandas` is pinned to a specific version in `requirements.txt` (line 1 in `src/requirements.txt`)
- **Python 3.13/3.14 Compatibility**: Not explicitly tested or specified

## 5. Compiled Native Dependencies or Bundled Packages

- **Native Dependencies**: `pandas` (compiled for Amazon Linux 2, needs rebuild for Amazon Linux 2023 `arm64`)
- **Bundled Packages**: `pandas` (bundled via pip install) - requires rebuild for Amazon Linux 2023 compatibility

## 6. Missing Unit Tests or Linting

- **Unit Tests**: None present in the project
- **Linting**: No linting or static analysis tools configured
- **Validation**: No Terraform validation or linting checks
