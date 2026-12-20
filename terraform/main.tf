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

# --- Temporary Stage 1 imports to adopt and destroy unused IoT/API leftovers ---

import {
  to = aws_iam_role.legacy_send_sms_role
  id = "sendSMS-role-ha0dm48t"
}

resource "aws_iam_role" "legacy_send_sms_role" {
  name = "sendSMS-role-ha0dm48t"
  path = "/service-role/"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
      }
    ]
  })

  lifecycle {
    ignore_changes = all
  }
}

import {
  to = aws_iam_policy.legacy_send_sms_policy
  id = "arn:aws:iam::791926866166:policy/service-role/AWSLambdaBasicExecutionRole-921a56f5-c587-452a-beac-4368b7aef06f"
}

resource "aws_iam_policy" "legacy_send_sms_policy" {
  name = "AWSLambdaBasicExecutionRole-921a56f5-c587-452a-beac-4368b7aef06f"
  path = "/service-role/"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action   = ["logs:CreateLogGroup"]
        Effect   = "Allow"
        Resource = "*"
      }
    ]
  })

  lifecycle {
    ignore_changes = all
  }
}

import {
  to = aws_iam_role_policy_attachment.legacy_send_sms_policy_attach
  id = "sendSMS-role-ha0dm48t/arn:aws:iam::791926866166:policy/service-role/AWSLambdaBasicExecutionRole-921a56f5-c587-452a-beac-4368b7aef06f"
}

resource "aws_iam_role_policy_attachment" "legacy_send_sms_policy_attach" {
  role       = aws_iam_role.legacy_send_sms_role.name
  policy_arn = aws_iam_policy.legacy_send_sms_policy.arn
}

import {
  to = aws_lambda_function.legacy_send_sms
  id = "sendSMS"
}

resource "aws_lambda_function" "legacy_send_sms" {
  function_name = "sendSMS"
  handler       = "lambda_function.lambda_handler"
  runtime       = "python3.10"
  filename      = "../lambda_function_payload.zip"
  role          = aws_iam_role.legacy_send_sms_role.arn

  lifecycle {
    ignore_changes = all
  }
}

import {
  to = aws_iot_topic_rule.legacy_detect_high_temp
  id = "detect_high_temp"
}

resource "aws_iot_topic_rule" "legacy_detect_high_temp" {
  name        = "detect_high_temp"
  enabled     = false
  sql         = "SELECT * FROM 'unused'"
  sql_version = "2016-03-23"

  lambda {
    function_arn = aws_lambda_function.legacy_send_sms.arn
  }

  lifecycle {
    ignore_changes = all
  }
}

import {
  to = aws_cloudwatch_log_group.legacy_send_sms_logs
  id = "/aws/lambda/sendSMS"
}

resource "aws_cloudwatch_log_group" "legacy_send_sms_logs" {
  name = "/aws/lambda/sendSMS"

  lifecycle {
    ignore_changes = all
  }
}

import {
  to = aws_cloudwatch_log_group.legacy_api_python_test_logs
  id = "/aws/lambda/API-Python-Test"
}

resource "aws_cloudwatch_log_group" "legacy_api_python_test_logs" {
  name = "/aws/lambda/API-Python-Test"

  lifecycle {
    ignore_changes = all
  }
}

import {
  to = aws_cloudwatch_log_group.legacy_first_iot_raj_logs
  id = "/aws/lambda/first-iot-raj"
}

resource "aws_cloudwatch_log_group" "legacy_first_iot_raj_logs" {
  name = "/aws/lambda/first-iot-raj"

  lifecycle {
    ignore_changes = all
  }
}
