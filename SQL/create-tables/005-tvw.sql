CREATE TABLE tvw (
    id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sector_id varchar(10),
    aoi varchar(3),
    sector_number int,
    sector_direction varchar(3),
    sector_directional int,
    tower_id varchar(8),
    band int,
    latitude double precision,
    longitude double precision,
    psap_id int,
    psap_name varchar(50),
    psap_address varchar(100),
    psap_contact varchar(25),
    tvw_file varchar(50),
    receipt_date date,
    is_active boolean
);
