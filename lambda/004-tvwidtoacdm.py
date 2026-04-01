import os
import pandas as pd
from sqlalchemy import create_engine, update, text, Table, MetaData #update, Table, and MetaData are used to update

engine = create_engine(f"postgresql://{os.environ['DB_USER']}:{os.environ['DB_PASS']}@{os.environ['DB_HOST']}/{os.environ['DB_NAME']}")

def lambda_handler(event, context):
	# This function just starts and talks to RDS directly
	print("Starting secondary processing on RDS data...")
	# Add your DB query logic here

	try:
		print('attempting query')
		
		acdm_query = text("""SELECT "id", "Sector_ID", "AOI", "Sector_Number", "Sector_Direction", "Sector_Directional", "Tower_ID", "Band", "Latitude", "Longitude" FROM acdm WHERE "TVW_ID" IS NULL AND "ACDM_Action" != 'Delete'""")
		tvw_query = text("""SELECT "id", "Sector_ID", "AOI", "Sector_Number", "Sector_Direction", "Sector_Directional", "Tower_ID", "Band", "Latitude", "Longitude" FROM tvw WHERE "Is_Active" = True""")

		ACDM = pd.read_sql(acdm_query, engine)
		TVW = pd.read_sql(tvw_query, engine)

		print("Connection successful! Data loaded from tables")
		
		df_joined = pd.merge(ACDM, TVW, on = 'Sector_ID', how = 'inner',
		suffixes=("_acdm", "_tvw"))
		
		COMPARE_COLS = ['AOI', 'Sector_Number', 'Sector_Direction', 'Sector_Directional', 'Tower_ID', 'Band', 'Latitude', 'Longitude']
		
		for c in COMPARE_COLS:
			df_joined[f"{c}_match"] = df_joined[f"{c}_acdm"] == df_joined[f"{c}_tvw"]
		
		
		#Identify full matches
			#loop through each row and add the TVW_id when the columns all match

		match_cols = [f"{c}_match" for c in COMPARE_COLS]

		df_joined["row_match"] = df_joined[match_cols].all(axis=1)
		
		df_joined["TVW_ID"] = df_joined["id_tvw"]
		
		matches = df_joined[df_joined["row_match"] == True]
		matches = matches[["id_acdm","TVW_ID"]]
		
		# 3. Use a single transaction for staging and updating
		with engine.begin() as conn:
			# A. Create a temporary staging table
			# 'if_exists=replace' ensures a clean start for this session
			matches.to_sql("tmp_xref", conn, index=False, if_exists="replace")

			# B. Execute the joined UPDATE
			# Syntax: UPDATE target SET col = source.col FROM source WHERE target.id = source.id
			update_query = text("""
				UPDATE acdm
				SET "TVW_ID" = tmp_xref."TVW_ID"
				FROM tmp_xref
				WHERE acdm.id = tmp_xref.id_acdm
			""")
			
			result = conn.execute(update_query)
			print(f"Update complete. Rows affected: {result.rowcount}")

			# C. (Optional) Drop the temp table, though Postgres cleans up 'replace' on disconnect
			conn.execute(text("DROP TABLE IF EXISTS tmp_xref"))


		return {"status": "success", "message": f"Processed {len(matches)} records."}

	except Exception as e:
		print(e)
		print('Error getting object {} from bucket {}. Make sure they exist and your bucket is in the same region as this function.'.format(key, bucket))
		raise e
