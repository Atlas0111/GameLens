WITH flows AS (
 SELECT universe_id,currency_id,sum(greatest(signed_amount,0)) AS credits,
        sum(greatest(-signed_amount,0)) AS debits,sum(signed_amount) AS net
 FROM fact_currency_transaction GROUP BY 1,2
), balances AS (
 SELECT universe_id,asset_id,sum(credits) AS credits,sum(debits) AS debits,
        sum(signed_net) AS net,sum(closing_balance) FILTER(WHERE date_key=?::DATE) AS balance,
        count(*) FILTER(WHERE closing_balance<0) AS negative_rows
 FROM mart_economy_daily WHERE asset_type='currency' GROUP BY 1,2
)
SELECT b.universe_id,b.asset_id,b.credits,b.debits,b.net,b.balance,b.negative_rows,
       coalesce(f.credits,0),coalesce(f.debits,0),coalesce(f.net,0)
FROM balances b LEFT JOIN flows f ON b.universe_id=f.universe_id AND b.asset_id=f.currency_id
ORDER BY 1,2;
