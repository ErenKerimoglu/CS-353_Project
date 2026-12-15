"""Part C – unit tests of the pure booking rules (no database)."""
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from app.errors import ApiError
from app.services.c_booking_rules import (
    PNR_ALPHABET, assign_seats, check_itinerary, distribute_discount, luhn_ok, new_pnr,
    parse_booking_request, ticket_no, validate_card,
)

GOOD_CARD = {"card_holder": "Jane Doe", "card_number": "4111 1111 1111 1111", "expiry": "12/40", "cvc": "123"}


def body(**over):
    b = {
        "trip_type": "round_trip",
        "segments": [{"segment_no": 2, "trip_id": 2, "fare_class": "economy"},
                     {"segment_no": 1, "trip_id": 1, "fare_class": "economy"}],
        "passengers": [
            {"first_name": " Jane ", "last_name": "Doe", "birth_date": "1998-03-14", "passenger_type": "adult",
             "seats": {"1": "2a", "2": "2A"}},
            {"first_name": "Ali", "last_name": "Doe", "birth_date": "2015-06-01", "passenger_type": "child",
             "seats": {"1": None}},
        ],
        "discount_code": " student10 ",
        "payment": {"method": "credit_card", **GOOD_CARD, "redeem": {"membership_no": 1, "points": 500}},
    }
    b.update(over)
    return b


def code_of(exc_info):
    return exc_info.value.status, exc_info.value.code


# ------------------------------------------------------------------ parsing --

def test_parse_normalises_a_valid_body():
    req = parse_booking_request(body())
    assert req.trip_type == "round_trip"
    assert [s.segment_no for s in req.segments] == [1, 2] and req.trip_ids == [1, 2]
    jane, ali = req.passengers
    assert jane.first_name == "Jane" and jane.seats == {1: "2A", 2: "2A"}
    assert ali.seats == {1: None, 2: None} and ali.birth_date == date(2015, 6, 1)
    assert req.discount_code == "STUDENT10"
    assert req.payment.redeem.points == 500 and req.payment.card is not None
    assert req.waitlist_entry_id is None


def test_quote_parsing_ignores_payment():
    req = parse_booking_request(body(payment=None), require_payment=False)
    assert req.payment is None


@pytest.mark.parametrize("over", [
    {"trip_type": "multi_city"},
    {"trip_type": "one_way"},                                                    # 2 segments for one_way
    {"segments": [{"segment_no": 1, "trip_id": 1, "fare_class": "economy"}]},     # 1 segment for round_trip
    {"segments": [{"segment_no": 1, "trip_id": 1, "fare_class": "economy"},
                  {"segment_no": 3, "trip_id": 2, "fare_class": "economy"}]},
    {"segments": [{"segment_no": 1, "trip_id": 1, "fare_class": "premium"},
                  {"segment_no": 2, "trip_id": 2, "fare_class": "economy"}]},
    {"segments": [{"segment_no": 1, "trip_id": "x", "fare_class": "economy"},
                  {"segment_no": 2, "trip_id": 2, "fare_class": "economy"}]},
    {"passengers": []},
    {"passengers": [{"first_name": "A", "last_name": "B", "birth_date": "1990-01-01"}] * 10},
    {"passengers": [{"first_name": "", "last_name": "B", "birth_date": "1990-01-01"}]},
    {"passengers": [{"first_name": "A" * 61, "last_name": "B", "birth_date": "1990-01-01"}]},
    {"passengers": [{"first_name": "A", "last_name": "B", "birth_date": "2999-01-01"}]},
    {"passengers": [{"first_name": "A", "last_name": "B", "birth_date": "14.03.1998"}]},
    {"passengers": [{"first_name": "A", "last_name": "B", "birth_date": "1990-01-01", "passenger_type": "infant"}]},
    {"passengers": [{"first_name": "A", "last_name": "B", "birth_date": "1990-01-01", "seats": {"3": "1A"}}]},
    {"passengers": [{"first_name": "A", "last_name": "B", "birth_date": "1990-01-01", "seats": {"1": "1A"}},
                    {"first_name": "C", "last_name": "D", "birth_date": "1990-01-01", "seats": {"1": "1a"}}]},
    {"payment": None},
    {"payment": {"method": "cash", **GOOD_CARD}},
    {"payment": {**GOOD_CARD, "redeem": {"membership_no": "x", "points": 10}}},
    {"waitlist_entry_id": "abc"},
])
def test_parse_rejects_invalid_bodies(over):
    with pytest.raises(ApiError) as e:
        parse_booking_request(body(**over))
    assert code_of(e) == (400, "VALIDATION")


def test_redeem_with_zero_points_is_ignored():
    req = parse_booking_request(body(payment={**GOOD_CARD, "redeem": {"membership_no": 1, "points": 0}}))
    assert req.payment.redeem is None


def test_payment_without_card_is_accepted_for_points_only():
    req = parse_booking_request(body(payment={"redeem": {"membership_no": 1, "points": 100}}))
    assert req.payment.card is None and req.payment.method == "credit_card"


