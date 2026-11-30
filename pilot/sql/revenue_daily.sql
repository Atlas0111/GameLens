WITH ledger AS (
 SELECT day, gross_minor AS gross, 0 AS refunds, tax_minor AS tax, fee_minor AS fees FROM purchases
 UNION ALL
 SELECT day, 0, refund_minor, -tax_reversal_minor, fee_adjustment_minor-fee_reversal_minor FROM adjustments
)
SELECT day, SUM(gross) AS gross_bookings_minor, SUM(refunds) AS refunds_minor, SUM(tax) AS tax_net_minor, SUM(fees) AS platform_fees_net_minor, SUM(gross-refunds-tax-fees) AS net_receipts_minor FROM ledger GROUP BY day
