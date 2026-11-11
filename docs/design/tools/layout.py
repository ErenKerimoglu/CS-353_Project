CANVAS = (2960, 1900)
OX, OY = 500, 40   # global offset (lets channels use negative raw coords)

def E(x, y, w, attrs, weak=False, label=None):
    return dict(x=x + OX, y=y + OY, w=w, attrs=attrs, weak=weak, label=label)

def R(cx, cy, w=110, h=54, ident=False, label=None):
    d = dict(cx=cx + OX, cy=cy + OY, w=w, h=h, ident=ident)
    if label: d['label'] = label
    return d

def P(*pts): return [(x + OX, y + OY) for x, y in pts]

ENT = {
 # row A (y 120)
 'BOOKING': E(420, 120, 200, ['_booking_id', 'pnr_code', 'booking_time', 'booking_status', '!trip_type', 'total_price()']),
 'TICKET': E(800, 120, 240, ['~ticket_no', '!segment_no', 'passenger_name', '>first_name', '>last_name', 'passenger_birth_date', 'passenger_type', 'price_paid', 'ticket_status'], weak=True),
 'CANCELLATION': E(1240, 120, 200, ['_cancellation_id', 'cancel_time', 'reason', 'refund_amount']),
 'PAYMENT': E(1660, 120, 210, ['_payment_id', 'amount', 'payment_type', 'payment_method', 'payment_time', 'payment_status', 'transaction_ref']),
 'DISCOUNT': E(2050, 120, 210, ['_discount_id', 'code', 'discount_type', 'discount_value', 'validity', '>valid_from', '>valid_until', 'min_purchase', 'usage_limit']),
 # row B (y ~420)
 'NOTIFICATION': E(-95, 440, 220, ['_notification_id', 'title', 'message', 'created_at', 'is_read']),
 'FARE': E(560, 400, 200, ['~fare_class', 'price', 'baggage_allowance'], weak=True),
 'REVIEW': E(880, 350, 190, ['_review_id', 'rating', 'comment', 'review_date']),
 'USER': E(1240, 420, 210, ['_user_id', 'email', 'password_hash', '{phone_number}', 'registration_date', 'account_status']),
 'POLICY_RULE': E(1660, 420, 210, ['~rule_no', 'min_hours_before', 'refund_percentage', 'cancellation_fee'], weak=True),
 # notification subclasses (y 650)
 'CANCELLATION_NOTIFICATION': E(-330, 650, 165, [], label='cancellation_notification'),
 'ALERT_NOTIFICATION': E(-155, 650, 165, ['matched_price'], label='alert_notification'),
 'WAITLIST_NOTIFICATION': E(20, 650, 165, ['response_deadline'], label='waitlist_notification'),
 'BOOKING_NOTIFICATION': E(195, 650, 165, ['event_type'], label='booking_notification'),
 'TRIP_CANCELLATION': E(1120, 660, 200, ['_trip_cancel_id', 'cancel_time', 'reason']),
 'WAITLIST_ENTRY': E(560, 650, 180, ['_entry_id', 'joined_at', 'requested_seats', 'entry_status']),
 # row C (y 970)
 'PRICE_ALERT': E(-180, 970, 210, ['_alert_id', 'origin_city', 'destination_city', 'travel_window', '>start_date', '>end_date', 'transport_type', 'max_price', 'is_active']),
 'CUSTOMER': E(420, 970, 200, ['name', '>first_name', '>last_name', 'date_of_birth', 'age()', 'gender', 'nationality']),
 'TRIP': E(880, 970, 210, ['_trip_id', 'trip_code', 'departure_time', 'arrival_time', 'duration()', 'trip_status']),
 'CANCELLATION_POLICY': E(1220, 970, 200, ['_policy_id', 'policy_name', 'description']),
 'ADMIN': E(1580, 970, 190, ['name', '>first_name', '>last_name', 'admin_level']),
 'SEAT': E(2060, 970, 190, ['~seat_no', 'seat_class', 'seat_position'], weak=True),
 # row D (y 1300)
 'POINT_TRANSACTION': E(10, 1300, 210, ['~transaction_no', 'points', 'transaction_type', 'transaction_time'], weak=True),
 'MEMBERSHIP': E(420, 1300, 200, ['_membership_no', 'enrollment_date', 'points_balance()']),
 'ROUTE': E(880, 1300, 210, ['_route_id', 'route_name', 'distance_km']),
 'COMPANY': E(1260, 1300, 220, ['company_name', 'tax_number', 'address', '>street', '>city', '>country', 'website', 'approval_status']),
 'VEHICLE': E(2060, 1300, 200, ['_vehicle_id', 'model', 'manufacture_year', '{amenity}', 'capacity()']),
 # row E (y 1630)
 'LOYALTY_TIER': E(10, 1630, 210, ['~tier_name', 'min_points', 'bonus_multiplier', '{perk}'], weak=True),
 'LOYALTY_PROGRAM': E(420, 1630, 200, ['_program_id', 'program_name', 'points_per_try', 'point_value', 'is_active']),
 'STATION': E(880, 1610, 210, ['_station_id', 'station_name', 'station_code', 'station_type', 'location', '>city', '>country']),
 'BUS': E(1880, 1610, 170, ['plate_number', 'bus_class']),
 'TRAIN': E(2080, 1610, 160, ['train_code', 'wagon_count']),
 'AIRCRAFT': E(2270, 1610, 170, ['tail_number', 'aircraft_type']),
}
for k, v in ENT.items():
    if not v['label']: v['label'] = k.lower()

