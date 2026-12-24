-- Results by hour of arrival, and monthly counts of patients who left without being seen.
DROP VIEW IF EXISTS rpt_hour;
CREATE VIEW rpt_hour AS
SELECT arrival_hour, v.patient_group, COUNT(*) AS visits, AVG(los_min <= target_min) AS within_target,
       AVG(to_doctor_min) AS to_doctor_min
FROM fct_visits v JOIN dim_target t USING (patient_group)
WHERE los_min IS NOT NULL GROUP BY arrival_hour, v.patient_group;

DROP VIEW IF EXISTS rpt_month;
CREATE VIEW rpt_month AS
SELECT m.*, b.boarders_8am FROM (
    SELECT arrival_month AS month, COUNT(*) AS arrivals, AVG(patient_group = 'LWBS') AS lwbs_rate,
           AVG(to_doctor_min) / 60.0 AS to_doctor_h
    FROM fct_visits GROUP BY arrival_month) m
JOIN (SELECT STRFTIME('%Y-%m', day) AS month, AVG(boarders) AS boarders_8am
      FROM rpt_boarders_8am GROUP BY 1) b USING (month);

-- The same results by day of the week (0 = Monday) and by triage level.
DROP VIEW IF EXISTS rpt_weekday;
CREATE VIEW rpt_weekday AS
SELECT arrival_dow, v.patient_group, COUNT(*) AS visits, AVG(los_min <= target_min) AS within_target,
       AVG(to_doctor_min) AS to_doctor_min
FROM fct_visits v JOIN dim_target t USING (patient_group)
WHERE los_min IS NOT NULL GROUP BY arrival_dow, v.patient_group;

DROP VIEW IF EXISTS rpt_ctas;
CREATE VIEW rpt_ctas AS
SELECT ctas, v.patient_group, COUNT(*) AS visits, AVG(los_min <= target_min) AS within_target,
       AVG(to_doctor_min) AS to_doctor_min
FROM fct_visits v JOIN dim_target t USING (patient_group)
WHERE los_min IS NOT NULL GROUP BY ctas, v.patient_group;
