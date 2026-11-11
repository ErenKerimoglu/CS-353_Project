import re, json, datetime, sys, psycopg
SQL = open('/tmp/claude-0/design/sql/queries.sql').read()
blocks = {}
order = []
for part in re.split(r'^-- @', SQL, flags=re.M)[1:]:
    name, body = part.split('\n', 1)
    name = name.strip()
    m = re.search(r'^-- params: (.*)$', body, re.M)
    params = json.loads(m.group(1)) if m else {}
    code = '\n'.join(l for l in body.split('\n') if not l.strip().startswith('--'))
    code = re.sub(r'--.*$', '', code, flags=re.M)
    blocks[name] = (params, code)
    order.append(name)

RUN = ['login','login_display_name','email_taken','register_customer','register_company','pending_companies',
       'approve_company','create_admin','search_trips','trip_header','trip_schedule','trip_fares','seat_map',
       'search_round_trip','search_two_leg','check_discount','create_booking','fill_trip','full_booking_rejected',
       'double_seat_rejected','join_waitlist','waitlist_position','my_reservations','reservation_tickets',
       'company_create_program','list_programs','enroll','earn_points','loyalty_dashboard','tier_perks','point_history',
       'redeem_points','loyalty_dashboard','program_report','refund_preview','cancel_booking','reservation_tickets',
       'waitlist_offers','accept_offer','expire_offers','company_cancels_trip','report_popular_routes',
       'suspend_account','reactivate_account']
assert set(order) <= set(RUN) | set(), set(order) - set(RUN)
conn = psycopg.connect("host=/var/tmp/pgtest port=5544 user=postgres dbname=mttbms", autocommit=True)
ctx = {}
def conv(code):
    code = code.replace('%', '%%')
    return re.sub(r'(?<![:\w]):([a-z_][a-z0-9_]*)', r'%(\1)s', code)
fails = 0
for name in RUN:
    params, code = blocks[name]
    p = dict(ctx); 
    for k, v in params.items():
        if isinstance(v, str) and re.fullmatch(r"\+\d{1,3}", v):
            v = (datetime.date.today() + datetime.timedelta(days=int(v))).isoformat()
        p[k] = v
    expect = p.pop('expect_error', None)
    stmts = [s.strip() for s in re.split(r';\s*\n', code + '\n') if s.strip()]
    out = None
    try:
        with conn.cursor() as cur:
            for st in stmts:
                cur.execute(conv(st), p)
                if cur.description:
                    rows = cur.fetchall(); cols = [d.name for d in cur.description]
                    out = (cols, rows)
                    if len(rows) == 1 and any(c.endswith(('_id', '_no')) for c in cols):
                        for c, v in zip(cols, rows[0]):
                            if c in ('user_id','booking_id','program_id','entry_id','membership_no'): ctx[c] = v; p[c] = v
        if expect:
            print(f'FAIL {name}: expected error {expect}'); fails += 1
        else:
            print(f'ok   {name}', '' if not out else f'-> {len(out[1])} rows')
            if out and '-v' in sys.argv:
                print('     ', out[0]); [print('     ', r) for r in out[1][:6]]
    except Exception as e:
        try: conn.execute('ROLLBACK')
        except Exception: pass
        if expect and expect in str(e):
            print(f'ok   {name} (rejected as expected: {str(e).splitlines()[0][:80]})')
        else:
            print(f'FAIL {name}: {e}'); fails += 1
print('FAILS', fails)
