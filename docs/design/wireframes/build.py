"""Build the wireframe PNGs used in Section 3 of the design report."""
import asyncio, pathlib
from playwright.async_api import async_playwright

OUT = pathlib.Path('/tmp/claude-0/design/ui/png'); OUT.mkdir(parents=True, exist_ok=True)

CSS = """
*{box-sizing:border-box} body{margin:0;background:#fff;font-family:'Liberation Sans',Arial,sans-serif;font-size:14px;color:#222}
.win{width:860px;border:1.5px solid #555;border-radius:8px;overflow:hidden;margin:6px}
.bar{background:#e9ecef;border-bottom:1px solid #999;padding:7px 12px;display:flex;gap:8px;align-items:center}
.dot{width:10px;height:10px;border-radius:50%;background:#bbb}
.url{flex:1;background:#fff;border:1px solid #bbb;border-radius:4px;padding:3px 8px;color:#555;font-size:12px}
.nav{background:#1f4e79;color:#fff;padding:9px 16px;display:flex;justify-content:space-between;align-items:center}
.nav b{font-size:15px}.nav span{font-size:12.5px;opacity:.9}
.body{padding:16px 18px}
h2{font-size:17px;margin:2px 0 12px} h3{font-size:14.5px;margin:10px 0 8px}
.row{display:flex;gap:12px;margin-bottom:10px;align-items:flex-end}
.f{flex:1} .f label{display:block;font-size:12px;color:#555;margin-bottom:3px}
.in{border:1px solid #999;border-radius:4px;padding:6px 8px;background:#fff;min-height:31px}
.sel:after{content:' \\25BE';float:right;color:#666}
.btn{display:inline-block;background:#1f4e79;color:#fff;border-radius:4px;padding:7px 14px;font-weight:bold;font-size:13px}
.btn2{display:inline-block;border:1px solid #1f4e79;color:#1f4e79;border-radius:4px;padding:6px 12px;font-size:13px;background:#fff}
.btnr{display:inline-block;background:#a4262c;color:#fff;border-radius:4px;padding:7px 14px;font-weight:bold;font-size:13px}
.muted{color:#666;font-size:12.5px} .note{background:#fff8e1;border:1px solid #e0c060;border-radius:4px;padding:8px 10px;font-size:13px;margin:8px 0}
.ok{background:#e8f5e9;border:1px solid #81c784;border-radius:4px;padding:8px 10px;font-size:13px;margin:8px 0}
table{border-collapse:collapse;width:100%;font-size:13px} th{background:#f1f3f5;text-align:left;border-bottom:1.5px solid #999;padding:6px}
td{border-bottom:1px solid #ddd;padding:6px} .tabs{display:flex;gap:4px;margin-bottom:12px}
.tab{border:1px solid #999;border-bottom:none;border-radius:5px 5px 0 0;padding:6px 14px;background:#f1f3f5;font-size:13px}
.tab.on{background:#fff;font-weight:bold;border-color:#1f4e79;color:#1f4e79}
.card{border:1px solid #bbb;border-radius:6px;padding:10px 12px;margin-bottom:9px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.seat{display:inline-block;width:34px;height:30px;border:1.5px solid #555;border-radius:5px;margin:3px;text-align:center;line-height:27px;font-size:11px}
.seat.t{background:#bbb;color:#666}.seat.s{background:#1f4e79;color:#fff}.seat.b{border-color:#b8860b}
.prog{height:12px;background:#e9ecef;border-radius:6px;overflow:hidden;margin:5px 0}.prog div{height:100%;background:#1f4e79}
.chip{display:inline-block;border:1px solid #999;border-radius:12px;padding:2px 9px;font-size:12px;margin-right:4px}
.modal{border:2px solid #333;border-radius:8px;width:480px;margin:6px auto;background:#fff;box-shadow:0 3px 10px rgba(0,0,0,.25)}
.mh{background:#f1f3f5;padding:9px 14px;font-weight:bold;border-bottom:1px solid #999}.mb{padding:12px 14px}
.right{text-align:right}
"""