REL = {
 # row A chain
 'contains': R(710, 180, 110, ident=True),
 'cancels': R(1140, 180, 100),
 'refunded_with': R(1550, 170, 120),
 'refund_rule': R(1540, 360, 120),
 # top channels
 'uses_discount': R(1850, 22, 140, 40),
 'pays': R(1150, 50, 80, 40),
 'seated_in': R(2300, 80, 110, 40),
 # rows A-B
 'priced_at': R(780, 345, 110),
 'requested_by': R(1345, 350, 130),
 'policy_rule': R(1765, 790, 120, ident=True),
 'receives': R(850, 540, 100, 46),
 'issued_by': R(1280, 606, 100, 44),
 'cancels_trip': R(1180, 860, 120, 50),
 'caused_by': R(1170, 450, 100, 46),
 'on_booking': R(405, 380, 100, 50),
 'on_cancellation': R(0, 310, 140, 46),
 'on_alert': R(-72, 840, 90, 50),
 'on_entry': R(300, 800, 90, 46),
 'waits_for': R(650, 600, 100, 44),
 'joins': R(700, 870, 80, 50),
 'writes': R(820, 870, 90),
 'trip_fare': R(930, 830, 100, ident=True),
 'rates': R(1040, 760, 90),
 'makes': R(470, 870, 90),
 'moderates': R(1500, 800, 120, 50),
 'offers': R(1930, 700, 90, 50),
 # row C
 'sets_alert': R(240, 1040, 100),
 'governed_by': R(1155, 1020, 100, 50),
 # row D
 'member_of': R(520, 1200, 110),
 'records': R(320, 1350, 100, ident=True),
 'in_program': R(520, 1520, 110),
 'at_tier': R(260, 1520, 90),
 'has_tier': R(315, 1680, 100, ident=True),
 'follows': R(985, 1200, 100),
 'sets_policy': R(1320, 1180, 120),
 'approves': R(1675, 1190, 110),
 'has_seat': R(2155, 1180, 110, ident=True),
 'defines': R(1175, 1340, 90),
 'owns': R(1770, 1390, 90),
 'operated_with': R(1700, 1535, 140),
 'departs_from': R(790, 1520, 130),
 'arrives_at': R(985, 1520, 110),
 'stops_at': R(1200, 1530, 100),
 'runs': R(1000, 1830, 90, 50),
 'earned_from': R(-420, 1100, 116),
}

AGG = {}

