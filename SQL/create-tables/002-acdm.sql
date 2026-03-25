CREATE TABLE proposed_acdm(
	id int NOT NULL GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
	sector_id varchar(15),
	aoi varchar(3),
    sector_number int,
    sector_direction varchar(3),
    sector_directional int,
    tower_id varchar(8),
    band int,
    latitude double precision,
    longitude double precision,
	acdm_action varchar(10),
	created_date date
	);