def page(url, user, body):
    return f"""<div class="win"><div class="bar"><div class="dot"></div><div class="dot"></div><div class="dot"></div>
<div class="url">https://mttbms.app{url}</div></div>
<div class="nav"><b>MTTBMS</b><span>{user}</span></div><div class="body">{body}</div></div>"""

def fld(label, val='', sel=False, w=None):
    st = f' style="flex:{w}"' if w else ''
    return f'<div class="f"{st}><label>{label}</label><div class="in{" sel" if sel else ""}">{val}</div></div>'

S = {}

# ---------------------------------------------------------------- login/register
S['login'] = page('/login', 'Not signed in', f"""
<div style="width:400px;margin:10px auto">
<h2>Sign in</h2>
<div class="row">{fld('E-mail','jane@example.com')}</div>
<div class="row">{fld('Password','••••••••••')}</div>
<div class="row"><div class="btn">Sign in</div><span class="muted">Forgot password?</span></div>
<p class="muted">New here? <u>Create a customer account</u> &nbsp;·&nbsp; <u>Register your company</u></p>
<div class="note">The role (customer, company or administrator) is read from the database, so all users sign in on the same page. Suspended or not yet approved accounts are refused with a message.</div>
</div>""")

S['register_customer'] = page('/register', 'Not signed in', f"""
<h2>Create a customer account</h2>
<div class="row">{fld('First name','Ece')}{fld('Last name','Yılmaz')}</div>
<div class="row">{fld('Date of birth','2000-05-05')}{fld('Gender','female',True)}{fld('Nationality','Turkey',True)}</div>
<div class="row">{fld('E-mail','ece.yilmaz@example.com')}{fld('Phone number(s)','+90 555 111 22 33 &nbsp;<span class=muted>+ add another</span>')}</div>
<div class="row">{fld('Password','••••••••••')}{fld('Repeat password','••••••••••')}</div>
<div class="row"><div class="btn">Create account</div><span class="muted">✔ This e-mail address is available</span></div>""")

S['register_company'] = page('/register/company', 'Not signed in', f"""
<h2>Register your transportation company</h2>
<div class="row">{fld('Company name','Ege Express')}{fld('Tax number','3333333333')}{fld('Website','egeexpress.com')}</div>
<div class="row">{fld('Street','Alsancak 3')}{fld('City','İzmir')}{fld('Country','Turkey',True)}</div>
<div class="row">{fld('Business e-mail','info@egeexpress.com')}{fld('Password','••••••••••')}{fld('Repeat password','••••••••••')}</div>
<div class="row"><div class="btn">Submit for approval</div></div>
<div class="note">Your account is created with the status <b>pending</b>. You can sign in after a platform administrator approves your company.</div>""")

S['admin_accounts'] = page('/admin/accounts', 'Admin: Ayşe Kaya ▾', f"""
<div class="tabs"><div class="tab on">Pending companies (1)</div><div class="tab">Customers</div><div class="tab">Companies</div><div class="tab">Administrators</div></div>
<table><tr><th>Company</th><th>Tax no.</th><th>City</th><th>E-mail</th><th>Registered</th><th></th></tr>
<tr><td>Ege Express</td><td>3333333333</td><td>İzmir</td><td>info@egeexpress.com</td><td>2026-11-11</td><td><span class="btn" style="padding:4px 10px">Approve</span> <span class="btn2" style="padding:3px 9px">Reject</span></td></tr></table>
<h3>Add an administrator</h3>
<div class="row">{fld('First name','Mert')}{fld('Last name','Öz')}{fld('E-mail','second.admin@mttbms.com')}{fld('Level','1',True,0.5)}<div class="btn">Create</div></div>
<p class="muted">Administrators cannot register themselves; they are created here by an existing administrator. In the other tabs an account can be suspended or reactivated.</p>""")