ABOX = {
 'approves_attr': dict(x=1760 + OX, y=1230 + OY, w=110, lines=['approval_date']),
 'stops_attr': dict(x=1120 + OX, y=1580 + OY, w=160, lines=['stop_order', 'minutes_from_origin']),
 'moderates_attr': dict(x=1530 + OX, y=690 + OY, w=125, lines=['action', 'moderated_at']),
 'uses_attr': dict(x=1940 + OX, y=-14 + OY, w=130, lines=['discount_amount']),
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
 ed('contains', 'TICKET', total=True), ed('contains', 'BOOKING', arrow=True),
 ed('cancels', 'CANCELLATION', card='1..1'), ed('cancels', 'TICKET', card='0..1'),
 ed('refunded_with', 'CANCELLATION', arrow=True), ed('refunded_with', 'PAYMENT', arrow=True),
 ed('refund_rule', 'CANCELLATION', pb=(1400, 200)), ed('refund_rule', 'POLICY_RULE', arrow=True, pb=(1700, 470)),
 # top channels
 ed('pays', 'BOOKING', arrow=True, pts=[(470, 50)], pb=(470, 160)),
 ed('pays', 'PAYMENT', total=True, pts=[(1765, 50)], pb=(1765, 160)),
 ed('uses_discount', 'BOOKING', pts=[(530, 22)], pb=(530, 160)),
 ed('uses_discount', 'DISCOUNT', arrow=True, pts=[(2155, 22)], pb=(2155, 160)),
 ed('uses_discount', 'uses_attr', dashed=True),
 ed('seated_in', 'TICKET', pts=[(960, 80)], pb=(960, 160)),
 ed('seated_in', 'SEAT', arrow=True, pts=[(2450, 80), (2450, 1010)], pb=(2150, 1010)),
 # rows A-B
 ed('priced_at', 'TICKET', total=True, pb=(860, 240)), ed('priced_at', 'FARE', arrow=True, pb=(700, 440)),
 ed('issued_by', 'TRIP_CANCELLATION', total=True, pb=(1280, 700)), ed('issued_by', 'USER', arrow=True, pb=(1280, 500)),
 ed('cancels_trip', 'TRIP_CANCELLATION', card='1..1', pb=(1180, 700)), ed('cancels_trip', 'TRIP', card='0..1', pb=(1060, 1030)),
 ed('caused_by', 'CANCELLATION', pts=[(1170, 280), (1255, 280)], pb=(1255, 170)), ed('caused_by', 'TRIP_CANCELLATION', arrow=True, pb=(1170, 700)),
 ed('requested_by', 'CANCELLATION', total=True, pb=(1345, 180)), ed('requested_by', 'USER', arrow=True, pb=(1345, 500)),
 ed('receives', 'NOTIFICATION', total=True, pb=(0, 540)), ed('receives', 'USER', arrow=True, pb=(1300, 540)),
 # notification subclasses
 ed('on_booking', 'BOOKING_NOTIFICATION', total=True, pts=[(405, 676)], pb=(280, 676)),
 ed('on_booking', 'BOOKING', arrow=True, pts=[(405, 200)], pb=(500, 200)),
 ed('on_cancellation', 'CANCELLATION_NOTIFICATION', total=True, pts=[(-375, 310), (-375, 670)], pb=(-250, 670)),
 ed('on_cancellation', 'CANCELLATION', arrow=True, pts=[(1300, 310)], pb=(1300, 170)),
 ed('on_alert', 'ALERT_NOTIFICATION', total=True, pb=(-72, 680)), ed('on_alert', 'PRICE_ALERT', arrow=True, pb=(-72, 1040)),
 ed('on_entry', 'WAITLIST_NOTIFICATION', total=True, pts=[(102, 800)], pb=(102, 690)),
 ed('on_entry', 'WAITLIST_ENTRY', arrow=True, pts=[(600, 800)], pb=(600, 700)),
 # waitlist
 ed('waits_for', 'WAITLIST_ENTRY', total=True, pb=(650, 700)), ed('waits_for', 'FARE', arrow=True, pb=(650, 440)),
 ed('joins', 'WAITLIST_ENTRY', total=True, pb=(700, 700)), ed('joins', 'CUSTOMER', arrow=True, pb=(600, 1040)),
 # customer side
 ed('makes', 'BOOKING', total=True, pb=(470, 180)), ed('makes', 'CUSTOMER', arrow=True, pb=(470, 1040)),
 ed('writes', 'REVIEW', total=True, pb=(920, 420)), ed('writes', 'CUSTOMER', arrow=True, pb=(560, 1040)),
 ed('rates', 'REVIEW', total=True, pb=(1040, 420)), ed('rates', 'TRIP', arrow=True, pb=(1040, 1040)),
 ed('trip_fare', 'FARE', total=True, pb=(740, 440)), ed('trip_fare', 'TRIP', arrow=True, pb=(960, 1040)),
 ed('sets_alert', 'PRICE_ALERT', total=True, pb=(0, 1040)), ed('sets_alert', 'CUSTOMER', arrow=True, pb=(500, 1040)),
 # admin / policy
 ed('moderates', 'REVIEW', pts=[(1095, 800), (1095, 400)], pb=(1000, 400)), ed('moderates', 'ADMIN', arrow=True, pb=(1600, 1040)),
 ed('moderates', 'moderates_attr', dashed=True),
 ed('policy_rule', 'POLICY_RULE', total=True, pb=(1765, 470)), ed('policy_rule', 'CANCELLATION_POLICY', arrow=True, pb=(1380, 1010)),
 ed('governed_by', 'TRIP', total=True), ed('governed_by', 'CANCELLATION_POLICY', arrow=True),
 ed('sets_policy', 'CANCELLATION_POLICY', total=True, pb=(1320, 1010)), ed('sets_policy', 'COMPANY', arrow=True, pb=(1320, 1350)),
 ed('approves', 'ADMIN', arrow=True, pb=(1675, 1020)), ed('approves', 'COMPANY', pb=(1440, 1350)),
 ed('approves', 'approves_attr', dashed=True),
 ed('offers', 'DISCOUNT', total=True, pts=[(1930, 340)], pb=(2100, 250)),
 ed('offers', 'COMPANY', arrow=True, pts=[(1930, 1440)], pb=(1400, 1440)),
 # loyalty
 ed('member_of', 'MEMBERSHIP', total=True, pb=(520, 1340)), ed('member_of', 'CUSTOMER', arrow=True, pb=(520, 1040)),
 ed('records', 'POINT_TRANSACTION', total=True, pb=(150, 1350)), ed('records', 'MEMBERSHIP', arrow=True, pb=(500, 1350)),
 ed('in_program', 'MEMBERSHIP', total=True, pb=(520, 1340)), ed('in_program', 'LOYALTY_PROGRAM', arrow=True, pb=(520, 1680)),
 ed('at_tier', 'MEMBERSHIP', total=True, pb=(450, 1370)), ed('at_tier', 'LOYALTY_TIER', arrow=True, pb=(150, 1670)),
 ed('has_tier', 'LOYALTY_TIER', total=True, pb=(150, 1680)), ed('has_tier', 'LOYALTY_PROGRAM', arrow=True, pb=(500, 1680)),
 ed('runs', 'LOYALTY_PROGRAM', total=True, pts=[(700, 1830), (700, 1690)], pb=(560, 1690)),
 ed('runs', 'COMPANY', arrow=True, pts=[(1400, 1830)], pb=(1400, 1400)),
 ed('earned_from', 'POINT_TRANSACTION', pts=[(-420, 1350)], pb=(100, 1350)),
 ed('earned_from', 'BOOKING', arrow=True, pts=[(-420, 150)], pb=(500, 150)),
 # network
 ed('follows', 'TRIP', total=True, pb=(985, 1060)), ed('follows', 'ROUTE', arrow=True, pb=(985, 1340)),
 ed('defines', 'ROUTE', total=True), ed('defines', 'COMPANY', arrow=True),
 ed('departs_from', 'ROUTE', total=True, pb=(920, 1340)), ed('departs_from', 'STATION', arrow=True, pb=(920, 1670)),
 ed('arrives_at', 'ROUTE', total=True, pb=(985, 1340)), ed('arrives_at', 'STATION', arrow=True, pb=(985, 1670)),
 ed('stops_at', 'ROUTE', pb=(1050, 1340)), ed('stops_at', 'STATION', pb=(1050, 1670)),
 ed('stops_at', 'stops_attr', dashed=True),
 # fleet
 ed('owns', 'COMPANY', pb=(1400, 1390)), ed('owns', 'VEHICLE', arrow=True, pb=(2100, 1390)),
 ed('has_seat', 'SEAT', total=True, pb=(2155, 1010)), ed('has_seat', 'VEHICLE', arrow=True, pb=(2155, 1340)),
 ed('operated_with', 'TRIP', total=True, pts=[(1700, 1488), (1130, 1488), (1130, 1090)], pb=(1060, 1090)),
 ed('operated_with', 'VEHICLE', arrow=True, pts=[(2080, 1535)], pb=(2080, 1380)),
]

