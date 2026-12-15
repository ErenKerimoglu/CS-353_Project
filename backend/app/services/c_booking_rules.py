"""Part C – pure booking rules (no database, no Flask request).

Everything here takes plain Python values and either returns a result or raises ApiError, so it can be
unit-tested in isolation (tests/test_c_rules.py) and reused by the booking service and the routes.

    req = parse_booking_request(get_json(), require_payment=True)
    check_itinerary(req.trip_type, [segment_info_row_1, segment_info_row_2])
    prices = distribute_discount([650, 650], Decimal("130"))      # -> [585.00, 585.00]
    seats  = assign_seats(["2A", None], ["1A", "1B", "2A", "2B"])  # -> ["2A", "1A"]
"""
import re
import secrets
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from ..errors import ApiError

TRIP_TYPES = ("one_way", "round_trip", "two_leg")
FARE_CLASSES = ("economy", "business", "first")
PASSENGER_TYPES = ("adult", "child", "student", "senior")
CARD_METHODS = ("credit_card", "debit_card")
MAX_PASSENGERS = 9
NAME_MAX = 60
MIN_CONNECTION_SAME_STATION = timedelta(minutes=45)
MIN_CONNECTION_STATION_CHANGE = timedelta(minutes=120)
PNR_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
PNR_LENGTH = 6
CENT = Decimal("0.01")


def _bad(message: str):
    raise ApiError(400, "VALIDATION", message)


# ------------------------------------------------------------------ request parsing --

@dataclass
class Segment:
    segment_no: int
    trip_id: int
    fare_class: str


@dataclass
class Passenger:
    first_name: str
    last_name: str
    birth_date: date
    passenger_type: str
    seats: dict[int, str | None]          # segment_no -> requested seat or None (automatic)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"


@dataclass
class Redeem:
    membership_no: int
    points: int


@dataclass
class Payment:
    method: str
    card: dict | None                      # raw card fields; validated with validate_card()
    redeem: Redeem | None


@dataclass
class BookingRequest:
    trip_type: str
    segments: list[Segment]
    passengers: list[Passenger]
    discount_code: str | None = None
    payment: Payment | None = None
    waitlist_entry_id: int | None = None
    trip_ids: list[int] = field(init=False)

    def __post_init__(self):
        self.trip_ids = [s.trip_id for s in self.segments]


def _int(value, name, min_value=None) -> int:
    if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
        _bad(f"'{name}' must be an integer.")
    try:
        v = int(value)
    except (TypeError, ValueError):
        _bad(f"'{name}' must be an integer.")
    if min_value is not None and v < min_value:
        _bad(f"'{name}' must be at least {min_value}.")
    return v


def _name(value, label) -> str:
    if not isinstance(value, str) or not value.strip():
        _bad(f"{label} is required.")
    value = value.strip()
    if len(value) > NAME_MAX:
        _bad(f"{label} can be at most {NAME_MAX} characters.")
    return value


def _parse_segments(trip_type, raw) -> list[Segment]:
    if not isinstance(raw, list) or not raw:
        _bad("At least one trip segment is required.")
    expected = 1 if trip_type == "one_way" else 2
    if len(raw) != expected:
        _bad(f"A {trip_type.replace('_', '-')} booking needs exactly {expected} segment(s).")
    segments = []
    for item in raw:
        if not isinstance(item, dict):
            _bad("Every segment must be an object.")
        fare_class = item.get("fare_class")
        if fare_class not in FARE_CLASSES:
            _bad(f"fare_class must be one of: {', '.join(FARE_CLASSES)}.")
        segments.append(Segment(_int(item.get("segment_no"), "segment_no", 1),
                                _int(item.get("trip_id"), "trip_id", 1), fare_class))
    segments.sort(key=lambda s: s.segment_no)
    if [s.segment_no for s in segments] != list(range(1, expected + 1)):
        _bad("Segments must be numbered 1" + (" and 2." if expected == 2 else "."))
    return segments


