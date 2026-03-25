-- Tower data is the only table where sector_id is unique as this is the network design details that routing is designed on

CREATE TABLE Tower_Data

(
	sector_id varchar(15) NOT NULL UNIQUE,
	aoi varchar(3),
	sector_number int,
	sector_direction varchar(3),
	sector_directional int,
	tower_id varchar(8),
	band int,
	latitude double precision,
	longitude double precision,
	CONSTRAINT sector_id PRIMARY KEY(sector_id)
	)
