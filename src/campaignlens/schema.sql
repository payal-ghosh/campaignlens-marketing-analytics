-- Tables hold one validated snapshot. Views carry every business definition.
CREATE TABLE IF NOT EXISTS campaigns (
    campaign_id VARCHAR, name VARCHAR, channel VARCHAR, objective VARCHAR, start_date DATE, end_date DATE);
CREATE TABLE IF NOT EXISTS performance (
    day DATE, campaign_id VARCHAR, segment VARCHAR, impressions BIGINT, clicks BIGINT, conversions BIGINT,
    spend_inr DECIMAL(18, 2), revenue_inr DECIMAL(18, 2));
CREATE TABLE IF NOT EXISTS snapshot (
    snapshot_id VARCHAR, loaded_at VARCHAR, first_day DATE, last_day DATE, row_count BIGINT,
    campaigns_sha256 VARCHAR, performance_sha256 VARCHAR);

-- A zero denominator gives NULL, shown as "Unavailable". A zero numerator stays 0.
CREATE OR REPLACE MACRO ratio(top, bottom) AS top / NULLIF(bottom, 0);

CREATE OR REPLACE VIEW performance_detail AS
SELECT p.day, c.channel, p.campaign_id, c.name, p.segment,
       p.impressions, p.clicks, p.conversions, p.spend_inr, p.revenue_inr
FROM performance p JOIN campaigns c USING (campaign_id);

-- Every active day should have a row for each segment the campaign uses.
CREATE OR REPLACE VIEW missing_days AS
WITH expected AS (
    SELECT c.campaign_id, c.channel, s.segment, CAST(d.day AS DATE) AS day
    FROM campaigns c
    JOIN (SELECT DISTINCT campaign_id, segment FROM performance) s USING (campaign_id)
    CROSS JOIN snapshot
    CROSS JOIN LATERAL (SELECT unnest(generate_series(
        greatest(c.start_date, first_day), least(c.end_date, last_day), INTERVAL 1 DAY)) AS day) d)
SELECT e.* FROM expected e ANTI JOIN performance p USING (campaign_id, segment, day);

-- Spend above twice the mean of the seven complete active days before it.
CREATE OR REPLACE VIEW spend_anomalies AS
WITH daily AS (
    SELECT day, channel, campaign_id, name, sum(spend_inr) AS spend_inr
    FROM performance_detail p
    WHERE NOT EXISTS (SELECT 1 FROM missing_days m WHERE m.campaign_id = p.campaign_id AND m.day = p.day)
    GROUP BY ALL),
windowed AS (
    SELECT *, sum(spend_inr) OVER before AS week_total, count(*) OVER before AS week_days
    FROM daily
    WINDOW before AS (PARTITION BY campaign_id ORDER BY day ROWS BETWEEN 7 PRECEDING AND 1 PRECEDING))
SELECT day, channel, campaign_id, name, spend_inr, CAST(week_total * 2 / 7 AS DECIMAL(18, 2)) AS threshold_inr
FROM windowed
WHERE week_days = 7 AND week_total > 0 AND spend_inr * 7 > week_total * 2;
