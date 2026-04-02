CREATE TABLE p_acdm_quality_issues(
    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
	aoi varchar(3),
	p_acdm_id int,
	sector_id varchar(10),
	created_date date,
	issue varchar(50)
	);
