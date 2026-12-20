# InsiderTradingGITActionsTerra

An AWS Lambda-based insider trading screener that analyzes insider trades across NASDAQ large and medium cap companies using Infrastructure as Code (Terraform).

## Project Overview

This project monitors insider trading activity and identifies significant trading patterns including:
- **CEO Purchases**: When company CEOs buy their own stock
- **CFO Sales**: When company CFOs sell their stock
- **Large Buys**: Aggregated insider purchases exceeding $900,000
- **Large Sells**: Aggregated insider sales exceeding $1,000,000

The system scrapes data from OpenInsider, processes it, and sends formatted reports via AWS SES.

## Project Structure

```
.
├── README.md
├── src/
│   ├── lambda_function.py          # Main Lambda handler for insider trade analysis
│   ├── nasdaq_screener_largeandmedium.csv  # List of NASDAQ companies to monitor
│   └── requirements.txt             # Python dependencies (pandas)
└── terraform/
    ├── main.tf                     # AWS Lambda, IAM roles, and SES configuration
    └── var.tf                      # Terraform variables for AWS credentials
```

## Features

- **Automated Screening**: Monitors insider trades from the last 3 days
- **Company Coverage**: Scans all large and medium cap NASDAQ companies
- **Multiple Alerts**: Categorizes trades by type (CEO buys, CFO sells, large volume trades)
- **Email Delivery**: Sends formatted HTML reports to configured recipients
- **Infrastructure as Code**: Complete AWS setup managed via Terraform

## Prerequisites

- AWS Account with appropriate permissions
- Terraform installed locally
- Python 3.13 installed locally for building the deployment package

## Setup Instructions

### 1. Configure AWS Credentials

Configure `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` secrets (and optional `AWS_REGION` variable, defaults to `us-east-1`) in GitHub Actions.

### 2. Running Tests Locally

Run tests with pytest:

```bash
pytest -v
```

### 3. Building Deployment Package

Build the deployment package using the provided script:

```bash
# Build the package for ARM64 architecture
python -m pip install --platform manylinux2014_aarch64 --implementation cp --python-version 3.13 --only-binary=:all: --target build/ -r src/requirements.txt
cp src/lambda_function.py build/
cp src/nasdaq_screener_largeandmedium.csv build/
cd build && zip -r ../lambda_function_payload.zip .
```

### 4. Deploy with Terraform

```bash
cd terraform
terraform init
terraform apply -auto-approve
```

## AWS Resources Created

- **Lambda Function**: `insidertradinglambdaterra` - Runs the insider trade analysis (`python3.13`, `arm64`, `512 MB`, `900s` timeout)
- **IAM Role & Inline Policy**: `lambda_exec_role` / `lambda_exec_policy` - Least-privilege CloudWatch Logs and SES send permissions
- **EventBridge Schedule**: `InsiderTradingSchedule` (`cron(0 23 ? * MON-FRI *)`) - Triggers `insidertradinglambdaterra` via `AllowExecutionFromEventBridge` Lambda permission
- **CloudWatch Log Group**: `/aws/lambda/insidertradinglambdaterra` - 14-day retention
- **S3 State Backend**: `insidertradingstatefile` - Stores Terraform state

## Dependencies

- **pandas**: Data manipulation and HTML table generation
- **boto3**: AWS service interactions
- **OpenInsider**: Web data source for insider trading information

## Notes

- Requires AWS SES sandbox approval or verified email addresses for sending
- Lambda runtime is Python 3.13 on ARM64 architecture (512 MB memory, 900s timeout)
- State file is stored in S3 for remote management

## Refreshing NASDAQ Screener Data

To refresh the NASDAQ screener data used by the application:

```bash
python scripts/refresh_nasdaq_screener.py --output src/nasdaq_screener_largeandmedium.csv
```

This will fetch data from NASDAQ API and filter companies with market cap >= $2B.

The NASDAQ screener data is automatically refreshed monthly using the GitHub Actions workflow `.github/workflows/refresh-nasdaq-screener.yml` on the 1st of every month at 06:00 UTC. This workflow can also be manually triggered via GitHub Actions UI. When `src/nasdaq_screener_largeandmedium.csv` changes, it automatically triggers `.github/workflows/main.yml` via `workflow_call` to validate and redeploy the Lambda using `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`.