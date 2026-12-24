import io
from pathlib import Path

import boto3
import pandas as pd
import requests
from botocore.exceptions import ClientError

def lambda_handler(event, context):
    try:
        # Get the directory of the current file
        current_dir = Path(__file__).resolve().parent
        csv_path = current_dir / "nasdaq_screener_largeandmedium.csv"
        
        # Read the CSV file
        lstofcompdf = pd.read_csv(csv_path)
        lstofcompwithspch = lstofcompdf['Symbol'].to_list()
        companies = [s for s in lstofcompwithspch if isinstance(s, str) and s.isalnum()]
        
        recipients = ["gobikakanagu@gmail.com", "rajkamal8825@gmail.com"]
        
        # Initialize DataFrames
        insider = pd.DataFrame()
        insidergroupedbuy1m = pd.DataFrame()
        insidergroupedsell1m = pd.DataFrame()
        insiderCEObuy = pd.DataFrame()
        insiderCFOsell = pd.DataFrame()
        
        # Process each company
        for company in companies:
            print(f'Running for company: {company}')
            try:
                # Use timeout and timeout parameter for requests
                response = requests.get(
                    f'http://openinsider.com/screener?s={company}&o=&pl=&ph=&ll=&lh=&fd=3&fdr=&td=0&tdr=&fdlyl=&fdlyh=&daysago=&xp=1&xs=1&vl=&vh=&ocl=&och=&sic1=-1&sicl=100&sich=9999&grp=0&nfl=&nfh=&nil=&nih=&nol=&noh=&v2l=&v2h=&oc2l=&oc2h=&sortcol=0&cnt=100&page=1',
                    timeout=30
                )
                response.raise_for_status()
                
                # Use StringIO to handle HTML content
                html_content = io.StringIO(response.text)
                insider1 = pd.read_html(html_content)
                insider1 = insider1[-3] if len(insider1) > 2 else pd.DataFrame()
                
                if not insider1.empty:
                    insider1.columns = insider1.columns.astype(str).str.replace('\xa0', ' ', regex=False)
                    if 'Ticker' in insider1.columns:
                        insider = pd.concat([insider, insider1], ignore_index=True)
                    
            except Exception as e:
                print(f"Error processing company {company}: {e}")
                continue
        
        # Process the data if we have data
        if not insider.empty:
            # Normalize non-breaking spaces in OpenInsider HTML headers
            insider.columns = insider.columns.astype(str).str.replace('\xa0', ' ', regex=False)
            # Clean up the data and drop any rows with unparseable Value/Price
            insider['Value'] = pd.to_numeric(
                insider['Value'].astype(str).str.replace(r'[\$,]', '', regex=True),
                errors='coerce'
            )
            insider['Price'] = pd.to_numeric(
                insider['Price'].astype(str).str.replace(r'[\$,]', '', regex=True),
                errors='coerce'
            )
            insider = insider.dropna(subset=['Value', 'Price'])
            if insider.empty:
                print("No valid trade rows found after cleaning")
                return {"message": "No data found"}
            insider['Value'] = insider['Value'].astype(int)
            insider = insider.sort_values(by=['Value', 'Ticker'], ascending=False)
            
            # Group by ticker and aggregate
            insidergroupedbuy1m = insider.groupby(['Ticker']).agg({
                'Value': 'sum',
                'Price': 'mean',
                'Trade Date': 'max',
                'Filing Date': 'max'
            }).rename(columns={
                'Value': 'Total$Value',
                'Price': 'AvgPrice',
                'Trade Date': 'LatestTradeDate',
                'Filing Date': 'LatestFilingDate'
            })
            
            # Filter for large purchases
            insidergroupedbuy1m = insidergroupedbuy1m.loc[insidergroupedbuy1m['Total$Value'] > 900000]
            insidergroupedbuy1m = insidergroupedbuy1m.sort_values(by=['Total$Value'], ascending=False)
            
            # Filter for large sells
            insidergroupedsell1m = insider.groupby(['Ticker']).agg({
                'Value': 'sum',
                'Price': 'mean',
                'Trade Date': 'max',
                'Filing Date': 'max'
            }).rename(columns={
                'Value': 'Total$Value',
                'Price': 'AvgPrice',
                'Trade Date': 'LatestTradeDate',
                'Filing Date': 'LatestFilingDate'
            })
            
            # Filter for large sells
            insidergroupedsell1m = insidergroupedsell1m.loc[insidergroupedsell1m['Total$Value'] < -1000000]
            insidergroupedsell1m = insidergroupedsell1m.sort_values(by=['Total$Value'], ascending=True)
            
            # Filter for CEO buys
            insiderCEObuy = insider[insider['Title'].str.contains('CEO', case=False, na=False)]
            insiderCEObuy = insiderCEObuy[insiderCEObuy['Trade Type'].str.contains('Purchase', case=False, na=False)]
            
            # Filter for CFO sells
            insiderCFOsell = insider[insider['Title'].str.contains('CFO', case=False, na=False)]
            insiderCFOsell = insiderCFOsell[insiderCFOsell['Trade Type'].str.contains('Sale', case=False, na=False)]
            
            # Create HTML email content
            html = """\
<html>
<head><h2>CEO Buy:</h2></head>
<body>
""" + insiderCEObuy.to_html() + """
</body>
<head><h2>CFOSell:</h2></head>
<body>
""" + insiderCFOsell.to_html() + """
</body>
<head><h2>Buy:</h2></head>
<body>
""" + insidergroupedbuy1m.to_html() + """
</body>
<head><h2>Sell:</h2></head>
<body>
""" + insidergroupedsell1m.to_html() + """
</body>
</html>
"""
            
            # Send email via SES
            sender_email = "rajtradebot8825@gmail.com"
            AWS_REGION = "us-east-1"
            Subject = "Insider Trade In Last 3 Days-Lambda"
            CHARSET = "UTF-8"
            
            ses_client = boto3.client('ses', region_name=AWS_REGION)
            
            try:
                for person in recipients:
                    response = ses_client.send_email(
                        Destination={
                            'ToAddresses': [person]
                        },
                        Message={
                            'Body': {
                                'Html': {
                                    'Charset': CHARSET,
                                    'Data': html
                                }
                            },
                            'Subject': {
                                'Charset': CHARSET,
                                'Data': Subject
                            }
                        },
                        Source=sender_email
                    )
                    print(f"Email sent to {person}: Message ID: {response['MessageId']}")
                    
            except ClientError as e:
                print("Error sending email: {}".format(e.response['Error']['Message']))
                return {"error": str(e)}
                
        else:
            print("No data found for any company")
            return {"message": "No data found"}
            
    except Exception as e:
        print(f"Error in lambda handler: {e}")
        return {"error": str(e)}