# ---------------------------------------------------------------- loyalty
S['loyalty_browse'] = page('/loyalty', 'Customer: Jane Doe ▾', """
<h2>Loyalty programs</h2>
<div class="card"><b>Anadolu Club</b> &nbsp;<span class="muted">Anadolu Bus · 0.5 point per TRY</span><br>
<span class="chip">Bronze</span>›<span class="chip">Silver</span><span style="float:right" class="btn">Join</span><br><span class="muted">Silver: 1.2× points</span></div>
<div class="card"><b>SkyMiles</b> &nbsp;<span class="muted">Skyline Air · 1 point per TRY</span><br>
<span class="chip">Bronze</span>›<span class="chip">Silver</span>›<span class="chip">Gold</span><span style="float:right" class="btn">Join</span><br><span class="muted">Gold: lounge access, extra baggage</span></div>
<p class="muted">Only programs of approved companies that you have not joined yet are listed. You start at the lowest tier.</p>""")

S['loyalty_dashboard'] = page('/loyalty/memberships/1', 'Customer: Jane Doe ▾', """
<h2>Anadolu Club — membership #1</h2>
<div class="grid"><div class="card"><div class="muted">Current tier</div><b style="font-size:20px">Silver</b> <span class="muted">(1.2× points)</span>
<div class="muted" style="margin-top:6px">Lifetime points: 1 170</div><div class="prog"><div style="width:100%"></div></div><div class="muted">Highest tier reached</div></div>
<div class="card"><div class="muted">Points balance</div><b style="font-size:20px">670 points</b><div class="muted">= 67.00 TRY to spend on Anadolu Bus bookings</div></div></div>
<h3>Point history</h3>
<table><tr><th>Date</th><th>Type</th><th class="right">Points</th><th>Booking</th></tr>
<tr><td>2026-11-11 10:05</td><td>redeem</td><td class="right">−500</td><td>K4M9PZ</td></tr>
<tr><td>2026-11-11 09:40</td><td>earn</td><td class="right">+1 170</td><td>X7K2QA</td></tr></table>""")

S['loyalty_redeem'] = page('/checkout/K4M9PZ', 'Customer: Jane Doe ▾', """
<h2>Payment — booking K4M9PZ</h2>
<table><tr><td>2 tickets · AB-101 Anadolu Bus</td><td class="right">1 300.00 TRY</td></tr>
<tr><td><b>Total</b></td><td class="right"><b>1 300.00 TRY</b></td></tr></table>
<div class="card" style="margin-top:10px"><b>Use Anadolu Club points</b> &nbsp;<span class="muted">balance 1 170 points (117.00 TRY)</span>
<div class="row" style="margin-top:8px"><div class="f"><label>Points to redeem</label><div class="in">500</div></div><div class="f"><label>Value</label><div class="in">50.00 TRY</div></div><div class="btn2">Apply</div></div></div>
<div class="row"><div class="f"><label>Card</label><div class="in">•••• •••• •••• 4242</div></div><div class="btn">Pay 1 250.00 TRY</div></div>
<p class="muted">The redeemed points are recorded as a <i>redeem</i> point transaction and a payment with method <i>points</i>; points for the paid amount are earned after the payment.</p>""")

S['loyalty_company'] = page('/company/loyalty', 'Company: Anadolu Bus ▾', f"""
<h2>Create a loyalty program</h2>
<div class="row">{fld('Program name','Anadolu Plus')}{fld('Points per TRY','1.0')}{fld('Value of one point (TRY)','0.05')}</div>
<h3>Tiers</h3>
<table><tr><th>Tier</th><th>Minimum lifetime points</th><th>Point multiplier</th><th>Perks</th></tr>
<tr><td>Bronze</td><td>0</td><td>1.00</td><td>—</td></tr><tr><td>Silver</td><td>1 500</td><td>1.25</td><td>—</td></tr>
<tr><td>Gold</td><td>4 000</td><td>1.50</td><td>Free seat selection</td></tr></table>
<div class="row" style="margin-top:10px"><div class="btn2">+ Add tier</div><div class="btn">Save program</div></div>
<h3>Members per tier</h3><table><tr><th>Program</th><th>Tier</th><th class="right">Members</th><th class="right">Outstanding points</th></tr>
<tr><td>Anadolu Club</td><td>Silver</td><td class="right">1</td><td class="right">670</td></tr></table>""")

