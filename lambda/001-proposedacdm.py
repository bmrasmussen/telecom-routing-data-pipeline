# Database host, name, user and password are all stored in Environmental Variables

import os
import pandas as pd
import numpy as np
from sqlalchemy import create_engine, text, bindparam
from datacompy.core import Compare
from datetime import date
from collections import defaultdict

engine = create_engine(f"postgresql://{os.environ['DB_USER']}:{os.environ['DB_PASS']}@{os.environ['DB_HOST']}/{os.environ['DB_NAME']}")

def lambda_handler(event, context):
    global engine #lets python know that I'm referring to the engine defined above rather than a local engine in the function

    acdm_actions = ('Add', 'Change')

    tower_query = f"SELECT * FROM tower_data"
    acdm_query = text("""SELECT sector_id, aoi, sector_number, sector_direction,
        sector_directional, tower_id, band, "latitude", "longitude"
    FROM acdm
    WHERE acdm_action IN :action
    AND tvw_id IS NULL
    """)

    pending_query = text("""SELECT sector_id FROM acdm
    WHERE acdm_action IN :action
    AND tvw_id IS NULL
    """)

    tvw_query = text("""SELECT sector_id, aoi, sector_number, sector_direction,
        sector_directional, tower_id, band, "latitude", "longitude"
    FROM tvw
    WHERE is_active TRUE
    """)

    try:
        # Use read_sql to fetch the data
        pending_sectors = list([pd.read_sql(pending_query, engine, params={"action": acdm_actions})])
        
        tower = pd.read_sql(tower_query, engine)
        acdm = pd.read_sql(acdm_query, engine, params={"action": acdm_actions})
        tvw = pd.read_sql(tvw_query, engine, params={"sectors": pending_sectors})
        
        
        # Display the first few rows
        print("Connection successful! Data loaded into DataFrame:")
        #print(tvw.head())

    except Exception as e:
        print(f"An error occurred: {e}")

    finally:
        # Optional: Dispose the engine to close connections
        engine.dispose()

    

    P_ACDM_Type = "Full"

    #Which AOIs are being rerun
    AOI_Scope = ('WAS','LVA','NMA','SEA','MIN')

    #"Full" or "Partial"

    #UPDATE PROCESS
        #Key change: RESEED the tables (restart index columns) should only happen if replacing the entire P_ACDM table

    if P_ACDM_Type == "Full":
        index_start = 0
    else:
        index_start = (max(set(pd.read_sql("""SELECT id FROM proposed_acdm""", engine)['id'])) + 1)

    current = pd.concat([tvw,acdm])


    compare = Compare(
        tower,
        current,
        join_columns="sector_id
    )

    ACDM_A = compare.df1_unq_rows
    ACDM_A['acdm_action'] = 'Add'

    ACDM_D = compare.df2_unq_rows
    ACDM_D['acdm_action'] = 'Delete'

    changes = compare.all_mismatch()

    sector_updates = changes['sector_id']

    ACDM_C = tower[tower['sector_id'].isin(sector_updates)]

    ACDM_C = ACDM_C.copy()

    ACDM_C['acdm_action'] = 'Change'

    #UNION: ACDM_A + ACDM_D + ACDM_C
    ACDM_Proposed = pd.concat([ACDM_A, ACDM_D, ACDM_C], ignore_index=True)

    ACDM_Proposed['Created_Date'] = date.today().strftime('%d-%b-%y')
    ACDM_Proposed['sector_number'] = ACDM_Proposed['sector_number'].astype(int)
    ACDM_Proposed['band'] = ACDM_Proposed['band'].astype(int)
    ACDM_Proposed['sector_directional'] = ACDM_Proposed['sector_directional'].astype(int)

    ACDM_Proposed.index = range(index_start, index_start + len(ACDM_Proposed))

    ACDM_Proposed = ACDM_Proposed.reset_index()

    ##QUALITY CHECK
    print('reached quality check stage')

    P_ACDM_Qual_Check = ACDM_Proposed[ACDM_Proposed['acdm_action'] != 'Delete'].copy()

    P_ACDM_Qual_Check['sector_number'] = P_ACDM_Qual_Check['sector_number'].astype(int)
    P_ACDM_Qual_Check['band'] = P_ACDM_Qual_Check['band'].astype(int)

    AOIs = {'WAS', 'LVA', 'NMA', 'SEA', 'MIN'}
    directions = {"N","E","S","W","NE","NW","SE","SW"}
    bands = {78, 70, 77}

    lat_str = P_ACDM_Qual_Check["latitude"].astype(str)
    lat_decimal_part = lat_str.str.split(".").str[1]
    long_str = P_ACDM_Qual_Check["longitude"].astype(str)
    long_decimal_part = long_str.str.split(".").str[1]

    #Rules that must be applied for a sector to meet basic routing requirements

    rules = {
            "Sector ID Issue": P_ACDM_Qual_Check["sector_id"] != P_ACDM_Qual_Check["tower_id"].astype(str) + P_ACDM_Qual_Check["band"].astype(str) + P_ACDM_Qual_Check["sector_number"].astype(str),
            "AOI Issue": ~P_ACDM_Qual_Check["aoi"].isin(AOIs),
            "Sector Number Issue": ~P_ACDM_Qual_Check['sector_number'].isin(range(1,7)),
            "Sector Direction is invalid":  ~P_ACDM_Qual_Check["sector_direction"].isin(directions),
            "Sector Directional is out of range": ~P_ACDM_Qual_Check['Sector_Directional'].isin(range(0,360)),
            "Tower ID is invalid": ~P_ACDM_Qual_Check["Tower_ID"].str.match(r"^\d{5}[A-Za-z]{1}\d$", na=False),
            "Band Issue": ~P_ACDM_Qual_Check["Band"].isin(bands),
            "Latitude is insufficient": lat_decimal_part.str.len() < 4,
            "Latitude is insufficient": long_decimal_part.str.len() < 4
    }

    data_quality_issues = defaultdict(list)

    for issue_name, mask in rules.items():
        for record_id in P_ACDM_Qual_Check.loc[mask, "index"]:
            data_quality_issues[record_id ].append(issue_name)

    data_quality_issues = dict(data_quality_issues)

    issue_dfs = []

    for issue_name, mask in rules.items():
        temp = P_ACDM_Qual_Check.loc[mask, ["index", "AOI", "Sector_ID", "Created_Date"]].copy()
        temp["issue"] = issue_name
        issue_dfs.append(temp)

    quality_issue_df = pd.concat(issue_dfs, ignore_index=True)


    #Guidelines for elements that may be accurate, but require review prior to submission

    review = {
            "Latitude requires review": (lat_decimal_part.str.len() >= 4) & (lat_decimal_part.str.len() < 6),
            "Latitude requires review": (long_decimal_part.str.len() >= 4) & (long_decimal_part.str.len() < 6)
    }

    data_quality_review = defaultdict(list)

    for issue_name, mask in review.items():
        for record_id in P_ACDM_Qual_Check.loc[mask, "index"]:
            data_quality_review[record_id ].append(issue_name)

    data_quality_review = dict(data_quality_review)

    review_dfs = []

    for issue_name, mask in review.items():
        temp = P_ACDM_Qual_Check.loc[mask, ["index", "AOI", "Sector_ID", "Created_Date"]].copy()
        temp["review"] = issue_name
        review_dfs.append(temp)

    quality_review_df = pd.concat(review_dfs, ignore_index=True)

    #Merge P_ACDM with data quality issues to create an approved list
        #drop any row that has a quality issue

    P_ACDM_split0 = pd.merge(ACDM_Proposed, quality_issue_df, on = ["index", "AOI", "Sector_ID", "Created_Date"], how = 'outer', suffixes = ("_pacdm","issue"))

    P_ACDM_split1 = pd.merge(P_ACDM_split0, quality_review_df, on = ["index", "AOI", "Sector_ID", "Created_Date"], how = 'outer', suffixes = ("_pacdm","review"))

    #P_ACDM_split1.columns
    P_ACDM_Categorized = P_ACDM_split1.drop(columns = ['Sector_Number', 'Sector_Direction',
        'Sector_Directional', 'Tower_ID', 'Band', 'Latitude', 'Longitude',
        'ACDM_Action'])

    conditions = [
        P_ACDM_Categorized["issue"].notna(),
        P_ACDM_Categorized["review"].notna(),
    ]

    choices = ["INVALID", "REVIEW Lat/Long"]

    P_ACDM_Categorized["Quality_Check"] = np.select(
        conditions,
        choices,
        default="VALID"
    )

    P_ACDM_Categorized = P_ACDM_Categorized.drop(columns = ["issue","review"])

    P_ACDM_Categorized = pd.merge(ACDM_Proposed, P_ACDM_Categorized, on = ["index", "AOI", "Sector_ID", "Created_Date"], how = 'inner')

    P_ACDM_Categorized = P_ACDM_Categorized.drop_duplicates()

    quality_issue_df = quality_issue_df.rename(columns=({"index":"P_ACDM_id", "issue":"Issue"}))



    ##DELETE ROWS FROM P_ACDM table
    full_delete_query = text("""TRUNCATE TABLE proposed_acdm
    RESTART IDENTITY""")
    partial_delete_query = text("""DELETE FROM proposed_acdm
    WHERE "AOI" IN :AOI_Scope
    """)

    try:
        if P_ACDM_Type == "Full":
            with engine.begin() as conn:
                # Use DELETE + RESEED for safety
                conn.execute(full_delete_query)
                #conn.execute(text("DBCC CHECKIDENT ('dbo.[Proposed_ACDM]', RESEED, 0)"))
        
        else:
            stmt = partial_delete_query.bindparams(bindparam("AOI_Scope", expanding=True))
        
            with engine.begin() as conn:
                conn.execute(stmt, {"AOI_Scope": tuple(AOI_Scope)})

        # Display the first few rows
        print("Deletion successful!")


    except Exception as e:
        print(f"An error occurred: {e}")

    #finally:
        # Optional: Dispose the engine to close connections
        #engine.dispose()

    full_delete_query = text("""TRUNCATE TABLE p_acdm_quality_issues
    RESTART IDENTITY""")
    partial_delete_query = text("""DELETE FROM p_acdm_quality_issues
    WHERE "AOI" IN :AOI_Scope
    """)


    try:
        if P_ACDM_Type == "Full":
            with engine.begin() as conn:
                # Use DELETE + RESEED for safety
                conn.execute(full_delete_query)
                #conn.execute(text("DBCC CHECKIDENT ('dbo.[Proposed_ACDM]', RESEED, 0)"))
        
        else:
            stmt = partial_delete_query.bindparams(bindparam("AOI_Scope", expanding=True))
        
            with engine.begin() as conn:
                conn.execute(stmt, {"AOI_Scope": tuple(AOI_Scope)})

        # Display the first few rows
        print("Deletion successful!")


    except Exception as e:
        print(f"An error occurred: {e}")

    #finally:
        # Optional: Dispose the engine to close connections
        #engine.dispose()


    ##Add new rows to P_ACDM
    try:
        P_ACDM_Categorized.to_sql(
            name='proposed_acdm',    # Target table name
            con=engine,               # The connection engine
            if_exists='append',       # 'fail', 'replace', or 'append'
            index=False,              # Don't write the DataFrame index as a column
            chunksize=1000            # Useful for very large datasets
        )
        print("DataFrame loaded successfully!")
    except Exception as e:
        print(f"An error occurred: {e}")

    #Quality Issue Table
    try:
        quality_issue_df.to_sql(
            name='p_acdm_quality_issues',    # Target table name
            con=engine,               # The connection engine
            if_exists='replace',       # 'fail', 'replace', or 'append'
            index=False,              # Don't write the DataFrame index as a column
            chunksize=1000            # Useful for very large datasets
        )
        print("DataFrame loaded successfully!")
    except Exception as e:
        print(f"An error occurred: {e}")
