import os
import json
import boto3
import pandas as pd
import awswrangler as wr
from datetime import date, datetime
from sqlalchemy import create_engine, update, text, Table, MetaData

DB_URL = f"postgresql://{os.environ['DB_USER']}:{os.environ['DB_PASS']}@{os.environ['DB_HOST']}/{os.environ['DB_NAME']}"
engine = create_engine(DB_URL)
metadata = MetaData()

def lambda_handler(event, context):
    # Payload format: {"aoi": "SEA"}
    AOI = event.get('aoi')
    
    pending_query = text("""SELECT * FROM proposed_acdm WHERE "Quality_Check" != 'INVALID' AND "AOI" = :aoi""")

    try:
        with engine.connect() as conn:
            pending_acdm = pd.read_sql(pending_query, conn, params={"aoi": AOI})
        
        if pending_acdm.empty:
            return {'statusCode': 200, 'body': json.dumps(f"No records found for {AOI}")}

        print(f"Data loaded for {AOI}. Sample:\n", pending_acdm.head())

        # Data Cleaning
        pending_acdm = pending_acdm.drop(columns=['id'])
        ACDM_Approved = pending_acdm.drop(columns=["quality_check", "created_date"])
        File_Name = f"ACDM_{AOI}_{date.today().strftime('%d%b%Y')}.csv"

        # Prepare Record for Append
        ACDM_record = pending_acdm.drop(columns=["quality_check"])
        ACDM_record['submitted_date'] = date.today().strftime('%d-%b-%y')
        ACDM_record['acdm_file'] = File_Name
        ACDM_record['tvw_id'] = None

        # Write to Database
        ACDM_record.to_sql(name='acdm', con=engine, if_exists='append', index=False, chunksize=1000)

        # 3. Update 'tvw' Table (using engine.begin() for transaction)
        Deletes = ACDM_record[ACDM_record['acdm_action'] == 'Delete']
        if not Deletes.empty:
            tvw_delete = list(Deletes['sector_id'])
            table = Table('tvw', metadata, autoload_with=engine)
            
            with engine.begin() as conn:
                stmt = update(table).where(table.c.Sector_ID.in_(tvw_delete)).values(Is_Active=0)
                result = conn.execute(stmt)
                print(f"Update complete. Rows affected: {result.rowcount}")

        # 4. Upload to S3 via awswrangler
        prefix = File_Name.split('.')[0] + '_'
        today = datetime.now()
        
        df_s3 = ACDM_Approved.copy()
        df_s3["year"] = today.year
        df_s3["month"] = today.month
        df_s3["day"] = today.day

        wr.s3.to_csv(
            df=df_s3,
            path="s3://dish-replication-acdm/acdm/",
            dataset=True,
            partition_cols=["year", "month", "day"],
            filename_prefix=prefix,
            index=False,
            mode="append"
        )

        return {
            'statusCode': 200,
            'body': json.dumps(f"Success: Processed {AOI} and uploaded to S3.")
        }

    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps(f"Process failed: {str(e)}")
        }