def _parse_passengers(raw, segment_nos: list[int]) -> list[Passenger]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= MAX_PASSENGERS:
        _bad(f"A booking needs 1–{MAX_PASSENGERS} passengers.")
    today = date.today()
    passengers = []
    for i, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            _bad("Every passenger must be an object.")
        label = f"Passenger {i}"
        try:
            birth = date.fromisoformat(str(item.get("birth_date")))
        except ValueError:
            _bad(f"{label}: birth date must be a date (YYYY-MM-DD).")
        if birth >= today:
            _bad(f"{label}: birth date must be in the past.")
        ptype = item.get("passenger_type") or "adult"
        if ptype not in PASSENGER_TYPES:
            _bad(f"{label}: passenger type must be one of: {', '.join(PASSENGER_TYPES)}.")
        seats_raw = item.get("seats") or {}
        if not isinstance(seats_raw, dict):
            _bad(f"{label}: seats must be an object like {{\"1\": \"2A\"}}.")
        seats: dict[int, str | None] = {n: None for n in segment_nos}
        for key, seat in seats_raw.items():
            seg = _int(key, "seats segment", 1)
            if seg not in seats:
                _bad(f"{label}: seat given for unknown segment {seg}.")
            if seat is not None and not isinstance(seat, str):
                _bad(f"{label}: seat number must be text.")
            seats[seg] = (seat.strip().upper() or None) if seat else None
        passengers.append(Passenger(_name(item.get("first_name"), f"{label}: first name"),
                                    _name(item.get("last_name"), f"{label}: last name"),
                                    birth, ptype, seats))
    for seg in segment_nos:                              # rule 6: no seat twice in one request
        chosen = [p.seats[seg] for p in passengers if p.seats[seg]]
        if len(chosen) != len(set(chosen)):
            _bad(f"The same seat was chosen twice for segment {seg}.")
    return passengers


def _parse_payment(raw) -> Payment:
    if not isinstance(raw, dict):
        _bad("Payment details are required.")
    method = raw.get("method") or "credit_card"
    if method not in CARD_METHODS:
        _bad(f"Payment method must be one of: {', '.join(CARD_METHODS)}.")
    card_fields = ("card_holder", "card_number", "expiry", "cvc")
    card = {k: raw.get(k) for k in card_fields} if any(raw.get(k) for k in card_fields) else None
    if card is not None:
        validate_card(card)
    redeem = None
    r = raw.get("redeem")
    if r:
        if not isinstance(r, dict):
            _bad("redeem must be an object {membership_no, points}.")
        points = _int(r.get("points", 0), "points", 0)
        if points > 0:
            redeem = Redeem(_int(r.get("membership_no"), "membership_no", 1), points)
    return Payment(method, card, redeem)


def parse_booking_request(data: dict, require_payment: bool = True) -> BookingRequest:
    """Validate and normalise a booking body (contract Part C §C2, rules 1, 2, 6, 7).
    require_payment=False is used by the quote endpoint (payment is ignored there)."""
    trip_type = data.get("trip_type")
    if trip_type not in TRIP_TYPES:
        _bad(f"trip_type must be one of: {', '.join(TRIP_TYPES)}.")
    segments = _parse_segments(trip_type, data.get("segments"))
    passengers = _parse_passengers(data.get("passengers"), [s.segment_no for s in segments])
    code = data.get("discount_code")
    if code is not None and not isinstance(code, str):
        _bad("discount_code must be text.")
    code = code.strip().upper() if code and code.strip() else None
    payment = _parse_payment(data.get("payment")) if require_payment else None
    entry = data.get("waitlist_entry_id")
    entry = _int(entry, "waitlist_entry_id", 1) if entry not in (None, "") else None
    return BookingRequest(trip_type, segments, passengers, code, payment, entry)


# ------------------------------------------------------------------ itinerary --