# ---------------------------------------------------------------- trip search & booking
S['search'] = page('/search', 'Customer: Jane Doe ▾', f"""
<div class="tabs"><div class="tab on">One way</div><div class="tab">Round trip</div><div class="tab">Two-leg journey</div></div>
<div class="row">{fld('From','Ankara',True)}{fld('To','İstanbul',True)}{fld('Date','2026-11-21')}{fld('Passengers','2',True,0.5)}</div>
<div class="row">{fld('Transportation type','any',True)}{fld('Max. price (TRY)','')}{fld('Max. duration (h)','')}{fld('Company','any',True)}{fld('Sort by','price',True)}<div class="btn">Search</div></div>
<table><tr><th>Trip</th><th>Type</th><th>Company</th><th>From → To</th><th>Departs</th><th>Duration</th><th class="right">From</th><th class="right">Seats</th></tr>
<tr><td>AB-101</td><td>bus</td><td>Anadolu Bus</td><td>Ankara AŞTİ → İst. Esenler</td><td>08:00</td><td>5 h 30 m</td><td class="right">650 TRY</td><td class="right">4</td></tr>
<tr><td>SK-301</td><td>aircraft</td><td>Skyline Air</td><td>Esenboğa → İstanbul Airport</td><td>07:00</td><td>1 h 15 m</td><td class="right">1 400 TRY</td><td class="right">5</td></tr></table>""")

S['trip_detail'] = page('/trips/3', 'Customer: Jane Doe ▾', """
<h2>SK-301 · Ankara Esenboğa → İstanbul Airport</h2>
<div class="grid"><div><div class="card"><b>Skyline Air</b> <span class="muted">· skyline.com · rating 4.3/5</span><br>
<span class="muted">Airbus A320neo · wifi · policy: Standard air</span>
<h3>Schedule</h3><table><tr><td>07:00</td><td>Ankara Esenboğa</td></tr><tr><td>08:15</td><td>İstanbul Airport</td></tr></table></div>
<table><tr><th>Fare class</th><th class="right">Price</th><th>Baggage</th><th class="right">Free seats</th></tr>
<tr><td>economy</td><td class="right">1 400 TRY</td><td>15 kg</td><td class="right">3 / 3</td></tr>
<tr><td>business</td><td class="right">3 200 TRY</td><td>30 kg</td><td class="right">2 / 2</td></tr></table></div>
<div class="card"><b>Seat map</b><br><span class="muted">business</span><br>
<span class="seat b">1A</span><span class="seat b t">1C</span><br><span class="muted">economy</span><br>
<span class="seat">10A</span><span class="seat s">10B</span><span class="seat">10C</span>
<p class="muted"><span class="seat" style="width:16px;height:14px"></span>free <span class="seat t" style="width:16px;height:14px"></span>taken <span class="seat s" style="width:16px;height:14px"></span>selected</p>
<div class="btn">Book this trip</div></div></div>""")

