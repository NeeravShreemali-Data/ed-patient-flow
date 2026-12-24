-- Ontario's three groups against their targets: 4 hours for low-urgency patients sent home,
-- 8 hours for high-urgency patients sent home and for everyone admitted. "Within" includes a stay
-- of exactly the target. The 90th percentile is the shortest stay that at least 90% of visits
-- finished within (nearest rank), so it is always a stay that happened.
DROP TABLE IF EXISTS dim_target;
CREATE TABLE dim_target (patient_group TEXT PRIMARY KEY, label TEXT, target_min INTEGER);
INSERT INTO dim_target VALUES ('LOW_DISCHARGED', 'Low urgency, sent home', 240),
                              ('HIGH_DISCHARGED', 'High urgency, sent home', 480),
                              ('ADMITTED', 'Admitted to hospital', 480);

DROP VIEW IF EXISTS rpt_performance;
CREATE VIEW rpt_performance AS
WITH scoped AS (
    SELECT 'ALL' AS month, patient_group, los_min FROM fct_visits WHERE los_min IS NOT NULL
    UNION ALL SELECT arrival_month, patient_group, los_min FROM fct_visits WHERE los_min IS NOT NULL),
ranked AS (
    SELECT s.*, t.label, t.target_min,
           ROW_NUMBER() OVER (PARTITION BY month, s.patient_group ORDER BY los_min) AS rn,
           COUNT(*)     OVER (PARTITION BY month, s.patient_group) AS n
    FROM scoped s JOIN dim_target t USING (patient_group))
SELECT month, patient_group, label, target_min, n AS visits,
       AVG(los_min) / 60.0 AS mean_h,
       MIN(CASE WHEN rn * 10 >= n * 9 THEN los_min END) / 60.0 AS p90_h,
       AVG(los_min <= target_min) AS within_target
FROM ranked GROUP BY month, patient_group;

-- Where the time goes: average minutes in each stage for visits that met and missed the target.
DROP VIEW IF EXISTS rpt_stage;
CREATE VIEW rpt_stage AS
SELECT v.patient_group, t.label, v.los_min <= t.target_min AS met, COUNT(*) AS visits,
       AVG(to_triage_min) AS to_triage_min, AVG(to_doctor_min) AS to_doctor_min,
       AVG(care_min) AS care_min, AVG(bed_wait_min) AS bed_wait_min, AVG(los_min) AS los_min
FROM fct_visits v JOIN dim_target t USING (patient_group)
WHERE los_min IS NOT NULL GROUP BY v.patient_group, met;

-- Admitted patients still in the department at 8 a.m. each day.
DROP VIEW IF EXISTS rpt_boarders_8am;
CREATE VIEW rpt_boarders_8am AS
WITH RECURSIVE days(d) AS (
    SELECT MIN(arrival_date) FROM fct_visits
    UNION ALL SELECT DATE(d, '+1 day') FROM days WHERE d < (SELECT MAX(arrival_date) FROM fct_visits))
SELECT d AS day, COUNT(v.visit_id) AS boarders
FROM days LEFT JOIN fct_visits v ON v.disposition = 'ADMITTED' AND v.decided_at <= d || ' 08:00:00'
     AND (v.left_at IS NULL OR v.left_at > d || ' 08:00:00')
GROUP BY d;
