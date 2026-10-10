CANVAS = (2600, 1700)
OX, OY = 90, 20   # global offset (lets channels use negative raw coords)

def E(x, y, w, attrs, weak=False, label=None):
    return dict(x=x + OX, y=y + OY, w=w, attrs=attrs, weak=weak, label=label)

def R(cx, cy, w=110, h=54, ident=False, label=None):
    d = dict(cx=cx + OX, cy=cy + OY, w=w, h=h, ident=ident)
    if label: d['label'] = label
    return d

def P(*pts): return [(x + OX, y + OY) for x, y in pts]

ENT = {
 # row A (y 80)
 'PAYMENT': E(60, 80, 200, ['_payment_id', 'amount', 'payment_method', 'payment_time', 'payment_status', 'transaction_ref']),
 'BOOKING': E(420, 80, 200, ['_booking_id', 'pnr_code', 'booking_time', 'booking_status', 'total_price()']),
 'TICKET': E(800, 80, 240, ['~ticket_no', 'passenger_name', '>first_name', '>last_name', 'passenger_birth_date', 'passenger_type', 'price_paid', 'ticket_status'], weak=True),
 'CANCELLATION': E(1240, 80, 200, ['_cancellation_id', 'cancel_time', 'reason', 'refund_amount']),
 'DISCOUNT': E(1660, 80, 210, ['_discount_id', 'code', 'discount_type', 'discount_value', 'validity', '>valid_from', '>valid_until', 'min_purchase', 'usage_limit']),
 # row B (y 420)
 'NOTIFICATION': E(60, 420, 200, ['_notification_id', 'title', 'message', 'notification_type', 'created_at', 'is_read']),
 'FARE': E(560, 420, 200, ['~fare_class', 'price', 'baggage_allowance'], weak=True),
 'REVIEW': E(880, 350, 190, ['_review_id', 'rating', 'comment', 'review_date', 'company_reply']),
 'USER': E(1240, 400, 210, ['_user_id', 'email', 'password_hash', '{phone_number}', 'registration_date', 'account_status']),
 'POLICY_RULE': E(1660, 400, 210, ['~rule_no', 'min_hours_before', 'refund_percentage', 'cancellation_fee'], weak=True),
 # row C (y 780)
 'PRICE_ALERT': E(60, 780, 210, ['_alert_id', 'origin_city', 'destination_city', 'travel_window', '>start_date', '>end_date', 'transport_type', 'max_price', 'is_active']),
 'CUSTOMER': E(420, 780, 200, ['name', '>first_name', '>last_name', 'date_of_birth', 'age()', 'gender', 'nationality']),
 'TRIP': E(880, 780, 210, ['_trip_id', 'trip_code', 'departure_time', 'arrival_time', 'duration()', 'trip_status']),
 'CANCELLATION_POLICY': E(1220, 780, 200, ['_policy_id', 'policy_name', 'description']),
 'ADMIN': E(1580, 780, 190, ['name', '>first_name', '>last_name', 'admin_level']),
 'SEAT': E(2060, 780, 190, ['~seat_no', 'seat_class', 'seat_position'], weak=True),
 # row D (y 1110)
 'POINT_TRANSACTION': E(10, 1110, 210, ['~transaction_no', 'points', 'transaction_type', 'transaction_time'], weak=True),
 'MEMBERSHIP': E(420, 1110, 200, ['_membership_no', 'enrollment_date', 'points_balance()']),
 'LOYALTY_PROGRAM': E(420, 1440, 200, ['_program_id', 'program_name', 'points_per_try', 'point_value', 'is_active']),
 'ROUTE': E(880, 1110, 210, ['_route_id', 'route_name', 'distance_km']),
 'COMPANY': E(1260, 1110, 220, ['company_name', 'tax_number', 'address', '>street', '>city', '>country', 'website', 'approval_status']),
 'VEHICLE': E(2060, 1110, 200, ['_vehicle_id', 'model', 'manufacture_year', '{amenity}', 'capacity()']),
 # row E (y 1420)
 'LOYALTY_TIER': E(10, 1440, 210, ['~tier_name', 'min_points', 'bonus_multiplier', '{perk}'], weak=True),
 'STATION': E(880, 1420, 210, ['_station_id', 'station_name', 'station_code', 'station_type', 'location', '>city', '>country']),
 'BUS': E(1880, 1420, 170, ['plate_number', 'bus_class']),
 'TRAIN': E(2080, 1420, 160, ['train_code', 'wagon_count']),
 'AIRCRAFT': E(2270, 1420, 170, ['tail_number', 'aircraft_type']),
}
for k, v in ENT.items():
    if not v['label']: v['label'] = k.lower()

