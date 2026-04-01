--Pulls all proposed changes with quality issues

SELECT *
FROM proposed_acdm AS a
LEFT JOIN p_acdm_quality_issues AS qi
ON a.sector_id = qi.sector_id
