from collections import Counter
import json
from src.config import DATA_DIR, INPUT_DIR
from src.data_repository import DataRepository
from src.coordinator import Coordinator
from src.tracing import TraceLogger
from src.schemas import InputCase
from src.agents.payment_agent import PaymentAgent

repo = DataRepository(DATA_DIR)
coord = Coordinator(repo, TraceLogger('trace_tmp.jsonl', reset=True), llm=None)
outs=[]
for path in sorted(INPUT_DIR.glob("EC_*.json")):
    with path.open('r', encoding='utf-8') as h:
        case=InputCase.from_dict(json.load(h))
    out=coord.process(case)
    # gather related facts for diagnosis
    order = repo.get_order(case.claimed_order_id)
    payments = sorted(repo.get_order_payments(case.claimed_order_id), key=lambda r: int(r['payment_sequential']))
    items = sorted(repo.get_order_items(case.claimed_order_id), key=lambda r: int(r['order_item_id']))
    payment_total = sum((float(row['payment_value']) for row in payments), 0.0)
    expected_total = sum((float(row['price']) + float(row['freight_value']) for row in items), 0.0)
    pay_agent = PaymentAgent(repo)
    pay = pay_agent.analyze(case.claimed_order_id, float(sum((float(row['price']) for row in items), 0.0)), float(sum((float(row['freight_value']) for row in items), 0.0)))
    delivered = order.get('order_delivered_customer_date')
    estimated = order.get('order_estimated_delivery_date')
    carrier = order.get('order_delivered_carrier_date')
    print(path.name,
          out['assessment']['primary_issue'],
          f"status={order.get('order_status')}",
          f"payments={len(payments)} total={payment_total:.2f}",
          f"expected={expected_total:.2f}",
          f"reconciled={pay.is_reconciled} rows={pay.payment_row_count}",
          f"delivered={delivered}",
          f"estimated={estimated}",
          f"carrier={carrier}")
    outs.append(out)

print('COUNTS:', Counter(o['assessment']['primary_issue'] for o in outs))