REL = {
 'pays': R(340, 140, 90),
 'contains': R(710, 140, 110, ident=True),
 'cancels': R(1140, 140, 100),
 'refund_rule': R(1550, 140, 120),
 'seated_in': R(2300, 10, 110, 44),
 'uses_discount': R(1200, 30, 140, 44),
 'about': R(320, 330, 90),
 'priced_at': R(780, 330, 110),
 'requested_by': R(1345, 310, 130),
 'makes': R(470, 650, 90),
 'receives': R(1170, 520, 110, 46),
 'waitlists': R(610, 650, 100),
 'trip_fare': R(850, 680, 100, ident=True),
 'writes': R(725, 690, 90),
 'rates': R(1000, 640, 90),
 'moderates': R(1500, 650, 120, 50),
 'policy_rule': R(1765, 600, 120, ident=True),
 'governed_by': R(1155, 830, 100, 50),
 'sets_alert': R(345, 860, 100),
 'member_of': R(520, 1010, 110),
 'records': R(320, 1160, 100, ident=True),
 'in_program': R(520, 1330, 110),
 'at_tier': R(260, 1330, 90),
 'has_tier': R(315, 1490, 100, ident=True),
 'follows': R(985, 1010, 100),
 'sets_policy': R(1320, 990, 120),
 'approves': R(1675, 1000, 110),
 'has_seat': R(2155, 990, 110, ident=True),
 'defines': R(1175, 1150, 90),
 'owns': R(1770, 1200, 90),
 'operated_with': R(1700, 1345, 140),
 'departs_from': R(790, 1330, 130),
 'arrives_at': R(985, 1330, 110),
 'stops_at': R(1200, 1340, 100),
 'runs': R(1000, 1640, 90, 50),
 'sets_alert_': None,
 'earned_from': R(-28, 640, 116),
}
REL = {k: v for k, v in REL.items() if v}

AGG = {}

ABOX = {
 'approves_attr': dict(x=1760 + OX, y=1040 + OY, w=110, lines=['approval_date']),
 'stops_attr': dict(x=1120 + OX, y=1390 + OY, w=160, lines=['stop_order', 'minutes_from_origin']),
 'moderates_attr': dict(x=1525 + OX, y=560 + OY, w=125, lines=['action', 'moderated_at']),
 'uses_attr': dict(x=1290 + OX, y=50 + OY, w=130, lines=['discount_amount']),
 'waitlists_attr': dict(x=638 + OX, y=545 + OY, w=112, lines=['joined_at', 'requested_seats', 'waitlist_status']),
}

def ed(a, b, total=False, arrow=False, pts=None, **kw):
    d = dict(a=a, b=b, total=total, arrow=arrow)
    if pts: d['pts'] = P(*pts)
    for k in ('pa', 'pb'):
        if k in kw: kw[k] = P(kw[k])[0]
    d.update(kw)
    return d

