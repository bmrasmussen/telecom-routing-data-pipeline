# telecom-routing-data-pipeline
**Serverless Telecom Routing Data Pipeline**

This project implements a serverless data pipeline using AWS Lambda, Amazon RDS, EventBridge and CloudWatch to simulate telecom routing validation workflows.

The system ingests routing datasets, applies validation rules, and stores clean data in a relational database for querying and analysis.

## Table of Contents ##
* [Tech Stack](https://github.com/bmrasmussen/telecom-routing-data-pipeline/tree/main?tab=readme-ov-file#tech-stack)  
* [Dependency Management](https://github.com/bmrasmussen/telecom-routing-data-pipeline/tree/main?tab=readme-ov-file#tech-stack)  
* [Data Flows & Architecture](https://github.com/bmrasmussen/telecom-routing-data-pipeline/blob/main/README.md#data-flows--architecture)  
* [Data Model](https://github.com/bmrasmussen/telecom-routing-data-pipeline/tree/main?tab=readme-ov-file#data-model)  
* [Security Architecture](https://github.com/bmrasmussen/telecom-routing-data-pipeline/tree/main?tab=readme-ov-file#security-architecture)  
  - [VPC Design](https://github.com/bmrasmussen/telecom-routing-data-pipeline/edit/main/README.md#1-vpc-design)  
  - [VPC Endpoints](https://github.com/bmrasmussen/telecom-routing-data-pipeline/edit/main/README.md#2-vpc-endpoints)  
  - [Security Groups](https://github.com/bmrasmussen/telecom-routing-data-pipeline/edit/main/README.md#3-security-groups)  
  - [IAM Roles & Policies](https://github.com/bmrasmussen/telecom-routing-data-pipeline/edit/main/README.md#4-iam-roles--policies)
* [Set Up Process](https://github.com/bmrasmussen/telecom-routing-data-pipeline/blob/main/README.md#set-up-process)
* [Run Process](https://github.com/bmrasmussen/telecom-routing-data-pipeline/blob/main/README.md#run-process)
* [Future Improvements](https://github.com/bmrasmussen/telecom-routing-data-pipeline/blob/main/README.md#future-improvements)

## Tech Stack

- AWS Lambda (data processing)
- Amazon RDS (PostgreSQL)
- CloudWatch (logging & monitoring)
- AWS EventBridge
- Python (processing logic)
- SQL (schema & validation)
- S3 (file storage)

## Dependency Management
**Lambda Layers (Python 3.11)**
- AWS SDK for pandas (AWS available): Provides pandas and awswrangler for dataframe operations
- Custom Validation Layer (Docker Built): Contains datacompy for row-level data comparisons
- Database Enginer Layer (Docker Built): Contains SQLAlchemy and psycopg2-binary for PostgreSQL connectivity

*Docker builds ensure compatibility with the Amazon Linux 2023 runtime*

**Core Libraries**
| Category | Libraries | Purpose |
|--------|--------|--------|
| Data Processing | pandas, datacompy | Core dataframe logic and data comparisons/validations |
| AWS Integration | boto3, awswrangler | Managing AWS resources and simplifying S3-to-Pandas data flows |
| Database | sqlalchemy, psycopg2-binary | Handling structured data exchange and RDS connectivity |
| Utilities | os, datetime, collections | Environment variable management, timestamping and advanced data structures |
| Network/Parsing | urlib.parse | Handling URL-encoded event data from S3 or API triggers |

## Data Flows & Architecture

### Stage 1: Routing Change Detection
*Identifies the delta between previous and current routing to determine necessary modifications in terms of Add, Changes, and Deletes (acdm's)*
1. EventBridge triggers AWS based on a cron schedule
2. AWS Lambda runs comparisons and data quality checks
3. Proposed routing changes are stored in RDS
4. Error handling is managed in CloudWatch

```mermaid
flowchart LR
  event["EventBridge
            (Scheduled Trigger)"]
  lambda["AWS Lambda
            (Execution Role Attached)"]
  rds["Amazon RDS
            (PostgreSQL)"]
  event --> lambda
  lambda --> rds

  cloud["CloudWatch
            (Error Log & Monitoring)"]
```

### Stage 2: Routing Change Submission Flow
*Pulls and processes in-scope acdm's that have met data quality requirements for submission*
1. AWS is manually triggered in CloudShell with submission scope provided via JSON
2. AWS Lambda pulls routing data within scope that meets quality requirements
3. AWS Lambda stores routing changes in RDS and exports the CSV to S3 for submission
4. Error handling is managed in CloudWatch

```mermaid
flowchart LR
  shell["CloudShell
            (Manual Trigger w/ Payload)"]
  lambda["AWS Lambda
            (Python)"]
  s3["S3
            (Output)"]
  rds["Amazon RDS
            (PostgreSQL)"]
  shell --> lambda
  lambda --> rds
  lambda --> s3

  cloud["CloudWatch
            (Error Log & Monitoring)"]
```

### Stage 3: Routing Change Receipts Flow
*Documents and validates routing change confirmations and marks previous datasets and requests complete*
1. Routing change confirmations are loaded into S3
2. S3 trigger set in AWS Lambda runs the script for processing
3. AWS Lambda loads data from S3
4. AWS Lambda marks previous records as inactive and adds new records in RDS
5. A destination Lambda function is triggered once the initial has been completed
7. AWS Lambda conducts a validation process matching routing changes submitted and received to confirms successful matches
8. Error handling is managed in CloudWatch

```mermaid
flowchart LR

  lambda1["AWS Lambda
            (Python)"]
  lambda2["AWS Lambda
            (Python)"]
  s3["S3
            (Input)"]
  rds["Amazon RDS
            (PostgreSQL)"]
  s3 --> lambda1
  lambda1 --> lambda2
  lambda2 --> rds

  cloud["CloudWatch
            (Error Log & Monitoring)"]
```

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
- sector_id represents the unique routing identifier, but is only unique in the tower_data table (current network design) and ACTIVE routing (tvw = active)
- id fields in proposed_acdm, acdm, and tvw provide identifiers throughout the routing stages

Example Query:

Find a count of towers actively routed to each PSAP (Public Safety Answering Point)

```sql (Postgres)
SELECT psap_id, psap_name, count(DISTINCT tower_id) AS towers
FROM tvw
WHERE is_active
GROUP BY psap_id, psap_name;
```

## Notes

This project is a personal implementation designed to simulate production-level telecom data pipelines and demonstrate a cloud-based implementation of previous work experience. Routing data is intentionally not a perfect replication of true routing data. It is meant exclusively to document the data processes, not truly replicate live data.

## Security Architecture

This project uses a layered security model combining VPC isolation, IAM role-based access control, VPC endpoints, and security groups to ensure secure communication between services.

### 1. VPC Design

All compute and database resources are deployed within a Virtual Private Cloud (VPC):

- **Private Subnets**
  - AWS Lambda
  - Amazon RDS (PostgreSQL)
- **No public internet access**
- Lambda communicates with RDS entirely within the VPC


### 2. VPC Endpoints

Since Lambda runs inside a VPC, VPC endpoints (attached to Lambda subnet route table) are used to enable private access to AWS services without requiring internet access.

| Service | Endpoint Type | Purpose |
|--------|--------|--------|
| S3 | Gateway | Read/write routing datasets |
| CloudWatch Logs | Interface | Private logging |

This eliminates the need for a NAT Gateway and keeps traffic within AWS’s private network.


### 3. Security Groups

Security groups restrict network traffic between services.

**Lambda Security Group**
- Outbound:
  - Allows traffic to RDS on port 5432
  - Allows HTTPS (port 443) for communication with AWS services (S3 via VPC endpoint)

**RDS Security Group**
- Inbound:
  - Allows traffic from Lambda security group on port 5432
- No public access

**Design Principles**
- No open IP ranges (0.0.0.0/0)
- Access restricted via **security group references**, not IP addresses
- Database accessible only from Lambda

**Traffic Flow:**

Lambda SG  
   ├──▶ RDS SG (port 5432)  
   └──▶ HTTPS (443) → AWS Services (via VPC Endpoints)


### 4. IAM Roles & Policies

All service permissions are managed through IAM roles following least-privilege principles.

**Lambda Execution Role**
- S3: Read/write access to specific bucket
- CloudWatch: Logging permissions
- User/Role: Trigger via CloudShell

*Main policy (IAM)*

```json
{
  "Version": "2012-10-17",
  "Statement": [
    
    {
      "Sid": "CloudWatchLogging",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:*:*:log-group:/aws/lambda/*"
    },

    {
      "Sid": "S3ReadWriteAccess",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::your-bucket-name/*"
    },

    {
      "Sid": "S3ListBucket",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::your-bucket-name"
    },

    {
      "Sid": "StepFunctionsExecution",
      "Effect": "Allow",
      "Action": [
        "states:StartExecution"
      ],
      "Resource": "*"
    }

  ]
}
```


*Trust Policy*
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}

```

**EventBridge → Lambda Permission**

```json
{
  "Effect": "Allow",
  "Principal": {
    "Service": "events.amazonaws.com"
  },
  "Action": "lambda:InvokeFunction",
  "Resource": "arn:aws:lambda:region:account-id:function:your-function-name"
}

```

**User/Role → Lambda Permission (via CloudShell)**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "lambda:InvokeFunction",
      "Resource": "arn:aws:lambda:REGION:ACCOUNT_ID:function:acdm"
    }
  ]
}

```

S3 Gateway Endpoint: By using an S3 VPC Endpoint, all data traffic between Lambda and S3 stays within the AWS private network, improving security and reducing data transfer costs.


# Set Up Process

1. Set up a PostgreSQL database in RDS and connect locally
1. [Create SQL](https://github.com/bmrasmussen/telecom-routing-data-pipeline/tree/main/SQL/create-tables) tables
1. Create the S3 bucket and folders
    - `acdm/`
    - `tvw/`
1. Create Lambda functions
    - `proposedacdm`
    - `acdm`
    - `loadtvw`
    - `tvwidtoacdm`
1. Create Lambda Layers
1. Attach Lambda Layers to each Lambda function
1. Connect EventBridge to the `proposedacdm` Lambda and confirm that Lambda Invoke permission was applied
1. Set cron schedule for `proposedacdm` Lambda in EventBridge
1. Establish additional [IAM Roles & Policies](https://github.com/bmrasmussen/telecom-routing-data-pipeline/blob/main/README.md#4-iam-roles--policies) and [Security Groups](https://github.com/bmrasmussen/telecom-routing-data-pipeline/blob/main/README.md#3-security-groups)
1. Set AWS Lambda to run on the VPC where the RDS exists
1. Set up the [VPC Endpoints](https://github.com/bmrasmussen/telecom-routing-data-pipeline/blob/main/README.md#2-vpc-endpoints) for S3 and CloudWatch
1. Ensure IAM role is set to allow specific users to trigger `acdm` lambda functions via CloudShell



# Run Process

### 1. Proposed ACDM & Quality Issues ##

Runs automatically based on the cron schedule set in EventBridge. If a refresh is requested between scheduled runs, the `proposedacdm` Lambda function can be triggered manually in Lambda or by triggering it through CloudShell with the following JSON script:

```json

aws lambda invoke \
  --function-name proposedacdm \
  --cli-binary-format raw-in-base64-out \
  output.json

```

### 2. Run ACDM ##

Run the following JSON payload and trigger script - with the AOI that has been approved for submission - in CloudShell to trigger the acdm Lambda function.

```json

aws lambda invoke \
  --function-name acdm \
  --cli-binary-format raw-in-base64-out \
  --payload '{"aoi":"SEA"}' \
  output.json

```

A csv file will have been created and sent to the date-partitioned S3 folder and can be submitted to the routing supplier.

### 3. TVW - Routing Change Receipt ##

Once a new TVW has been received (confirmation routing CSV provided from supplier) has been added to S3, the tvw and then the tvw_id script will automatically trigger.

SQL and associated dashboards can be leveraged to evaluate completeness and accuracy of changes requested and received


# Future Improvements

1. Secret Management: Transition from Lambda Environment Variables to AWS Secrets Manager for database credentials.
2. Infrastructure as Code (IaC): Migrate manual console configurations to Terraform or AWS SAM.
3. CI/CD: Implement GitHub Actions to automate the building of Docker layers and deployment to AWS
4. Split proposedacdm Lambda into two separate stages with the quality issues script set as a destination to the delta detection logic for easier access to data quality evaluation logic and ease of updates


