from unittest.mock import MagicMock, patch

import pandas as pd
import requests
from botocore.exceptions import ClientError

from lambda_function import lambda_handler


def _sample_df():
    return pd.DataFrame([
        {
            "Ticker": "AAPL",
            "Title": "CEO",
            "Trade\xa0Type": "P - Purchase",
            "Trade\xa0Date": "2026-12-18",
            "Filing\xa0Date": "2026-12-19",
            "Value": "+$1,200,000",
            "Price": "$150.00",
        }
    ])


def _sample_csv_df():
    return pd.DataFrame({"Symbol": ["AAPL", "BRK.B"]})


def test_lambda_handler_success():
    mock_ses = MagicMock()
    mock_ses.send_email.return_value = {"MessageId": "msg-123"}
    mock_response = MagicMock(text="<html></html>")
    mock_response.raise_for_status = MagicMock()

    with (
        patch("lambda_function.pd.read_csv", return_value=_sample_csv_df()),
        patch("lambda_function.requests.get", return_value=mock_response) as mock_get,
        patch("lambda_function.pd.read_html", return_value=[_sample_df(), pd.DataFrame(), pd.DataFrame()]),
        patch("lambda_function.boto3.client", return_value=mock_ses),
    ):
        result = lambda_handler({}, {})

    assert result is None
    assert mock_get.call_count == 1
    assert "sicl=100" in mock_get.call_args.args[0]
    assert mock_get.call_args.kwargs["timeout"] == 30
    assert mock_ses.send_email.call_count == 2

    recipients = set()
    for call in mock_ses.send_email.call_args_list:
        kwargs = call.kwargs
        assert kwargs["Source"] == "rajtradebot8825@gmail.com"
        assert kwargs["Message"]["Subject"]["Data"] == "Insider Trade In Last 3 Days-Lambda"
        assert "AAPL" in kwargs["Message"]["Body"]["Html"]["Data"]
        recipients.add(kwargs["Destination"]["ToAddresses"][0])
    assert recipients == {"gobikakanagu@gmail.com", "rajkamal8825@gmail.com"}


def test_lambda_handler_no_data():
    mock_ses = MagicMock()
    mock_response = MagicMock(text="<html></html>")
    mock_response.raise_for_status = MagicMock()

    with (
        patch("lambda_function.pd.read_csv", return_value=_sample_csv_df()),
        patch("lambda_function.requests.get", return_value=mock_response),
        patch("lambda_function.pd.read_html", return_value=[]),
        patch("lambda_function.boto3.client", return_value=mock_ses),
    ):
        result = lambda_handler({}, {})

    assert result == {"message": "No data found"}
    mock_ses.send_email.assert_not_called()


def test_lambda_handler_http_error():
    mock_ses = MagicMock()

    with (
        patch("lambda_function.pd.read_csv", return_value=_sample_csv_df()),
        patch("lambda_function.requests.get", side_effect=requests.RequestException("boom")),
        patch("lambda_function.boto3.client", return_value=mock_ses),
    ):
        result = lambda_handler({}, {})

    assert result == {"message": "No data found"}
    mock_ses.send_email.assert_not_called()


def test_lambda_handler_ses_client_error():
    mock_ses = MagicMock()
    mock_ses.send_email.side_effect = ClientError(
        {"Error": {"Code": "MessageRejected", "Message": "Rejected"}},
        "SendEmail",
    )
    mock_response = MagicMock(text="<html></html>")
    mock_response.raise_for_status = MagicMock()

    with (
        patch("lambda_function.pd.read_csv", return_value=_sample_csv_df()),
        patch("lambda_function.requests.get", return_value=mock_response),
        patch("lambda_function.pd.read_html", return_value=[_sample_df(), pd.DataFrame(), pd.DataFrame()]),
        patch("lambda_function.boto3.client", return_value=mock_ses),
    ):
        result = lambda_handler({}, {})

    assert mock_ses.send_email.called
    assert "error" in result


def test_lambda_handler_skips_non_trade_tables_and_nan_values():
    mock_ses = MagicMock()
    mock_ses.send_email.return_value = {"MessageId": "msg-456"}
    mock_response = MagicMock(text="<html></html>")
    mock_response.raise_for_status = MagicMock()

    layout_table = pd.DataFrame({0: ["No results"], 1: [""]})
    trade_table = pd.DataFrame([
        {
            "Ticker": "AAPL",
            "Title": "CEO",
            "Trade\xa0Type": "P - Purchase",
            "Trade\xa0Date": "2026-12-22",
            "Filing\xa0Date": "2026-12-23",
            "Value": "+$1,200,000",
            "Price": "$150.00",
        },
        {
            "Ticker": "AAPL",
            "Title": "Director",
            "Trade\xa0Type": "P - Purchase",
            "Trade\xa0Date": "2026-12-22",
            "Filing\xa0Date": "2026-12-23",
            "Value": float("nan"),
            "Price": "$150.00",
        },
    ])

    with (
        patch("lambda_function.pd.read_csv", return_value=pd.DataFrame({"Symbol": ["MSFT", "AAPL"]})),
        patch("lambda_function.requests.get", return_value=mock_response),
        patch(
            "lambda_function.pd.read_html",
            side_effect=[
                [layout_table, pd.DataFrame(), pd.DataFrame()],
                [trade_table, pd.DataFrame(), pd.DataFrame()],
            ],
        ),
        patch("lambda_function.boto3.client", return_value=mock_ses),
    ):
        result = lambda_handler({}, {})

    assert result is None
    assert mock_ses.send_email.call_count == 2

