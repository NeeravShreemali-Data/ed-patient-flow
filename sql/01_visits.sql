-- One row per visit with real time stamps, then every interval in minutes.
-- Length of stay follows Ontario Health: from the earlier of registration or triage until the
-- patient leaves the department. Patients who left without being seen are excluded from it.
DROP VIEW IF EXISTS stg_visits;
CREATE VIEW stg_visits AS
SELECT visit_id, age, sex, reason, complaint_group, ctas, fast_track,
       registered_at, triaged_at, assessed_at, decided_at, left_at,
       CASE WHEN lwbs = 1 THEN 'LWBS' WHEN admit = 1 THEN 'ADMITTED' ELSE 'DISCHARGED' END AS disposition
FROM raw_visits;

DROP TABLE IF EXISTS fct_visits;
CREATE TABLE fct_visits AS
WITH timed AS (
    SELECT *, MIN(registered_at, triaged_at) AS clock_start,
           CASE WHEN disposition = 'LWBS' THEN 'LWBS'
                WHEN left_at IS NULL THEN 'STILL_IN_DEPARTMENT'
                WHEN disposition = 'ADMITTED' THEN 'ADMITTED'
                WHEN ctas <= 3 THEN 'HIGH_DISCHARGED' ELSE 'LOW_DISCHARGED' END AS patient_group
    FROM stg_visits)
SELECT visit_id, age, sex, reason, complaint_group, ctas, fast_track, disposition, patient_group,
       registered_at, triaged_at, assessed_at, decided_at, left_at,
       DATE(registered_at) AS arrival_date, CAST(STRFTIME('%H', registered_at) AS INTEGER) AS arrival_hour,
       (CAST(STRFTIME('%w', registered_at) AS INTEGER) + 6) % 7 AS arrival_dow,          -- 0 = Monday
       STRFTIME('%Y-%m', registered_at) AS arrival_month,
       ROUND((JULIANDAY(triaged_at)  - JULIANDAY(clock_start)) * 1440, 2) AS to_triage_min,
       ROUND((JULIANDAY(assessed_at) - JULIANDAY(triaged_at))  * 1440, 2) AS to_doctor_min,
       ROUND((JULIANDAY(decided_at)  - JULIANDAY(assessed_at)) * 1440, 2) AS care_min,
       ROUND((JULIANDAY(left_at)     - JULIANDAY(decided_at))  * 1440, 2) AS bed_wait_min,
       CASE WHEN patient_group IN ('LWBS', 'STILL_IN_DEPARTMENT') THEN NULL
            ELSE ROUND((JULIANDAY(left_at) - JULIANDAY(clock_start)) * 1440, 2) END AS los_min
FROM timed;
CREATE UNIQUE INDEX ux_visit ON fct_visits (visit_id);
CREATE INDEX ix_group ON fct_visits (patient_group, los_min);