ISA = [
 dict(super='USER', bar=930 + OY, subs=['CUSTOMER', 'ADMIN', 'COMPANY'], total=True, kx={'COMPANY': 1450 + OX}, total_dx=40),
 dict(super='VEHICLE', bar=1570 + OY, subs=['BUS', 'TRAIN', 'AIRCRAFT'], total=True, total_dx=40),
 dict(super='NOTIFICATION', bar=620 + OY, subs=['CANCELLATION_NOTIFICATION', 'ALERT_NOTIFICATION', 'WAITLIST_NOTIFICATION', 'BOOKING_NOTIFICATION'], total=True, total_dx=40),
]
NOTES = []
EXTRA = {'LOYALTY_PROGRAM', 'LOYALTY_TIER', 'POINT_TRANSACTION', 'MEMBERSHIP', 'PRICE_ALERT', 'WAITLIST_ENTRY', 'ALERT_NOTIFICATION', 'WAITLIST_NOTIFICATION'}
EXTRA_REL = {'member_of', 'in_program', 'at_tier', 'records', 'has_tier', 'runs', 'earned_from', 'sets_alert', 'joins', 'waits_for', 'on_alert', 'on_entry'}
for k in EXTRA: ENT[k]['extra'] = True
for k in EXTRA_REL: REL[k]['extra'] = True
CHANGED_NOTE = True
LEGEND = dict(x=1880 + OX, y=1730 + OY)
