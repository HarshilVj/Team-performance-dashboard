WITH base_users AS (
    SELECT DISTINCT soa.aduserid
    FROM state_operations_audits soa
    WHERE soa.action_time >= :start_time
      AND soa.action_time < :end_time
)
SELECT
    a.id,
    a.employeename
FROM admin a
INNER JOIN base_users bu
    ON bu.aduserid = a.id;