S['round_trip'] = page('/search?type=round', 'Customer: Jane Doe ▾', f"""
<div class="tabs"><div class="tab">One way</div><div class="tab on">Round trip</div><div class="tab">Two-leg journey</div></div>
<div class="row">{fld('From','Ankara',True)}{fld('To','İstanbul',True)}{fld('Departure','2026-11-21')}{fld('Return','2026-11-25')}{fld('Passengers','2',True,0.6)}<div class="btn">Search</div></div>
<table><tr><th>Outbound</th><th>Departs</th><th>Return</th><th>Departs</th><th class="right">Total / person</th><th></th></tr>
<tr><td>AB-101 Anadolu Bus</td><td>21 Nov 08:00</td><td>AB-202 Anadolu Bus</td><td>25 Nov 16:00</td><td class="right">1 300 TRY</td><td><span class="btn" style="padding:4px 10px">Select</span></td></tr>
<tr><td>SK-301 Skyline Air</td><td>21 Nov 07:00</td><td>AB-202 Anadolu Bus</td><td>25 Nov 16:00</td><td class="right">2 050 TRY</td><td><span class="btn" style="padding:4px 10px">Select</span></td></tr></table>
<p class="muted">Both trips are booked in one reservation (trip type <i>round_trip</i>); the outbound tickets are segment 1 and the return tickets segment 2, so they are listed and cancelled together.</p>""")

S['two_leg'] = page('/search?type=two-leg', 'Customer: Jane Doe ▾', f"""
<div class="tabs"><div class="tab">One way</div><div class="tab">Round trip</div><div class="tab on">Two-leg journey</div></div>
<div class="row">{fld('From','Ankara',True)}{fld('To','İzmir',True)}{fld('Date','2026-11-21')}{fld('Connection time','45 min – 6 h',True)}<div class="btn">Search</div></div>
<div class="card"><b>2 500 TRY</b> · total 4 h 10 m &nbsp;<span class="chip">1 connection · İstanbul</span><span style="float:right" class="btn">Select</span><br>
<span class="muted">① SK-301 Skyline Air · Esenboğa 07:00 → İstanbul Airport 08:15</span><br>
<span class="muted">&nbsp;&nbsp;&nbsp;&nbsp;connection 1 h 45 m at İstanbul Airport (same station)</span><br>
<span class="muted">② SK-401 Skyline Air · İstanbul Airport 10:00 → İzmir Adnan Menderes 11:10</span></div>
<p class="muted">A second trip is compatible if it leaves from the city where the first trip arrives, after the minimum connection time (2 hours when the station changes) and before the maximum connection time.</p>""")

S['booking'] = page('/book', 'Customer: Jane Doe ▾', f"""
<h2>Passengers and seats — round trip AB-101 / AB-202</h2>
<table><tr><th>#</th><th>Passenger</th><th>Birth date</th><th>Type</th><th>Outbound seat</th><th>Return seat</th><th class="right">Price</th></tr>
<tr><td>1</td><td>Jane Doe</td><td>1998-03-14</td><td>adult</td><td>2A</td><td>2A</td><td class="right">1 300 TRY</td></tr>
<tr><td>2</td><td>Ali Doe</td><td>2015-06-01</td><td>child</td><td>2B</td><td>2B</td><td class="right">1 300 TRY</td></tr></table>
<div class="row" style="margin-top:10px">{fld('Discount code','STUDENT10')}<div class="btn2">Apply</div><div class="f right"><span class="muted">Subtotal 2 600.00 · discount −260.00</span><br><b>Total 2 340.00 TRY</b></div></div>
<div class="row"><div class="btn">Confirm and pay</div><span class="muted">Seats are checked again when you confirm; a seat taken in the meantime is reported.</span></div>""")

S['waitlist'] = page('/trips/1', 'Customer: Ali Demir ▾', """
<div class="modal"><div class="mh">This fare class is fully booked</div><div class="mb">
AB-101 · Ankara → İstanbul · economy · 21 Nov 08:00<br><br>
<div class="row"><div class="f"><label>Seats needed</label><div class="in sel">1</div></div><div class="btn">Join the waiting list</div></div>
<div class="ok">You are number <b>1</b> in the queue. If a ticket of this fare is cancelled, the first customer in the queue is offered the seat for 2 hours.</div></div></div>
<div class="card" style="margin-top:10px"><b>🔔 A seat is available</b> &nbsp;<span class="muted">A seat in economy class on trip AB-101 is now available for you. Offer valid until 11:40.</span>
<span style="float:right" class="btn">Book now</span></div>""")