# ------------------------------------------------------------------ itinerary --

T0 = datetime(2027, 1, 10, 8, 0)


def seg(origin, dest, dep, arr, o_station=1, d_station=2):
    return {"origin_city": origin, "destination_city": dest, "origin_station_id": o_station,
            "destination_station_id": d_station, "departure_time": dep, "arrival_time": arr}


def test_round_trip_ok_and_wrong_direction():
    out = seg("Ankara", "Istanbul", T0, T0 + timedelta(hours=5))
    back = seg("Istanbul", "Ankara", T0 + timedelta(days=4), T0 + timedelta(days=4, hours=5))
    check_itinerary("round_trip", [out, back])
    with pytest.raises(ApiError):
        check_itinerary("round_trip", [out, out])                                 # same direction
    with pytest.raises(ApiError):
        check_itinerary("round_trip", [back, out])                                # return before outbound


def test_two_leg_connection_times():
    leg1 = seg("Ankara", "Istanbul", T0, T0 + timedelta(hours=1), 6, 4)          # arrives at station 4
    same = lambda minutes: seg("Istanbul", "Izmir", leg1["arrival_time"] + timedelta(minutes=minutes),
                               leg1["arrival_time"] + timedelta(minutes=minutes + 70), 4, 5)
    other = lambda minutes: seg("Istanbul", "Izmir", leg1["arrival_time"] + timedelta(minutes=minutes),
                                leg1["arrival_time"] + timedelta(minutes=minutes + 70), 3, 5)
    check_itinerary("two_leg", [leg1, same(45)])
    check_itinerary("two_leg", [leg1, other(120)])
    for bad in (same(44), other(119)):
        with pytest.raises(ApiError):
            check_itinerary("two_leg", [leg1, bad])
    with pytest.raises(ApiError):                                                 # wrong order
        check_itinerary("two_leg", [same(45), leg1])
    with pytest.raises(ApiError):                                                 # back to the start
        check_itinerary("two_leg", [leg1, seg("Istanbul", "Ankara", T0 + timedelta(hours=3),
                                              T0 + timedelta(hours=4), 4, 6)])


# ------------------------------------------------------------------ money --

def test_distribute_discount_sums_exactly_and_has_two_decimals():
    paid = distribute_discount([650, 650, 650, 650], Decimal("260"))
    assert paid == [Decimal("585.00")] * 4
    paid = distribute_discount([100, 100, 100], Decimal("10"))                    # 3.333… each
    assert sum(paid) == Decimal("290.00")
    assert all(p == p.quantize(Decimal("0.01")) for p in paid)
    paid = distribute_discount([1400, 3200, 650], Decimal("525.50"))
    assert sum(paid) == Decimal("4724.50")
    assert distribute_discount([650], 0) == [Decimal("650.00")]
    with pytest.raises(ValueError):
        distribute_discount([100], 150)


# ------------------------------------------------------------------ card --

def test_luhn():
    assert luhn_ok("4111111111111111") and luhn_ok("5555555555554444")
    assert not luhn_ok("4111111111111112") and not luhn_ok("41111111x1111111")


@pytest.mark.parametrize("over", [
    {"card_holder": " "}, {"card_number": "4111111111111112"}, {"card_number": "411111111111111"},
    {"expiry": "13/30"}, {"expiry": "1230"}, {"expiry": "11/26"}, {"cvc": "12"}, {"cvc": "12a"},
])
def test_validate_card_rejects(over):
    with pytest.raises(ApiError):
        validate_card({**GOOD_CARD, **over}, today=date(2026, 12, 15))


def test_validate_card_accepts_current_month():
    validate_card({**GOOD_CARD, "expiry": "12/26"}, today=date(2026, 12, 15))


# ------------------------------------------------------------------ PNR, tickets, seats --

def test_pnr_format():
    for _ in range(50):
        p = new_pnr()
        assert len(p) == 6 and set(p) <= set(PNR_ALPHABET)


def test_ticket_numbering():
    assert [ticket_no(s, p, 2) for s in (1, 2) for p in (1, 2)] == [1, 2, 3, 4]
    assert ticket_no(2, 9, 9) == 18


def test_assign_seats_keeps_requests_and_fills_the_rest():
    assert assign_seats(["2A", None, None], ["1A", "1B", "2A", "2B"]) == ["2A", "1A", "1B"]
    assert assign_seats([None, "1A"], ["1A", "1B"]) == ["1B", "1A"]               # 1A is wanted by passenger 2
    assert assign_seats(["9Z"], []) == ["9Z"]                                     # the DB decides about 9Z


def test_assign_seats_not_enough_seats():
    with pytest.raises(ApiError) as e:
        assign_seats([None, None], ["1A"])
    assert code_of(e) == (409, "FARE_FULL") and e.value.hint == "join_waitlist"
    with pytest.raises(ApiError) as e:
        assign_seats([None], [], 1, "economy")
    assert e.value.message == "Fare class economy of trip 1 is fully booked"      # same text as the trigger
