select universe_id,date_key,region_id,platform_id,sum(gross_minor) gross_bookings_minor,
sum(refund_minor) refunds_minor,sum(tax_net_minor) tax_net_minor,sum(fee_net_minor) platform_fees_net_minor,sum(net_receipts_minor) net_receipts_minor
from {{ ref('fact_payment_posting') }} where date_key<=date '2024-02-21' group by 1,2,3,4