def check_itinerary(trip_type: str, infos: list[dict]):
    """Rule 4. infos = segment_info rows in segment order (keys: origin_city, destination_city,
    origin_station_id, destination_station_id, departure_time, arrival_time)."""
    if trip_type == "one_way":
        return
    first, second = infos
    if second["origin_city"] != first["destination_city"]:
        _bad("The second trip must start in the city where the first trip ends.")
    if trip_type == "round_trip":
        if second["destination_city"] != first["origin_city"]:
            _bad("The return trip must go back to the city of departure.")
        if second["departure_time"] <= first["arrival_time"]:
            _bad("The return trip must depart after the outbound trip arrives.")
        return
    # two_leg
    if second["destination_city"] == first["origin_city"]:
        _bad("A two-leg journey cannot end where it started (book a round trip instead).")
    same_station = second["origin_station_id"] == first["destination_station_id"]
    gap = MIN_CONNECTION_SAME_STATION if same_station else MIN_CONNECTION_STATION_CHANGE
    if second["departure_time"] < first["arrival_time"] + gap:
        minutes = int(gap.total_seconds() // 60)
        where = "at the same station" if same_station else "with a station change"
        _bad(f"The connection is too short: at least {minutes} minutes are needed {where}.")


# ------------------------------------------------------------------ money --

def money(value) -> Decimal:
    """Decimal rounded to cents (half up, like PostgreSQL ROUND on positive numbers)."""
    return Decimal(str(value)).quantize(CENT, rounding=ROUND_HALF_UP)


def distribute_discount(prices: list, discount) -> list[Decimal]:
    """Share the booking discount among the tickets in proportion to their prices.
    Every result has 2 decimals and sum(result) == sum(prices) - discount exactly
    (the rounding difference goes to the last ticket)."""
    prices = [money(p) for p in prices]
    discount = money(discount)
    subtotal = sum(prices, Decimal("0"))
    if discount < 0 or discount > subtotal:
        raise ValueError("discount must be between 0 and the subtotal")
    if discount == 0 or subtotal == 0:
        return prices
    paid = [money(p - discount * p / subtotal) for p in prices]
    paid[-1] += (subtotal - discount) - sum(paid, Decimal("0"))
    return paid


# ------------------------------------------------------------------ card --

def luhn_ok(number: str) -> bool:
    if not number.isdigit():
        return False
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def validate_card(card: dict, today: date | None = None):
    """Rule 7. The card data is only checked here – it is never stored or logged."""
    today = today or date.today()
    holder = card.get("card_holder")
    if not isinstance(holder, str) or not holder.strip():
        _bad("Card holder name is required.")
    number = re.sub(r"[\s-]", "", str(card.get("card_number") or ""))
    if len(number) != 16 or not luhn_ok(number):
        _bad("Card number is not valid.")
    m = re.fullmatch(r"(\d{2})/(\d{2})", str(card.get("expiry") or "").strip())
    if not m or not 1 <= int(m.group(1)) <= 12:
        _bad("Expiry date must be in the format MM/YY.")
    month, year = int(m.group(1)), 2000 + int(m.group(2))
    if (year, month) < (today.year, today.month):
        _bad("The card has expired.")
    if not re.fullmatch(r"\d{3}", str(card.get("cvc") or "").strip()):
        _bad("CVC must be 3 digits.")


# ------------------------------------------------------------------ PNR, tickets, seats --

def new_pnr() -> str:
    return "".join(secrets.choice(PNR_ALPHABET) for _ in range(PNR_LENGTH))


def ticket_no(segment_no: int, passenger_index: int, passenger_count: int) -> int:
    """ticket_no = (segment − 1) · n + p   (passenger_index is 1-based)."""
    return (segment_no - 1) * passenger_count + passenger_index


def assign_seats(requested: list[str | None], free: list[str], trip_id: int | None = None,
                 fare_class: str | None = None) -> list[str]:
    """Give every passenger a seat: requested seats are kept (the database rejects taken ones),
    the others get the first free seats not requested by anyone in this booking.
    Raises 409 FARE_FULL (hint join_waitlist) when there are not enough free seats – with the same
    message as trg_check_ticket ("Fare class economy of trip 1 is fully booked")."""
    wanted = {s for s in requested if s}
    pool = iter([s for s in free if s not in wanted])
    result = []
    for seat in requested:
        if seat:
            result.append(seat)
            continue
        nxt = next(pool, None)
        if nxt is None:
            message = (f"Fare class {fare_class} of trip {trip_id} is fully booked" if trip_id and fare_class
                       else "There are not enough free seats in this fare class")
            raise ApiError(409, "FARE_FULL", message, "join_waitlist")
        result.append(nxt)
    return result
