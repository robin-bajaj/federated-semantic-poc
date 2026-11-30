
SELECT
    "posID"::text AS position_id,
    "rptDate"::date AS report_date,
    pnl::numeric AS profit_loss,
    "instrumentID"::integer AS instrument_code,
    mtm::numeric AS mtm,
    cash::numeric AS cash
FROM {{ ref('team_a_positions') }}