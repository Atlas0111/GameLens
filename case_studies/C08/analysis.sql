WITH postings AS (
 SELECT universe_id,date_key,sum(net_minor) AS net,sum(gross_minor) AS gross,
 sum(refund_minor) AS refunds,sum(tax_minor) AS tax,sum(fee_minor) AS fee
 FROM payment_postings GROUP BY 1,2
)
SELECT k.universe_id,k.date_key,k.dau,k.net_receipts_minor,
 coalesce(p.net,0),coalesce(p.gross,0),coalesce(p.refunds,0),coalesce(p.tax,0),coalesce(p.fee,0)
FROM mart_executive_kpi k LEFT JOIN postings p USING(universe_id,date_key)
ORDER BY 1,2;
