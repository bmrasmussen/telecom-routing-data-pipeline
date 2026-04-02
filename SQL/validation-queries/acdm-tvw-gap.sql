-- Pulls two key areas of analysis:
  -- Chanages that do not have a potential match (routing  supplier is late)
  -- Data where the change requested does not match the change received

SELECT a.*, t.*
FROM acdm AS a
LEFT JOIN tvw AS t
  ON a.sector_id = t.sector_id
  AND t.is_active = TRUE
  AND t.receipt_date > (a.created_date + INTERVAL '5 days')
  AND t.id NOT IN (SELECT tvw_id FROM acdm WHERE tvw_id IS NOT NULL)
WHERE a.tvw_id IS NULL;
