# telecom-routing-data-pipeline
Serverless Telecom Routing Data Pipeline

## Overview
This project implements a serverless data pipeline using AWS Lambda, Amazon RDS, and CloudWatch to simulate telecom routing validation workflows.

The system ingests routing datasets, applies validation rules, and stores clean data in a relational database for querying and analysis.


## Architecture

                ┌────────────────────┐
                │    EventBridge     │
                │ (Scheduled Trigger)│
                └─────────┬──────────┘
                          │
                          ▼
                ┌────────────────────┐
                │   Step Functions   │
                │  (Orchestration)   │
                └─────────┬──────────┘
                          │
                          ▼
                ┌────────────────────────────┐
                │        AWS Lambda          │
                │  (Execution Role Attached) │
                └───────┬─────────┬──────────┘
                        │         │
        ┌───────────────┘         └───────────────┐
        ▼                                         ▼
  ┌────────────────────┐
  │  		 S3		   │
  │  (Input & Output)  │
  └─────────┬──────────┘


		
┌────────────────────┐                 ┌────────────────────┐
│        S3          │                 │     Amazon RDS     │
│ (Input & Output)   │                 │    (PostgreSQL)    │
└─────────┬──────────┘                 └─────────┬──────────┘
          ▼                                      ▼
 (GetObject / PutObject)                (DB Connection)

    
                ┌────────────────────┐
                │    CloudWatch      │
                │  Logs & Monitoring │
                └────────────────────┘



## Tech Stack

- AWS Lambda (data processing)
- Amazon RDS (PostgreSQL)
- CloudWatch (logging & monitoring)
- Step Functions
- AWS EventBridge
- Python (ETL logic)
- SQL (schema & validation)
- S3 (file storage)

## Data Flows
 - Each managed through EventBridge

Routing Change Detection Flow:
	1. Step Function batch process schedule
	2. AWS Lambda runs comparisons and data quality checks
	3. Proposed routing changes are stored in RDS
	4. Logs are tracked in CloudWatch

Routing Change Submission Flow:
	1. Step Function is manually triggered with submission scope provided in JSON
	2. AWS Lambda pulls routing data that meets quality requirements
	3. AWS Lambda stores routing changes in RDS and exports the CSV for submission in S3
	4. Logs are tracked in CloudWatch

Routing Change Receipts Flow:
	1. Routing change confirmations are loaded into S3
	2. Step Functions triggers AWS Lambda for processing
	3. AWS Lambda loads data from S3
	4. AWS Lambda marks previous records as inactive and adds new records in RDS
	5. Step Functions triggers the second Lambda function once the previous has completed
	6. AWS Lambda conducts a validation process matching routing changes submitted and received and confirms successful matches
	7. Logs are tracked in CloudWatch


## Data Model

Main Tables:
- tower_data (sector_id, aoi, sector_number, sector_directional, tower_id, band, latitude, longitude)
- proposed_acdm (id, sector_id, aoi, sector_number, sector_directional, tower_id, band, latitude, longitude, acdm_action, created_date, quality_check)
- p_acdm_quality_issues (p_acdm_id, aoi, sector_id, created_date, issue)
- acdm (id, tvw_id, sector_id, aoi, sector_number, sector_directional, tower_id, band, latitude, longitude, acdm_file, acdm_action, created_date, submitted_date)
- tvw (id, sector_id, aoi, sector_number, sector_directional, tower_id, band, latitude, longitude, psap_id, psap_name, psap_address, psap_contact, tvw_file, receipt_date, is_active)

Relationships:
- acdm.tvw_id to tvw.id
- p_acdm_quality_issues.p_acdm_id to proposed_acdm.id

Keys:
- sector_id represents the unique routing identifier
- id fields in proposed_acdm, acdm, and tvw provide identifiers throughout the routing stages

Example Query:

Find a count of towers actively routed to each PSAP (Public Safety Answering Point)

```sql (Postgres)
SELECT psap_id, psap_name, count(DISTINCT tower_id) AS towers
FROM tvw
WHERE is_active
GROUP BY psap_id, psap_name;
