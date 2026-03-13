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
- Python 3.8+
- AWS CLI configured with credentials

## Setup Instructions

### 1. Configure AWS Credentials

Update `terraform/var.tf` with your AWS credentials:
```hcl
variable "AWS_ACCESS_KEY_ID" {
  default = "your-access-key"
}

variable "AWS_SECRET_ACCESS_KEY" {
  default = "your-secret-key"
}
```

### 2. Create Lambda Deployment Package

From the project root:
```bash
cd src
pip install -r requirements.txt -t .
zip -r ../lambda_function_payload.zip .
```

### 3. Deploy with Terraform

```bash
cd terraform
terraform init
terraform plan
terraform apply
```

## Configuration

### Recipients
Edit `src/lambda_function.py` to add email recipients (line ~14):
```python
recipients = ["email1@example.com", "email2@example.com"]
```

### Screening Parameters
Modify the OpenInsider URL parameters in `lambda_function.py` to customize:
- `fd=3`: Days back to search (3 days)
- Filter thresholds for buy/sell amounts
- Title filters (CEO, CFO, etc.)

## AWS Resources Created

- **Lambda Function**: `insidertradinglambdaterra` - Runs the insider trade analysis
- **IAM Role**: `lambda_exec_role` - Provides Lambda execution and SES permissions
- **S3 State Backend**: `insidertradingstatefile` - Stores Terraform state

## Dependencies

- **pandas**: Data manipulation and HTML table generation
- **boto3**: AWS service interactions
- **OpenInsider**: Web data source for insider trading information

## Notes

- Requires AWS SES sandbox approval or verified email addresses for sending
- Lambda runtime uses Python 3.8
- State file is stored in S3 for remote management