S['reservations'] = page('/reservations', 'Customer: Jane Doe ▾', """
<div class="tabs"><div class="tab on">Active</div><div class="tab">Past</div></div>
<table><tr><th>Booking</th><th>Type</th><th>First departure</th><th class="right">Tickets</th><th class="right">Total</th><th>Status</th><th></th></tr>
<tr><td>X7K2QA</td><td>round trip</td><td>21 Nov 08:00</td><td class="right">4</td><td class="right">2 340 TRY</td><td>confirmed</td><td><span class="btn2" style="padding:3px 8px">Details</span> <span class="btnr" style="padding:4px 9px">Cancel</span></td></tr></table>
<h3>Booking X7K2QA</h3><table><tr><th>Seg.</th><th>Passenger</th><th>Trip</th><th>Route</th><th>Departs</th><th>Seat</th><th class="right">Paid</th><th>Status</th></tr>
<tr><td>1</td><td>Jane Doe</td><td>AB-101</td><td>Ankara – İstanbul</td><td>21 Nov 08:00</td><td>2A</td><td class="right">585</td><td>confirmed</td></tr>
<tr><td>1</td><td>Ali Doe</td><td>AB-101</td><td>Ankara – İstanbul</td><td>21 Nov 08:00</td><td>2B</td><td class="right">585</td><td>confirmed</td></tr>
<tr><td>2</td><td>Jane Doe</td><td>AB-202</td><td>İstanbul – Ankara</td><td>25 Nov 16:00</td><td>2A</td><td class="right">585</td><td>confirmed</td></tr>
<tr><td>2</td><td>Ali Doe</td><td>AB-202</td><td>İstanbul – Ankara</td><td>25 Nov 16:00</td><td>2B</td><td class="right">585</td><td>confirmed</td></tr></table>""")

S['cancel'] = page('/reservations/X7K2QA/cancel', 'Customer: Jane Doe ▾', """
<div class="modal" style="width:620px"><div class="mh">Cancel booking X7K2QA?</div><div class="mb">
<table><tr><th>Ticket</th><th class="right">Paid</th><th class="right">Hours left</th><th>Rule</th><th class="right">Refund</th></tr>
<tr><td>1 · Jane Doe · AB-101</td><td class="right">585</td><td class="right">238</td><td>≥ 24 h: 100%</td><td class="right">585.00</td></tr>
<tr><td>2 · Ali Doe · AB-101</td><td class="right">585</td><td class="right">238</td><td>≥ 24 h: 100%</td><td class="right">585.00</td></tr>
<tr><td>3 · Jane Doe · AB-202</td><td class="right">585</td><td class="right">342</td><td>≥ 24 h: 100%</td><td class="right">585.00</td></tr>
<tr><td>4 · Ali Doe · AB-202</td><td class="right">585</td><td class="right">342</td><td>≥ 24 h: 100%</td><td class="right">585.00</td></tr>
<tr><td colspan="4"><b>Total refund (to the card used)</b></td><td class="right"><b>2 340.00 TRY</b></td></tr></table>
<div class="row" style="margin-top:10px"><div class="f"><label>Reason (optional)</label><div class="in">Change of plans</div></div></div>
<div class="row"><div class="btnr">Cancel all tickets</div><div class="btn2">Cancel selected tickets only</div><div class="btn2">Keep booking</div></div></div></div>""")

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(device_scale_factor=2, viewport={'width': 900, 'height': 600})
        for name, html in S.items():
            await pg.set_content(f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{html}</body></html>')
            el = await pg.query_selector('.win')
            await el.screenshot(path=str(OUT / f'{name}.png'))
        await b.close()
    print('built', len(S))
asyncio.run(main())
