CREATE TABLE acdm(
	id int NOT NULL GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
	acdm_action varchar(10),
	tvw_id int,
	sector_id varchar(15),
	aoi varchar(3),
    sector_number int,
    sector_direction varchar(3),
    sector_directional int,
    tower_id varchar(8),
    band int,
    latitude double precision,
    longitude double precision,
	acdm_file varchar(25),
	created_date date,
	submitted_date date
	);
