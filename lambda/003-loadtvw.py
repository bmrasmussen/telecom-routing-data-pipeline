import os
import boto3
from datetime import date, datetime
import urllib.parse
import pandas as pd
from sqlalchemy import create_engine, text

print('Loading function')

s3 = boto3.client('s3')

# Optimization: Define the engine OUTSIDE the handler so it can be reused
# across warm invocations to improve performance.

engine = create_engine(f"postgresql://{os.environ['DB_USER']}:{os.environ['DB_PASS']}@{os.environ['DB_HOST']}/{os.environ['DB_NAME']}")

def lambda_handler(event, context):
    bucket = event['Records'][0]['s3']['bucket']['name']
    raw_key = event['Records'][0]['s3']['object']['key']
    key = urllib.parse.unquote_plus(raw_key)

    try:
        #Read CSV from S3 into Pandas Dataframe
        print(f"Reading {key} from {bucket}...")
        response = s3.get_object(Bucket=bucket, Key=key)

        print(response)

        df = pd.read_csv(response['Body'])
        
        print("CSV read successfully. First 5 rows:")
        print(df.head())

        #Convert key into file name stored as df column
        fname = os.path.basename(key)
        df['TVW_File'] = fname
        df["Receipt_Date"] = datetime.strptime(fname.split("_")[-1].replace(".csv", ""), '%d%b%Y').strftime('%d-%b-%y')
        df['Is_Active'] = True

        df.columns = (
            df.columns
            .str.replace(" ", "_")
            .str.replace("-", "_")
)

        print(df.head())


        ids_to_deactivate = tuple(df['Sector_ID'].unique())

        print('Tuple generated')

        if ids_to_deactivate:
            # 5. DB Operation 1: Mark existing records as inactive
            # We use a context manager (with) to ensure the connection closes
            with engine.connect() as conn:
                query = text("""
                    UPDATE tvw 
                    SET "Is_Active" = False 
                    WHERE "Sector_ID" IN :ids
                """)
                # Pass IDs as a parameter to prevent SQL injection
                conn.execute(query, {"ids": ids_to_deactivate})
                conn.commit()
                print(f"Deactivated existing records for IDs: {ids_to_deactivate}")

        print('ids deactivated')

        # 6. DB Operation 2: Append the new DataFrame
        # 'Active' column in DF should be True/False as needed before this step
        df.to_sql('tvw', engine, if_exists='append', index=False)
        
        return {"status": "success", "message": f"Processed {len(df)} records."}


    except Exception as e:
        print(e)
        print('Error getting object {} from bucket {}. Make sure they exist and your bucket is in the same region as this function.'.format(key, bucket))
        raise e
