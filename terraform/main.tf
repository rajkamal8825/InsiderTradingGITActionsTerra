terraform {
  required_version = ">= 1.9"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }

  backend "s3" {
    bucket = "insidertradingstatefile"
    key    = "firstproject/one"
    region = "us-east-1"
  }
}

provider "aws" {
  region = "us-east-1" # replace with your AWS region
}

resource "aws_iam_role" "lambda_exec_role" {
  name = "lambda_exec_role"

  assume_role_policy = <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Action": "sts:AssumeRole",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Effect": "Allow",
      "Sid": "first"
    }
  ]
}
EOF
}

resource "aws_iam_role_policy" "lambda_exec_policy" {
  name = "lambda_exec_policy"
  role = aws_iam_role.lambda_exec_role.id

  policy = <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:*:*:*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ses:SendEmail",
        "ses:SendRawEmail"
      ],
      "Resource": "*"
    }
  ]
}
EOF
}

resource "aws_lambda_function" "insidertradinglambda" {
  function_name = "insidertradinglambdaterra"
  handler       = "lambda_function.lambda_handler"
  runtime       = "python3.13"
  architectures = ["arm64"]
  memory_size   = 512
  timeout       = 900

  filename         = "../lambda_function_payload.zip"
  source_code_hash = filebase64sha256("../lambda_function_payload.zip")

  role = aws_iam_role.lambda_exec_role.arn
}

resource "aws_cloudwatch_log_group" "lambda_logs" {
  name              = "/aws/lambda/${aws_lambda_function.insidertradinglambda.function_name}"
  retention_in_days = 14
}

resource "aws_cloudwatch_event_rule" "insider_trading_schedule" {
  name                = "InsiderTradingSchedule"
  description         = "Schedule insiderevent lambda to run Sunday through thurday at 9pm"
  schedule_expression = "cron(0 23 ? * MON-FRI *)"
  state               = "ENABLED"
}

resource "aws_cloudwatch_event_target" "insider_trading_target" {
  rule      = aws_cloudwatch_event_rule.insider_trading_schedule.name
  target_id = "49f42096-d15e-48e2-b6a4-70d8bd383e9e"
  arn       = aws_lambda_function.insidertradinglambda.arn
}

resource "aws_lambda_permission" "allow_eventbridge" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.insidertradinglambda.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.insider_trading_schedule.arn
}
