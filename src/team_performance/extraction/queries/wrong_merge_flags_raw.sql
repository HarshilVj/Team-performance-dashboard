WITH base_merge_actions AS (
    SELECT
        soa.id,
        soa.trip_id,
        soa.aduserid,
        soa.action_time
    FROM state_operations_audits soa
    WHERE soa.action_time >= :start_time
      AND soa.action_time < :end_time
      AND soa.trip_id IS NOT NULL
      AND soa.action_type = 1
)
SELECT DISTINCT
    bma.id AS source_action_id,
    bma.trip_id,
    bma.aduserid,
    bma.action_time
FROM base_merge_actions bma
WHERE EXISTS (
    SELECT 1
    FROM state_operations_audits zz
    WHERE zz.trip_id = bma.trip_id
      AND zz.action_type IN (5, 6, 7)
      AND zz.action_time > bma.action_time + INTERVAL '30 minutes'
      AND zz.aduserid != bma.aduserid
);