EDGES = [
 # row A chain
 ed('pays', 'PAYMENT', total=True), ed('pays', 'BOOKING', arrow=True),
 ed('contains', 'TICKET', total=True), ed('contains', 'BOOKING', arrow=True),
 ed('cancels', 'CANCELLATION', card='1..1'), ed('cancels', 'TICKET', card='0..1'),
 ed('refund_rule', 'CANCELLATION'), ed('refund_rule', 'POLICY_RULE', arrow=True, pts=[(1550, 450)], pb=(1760, 450)),
 # top channel
 ed('seated_in', 'TICKET', pts=[(960, 10)], pb=(960, 120)),
 ed('seated_in', 'SEAT', arrow=True, pts=[(2450, 10), (2450, 820)], pb=(2150, 820)),
 ed('uses_discount', 'BOOKING', pts=[(520, 30)], pb=(520, 120)),
 ed('uses_discount', 'DISCOUNT', arrow=True, pts=[(1765, 30)], pb=(1765, 120)),
 ed('uses_discount', 'uses_attr', dashed=True),
 # row A -> row B
 ed('about', 'NOTIFICATION'), ed('about', 'BOOKING', arrow=True),
 ed('priced_at', 'TICKET', total=True, pb=(860, 200)), ed('priced_at', 'FARE', arrow=True, pb=(700, 460)),
 ed('requested_by', 'CANCELLATION', total=True, pb=(1345, 140)), ed('requested_by', 'USER', arrow=True, pb=(1345, 480)),
 # customer side
 ed('makes', 'BOOKING', total=True, pb=(470, 150)), ed('makes', 'CUSTOMER', arrow=True, pb=(470, 850)),
 ed('receives', 'NOTIFICATION', total=True, pb=(200, 520)), ed('receives', 'USER', arrow=True, pb=(1300, 520)),
 ed('waitlists', 'CUSTOMER', pb=(580, 850)), ed('waitlists', 'FARE', pb=(620, 470)),
 ed('waitlists', 'waitlists_attr', dashed=True),
 ed('trip_fare', 'FARE', total=True, pb=(740, 470)), ed('trip_fare', 'TRIP', arrow=True, pb=(920, 850)),
 ed('writes', 'REVIEW', total=True, pb=(920, 440)), ed('writes', 'CUSTOMER', arrow=True, pb=(560, 850)),
 ed('rates', 'REVIEW', total=True, pb=(1000, 420)), ed('rates', 'TRIP', arrow=True, pb=(1000, 850)),
 ed('sets_alert', 'PRICE_ALERT', total=True), ed('sets_alert', 'CUSTOMER', arrow=True),
 # admin / policy
 ed('moderates', 'REVIEW', pts=[(1095, 650), (1095, 400)], pb=(1000, 400)), ed('moderates', 'ADMIN', arrow=True, pb=(1600, 850)),
 ed('moderates', 'moderates_attr', dashed=True),
 ed('policy_rule', 'POLICY_RULE', total=True, pb=(1765, 470)), ed('policy_rule', 'CANCELLATION_POLICY', arrow=True, pb=(1380, 820)),
 ed('governed_by', 'TRIP', total=True), ed('governed_by', 'CANCELLATION_POLICY', arrow=True),
 ed('sets_policy', 'CANCELLATION_POLICY', total=True, pb=(1320, 820)), ed('sets_policy', 'COMPANY', arrow=True, pb=(1320, 1160)),
 ed('approves', 'ADMIN', arrow=True, pb=(1675, 830)), ed('approves', 'COMPANY', pb=(1440, 1160)),
 ed('approves', 'approves_attr', dashed=True),
 # loyalty
 ed('member_of', 'MEMBERSHIP', total=True, pb=(520, 1150)), ed('member_of', 'CUSTOMER', arrow=True, pb=(520, 900)),
 ed('records', 'POINT_TRANSACTION', total=True, pb=(150, 1160)), ed('records', 'MEMBERSHIP', arrow=True, pb=(500, 1160)),
 ed('in_program', 'MEMBERSHIP', total=True, pb=(520, 1150)), ed('in_program', 'LOYALTY_PROGRAM', arrow=True, pb=(520, 1490)),
 ed('at_tier', 'MEMBERSHIP', total=True, pb=(450, 1180)), ed('at_tier', 'LOYALTY_TIER', arrow=True, pb=(150, 1480)),
 ed('has_tier', 'LOYALTY_TIER', total=True, pb=(150, 1490)), ed('has_tier', 'LOYALTY_PROGRAM', arrow=True, pb=(500, 1490)),
 ed('runs', 'LOYALTY_PROGRAM', total=True, pts=[(700, 1640), (700, 1500)], pb=(560, 1500)),
 ed('runs', 'COMPANY', arrow=True, pts=[(1400, 1640)], pb=(1400, 1200)),
 ed('earned_from', 'POINT_TRANSACTION', pts=[(-28, 1170)], pb=(100, 1170)),
 ed('earned_from', 'BOOKING', arrow=True, pts=[(-28, 270), (440, 270)], pb=(440, 200)),
 # network
 ed('follows', 'TRIP', total=True, pb=(985, 880)), ed('follows', 'ROUTE', arrow=True, pb=(985, 1150)),
 ed('defines', 'ROUTE', total=True), ed('defines', 'COMPANY', arrow=True),
 ed('departs_from', 'ROUTE', total=True, pb=(920, 1150)), ed('departs_from', 'STATION', arrow=True, pb=(920, 1480)),
 ed('arrives_at', 'ROUTE', total=True, pb=(985, 1150)), ed('arrives_at', 'STATION', arrow=True, pb=(985, 1480)),
 ed('stops_at', 'ROUTE', pb=(1050, 1150)), ed('stops_at', 'STATION', pb=(1050, 1480)),
 ed('stops_at', 'stops_attr', dashed=True),
 # fleet
 ed('owns', 'COMPANY', pb=(1400, 1200)), ed('owns', 'VEHICLE', arrow=True, pb=(2100, 1200)),
 ed('has_seat', 'SEAT', total=True, pb=(2155, 820)), ed('has_seat', 'VEHICLE', arrow=True, pb=(2155, 1150)),
 ed('operated_with', 'TRIP', total=True, pts=[(1700, 1298), (1130, 1298), (1130, 900)], pb=(1060, 900)),
 ed('operated_with', 'VEHICLE', arrow=True, pts=[(2080, 1345)], pb=(2080, 1200)),
]

ISA = [
 dict(super='USER', bar=740 + OY, subs=['CUSTOMER', 'CANCELLATION_POLICY', 'ADMIN', 'COMPANY'][0:1] + ['ADMIN', 'COMPANY'], total=True,
      kx={'COMPANY': 1450 + OX}, total_dx=40),
 dict(super='VEHICLE', bar=1380 + OY, subs=['BUS', 'TRAIN', 'AIRCRAFT'], total=True, total_dx=40),
]
NOTES = []
EXTRA = {'LOYALTY_PROGRAM', 'LOYALTY_TIER', 'POINT_TRANSACTION', 'MEMBERSHIP', 'PRICE_ALERT'}
EXTRA_REL = {'member_of', 'in_program', 'at_tier', 'records', 'has_tier', 'runs', 'earned_from', 'waitlists', 'sets_alert'}
for k in EXTRA: ENT[k]['extra'] = True
for k in EXTRA_REL: REL[k]['extra'] = True
LEGEND = dict(x=1880 + OX, y=1560 + OY)

