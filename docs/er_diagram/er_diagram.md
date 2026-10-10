# E/R Diagram — MTTBMS

> **Notation:** Silberschatz / Database System Concepts style.
> Entity boxes = regular rectangles; **double-bordered** boxes = weak entities.
> Diamonds = relationships; **thick-bordered** diamonds = identifying relationships.
> `===` (thick line) = total participation; `---` (thin line) = partial participation.
> **Bold** = entity name; <u>underlined</u> = primary / partial key attribute.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#dae8fc', 'primaryBorderColor': '#6c8ebf', 'lineColor': '#333', 'fontFamily': 'Arial', 'fontSize': '13px'}}}%%
flowchart TB

  classDef entity  fill:#dae8fc,stroke:#6c8ebf,stroke-width:2px,color:#000,text-align:left
  classDef weakEnt fill:#dae8fc,stroke:#6c8ebf,stroke-width:5px,color:#000,text-align:left
  classDef rel     fill:#fff2cc,stroke:#d6b656,stroke-width:2px,color:#000
  classDef idRel   fill:#fff2cc,stroke:#b85450,stroke-width:5px,color:#000
  classDef isa     fill:#e1d5e7,stroke:#9673a6,stroke-width:2px,color:#000

  %% ═══════════════ USER HIERARCHY ═══════════════

  USER["<b>USER</b><br/>─────────────────<br/><u>user_id</u><br/>email<br/>password_hash<br/>phone<br/>registration_date"]:::entity

  ISA_USER{ISA}:::isa

  CUSTOMER["<b>CUSTOMER</b><br/>─────────────────<br/><u>user_id</u><br/>first_name<br/>last_name<br/>date_of_birth<br/>nationality<br/>gender"]:::entity

  ADMIN["<b>ADMIN</b><br/>─────────────────<br/><u>user_id</u><br/>admin_level<br/>department"]:::entity

  USER --- ISA_USER
  ISA_USER --> CUSTOMER
  ISA_USER --> ADMIN

  %% ═══════════════ TRANSPORTATION_COMPANY ═══════════════

  COMPANY["<b>TRANSPORTATION_COMPANY</b><br/>─────────────────<br/><u>company_id</u><br/>name<br/>company_type<br/>contact_email<br/>phone<br/>country<br/>license_number"]:::entity

  %% ═══════════════ ROUTE ═══════════════

  ROUTE["<b>ROUTE</b><br/>─────────────────<br/><u>route_id</u><br/>origin_city<br/>destination_city<br/>total_distance_km"]:::entity

  %% ═══════════════ VEHICLE HIERARCHY ═══════════════

  VEHICLE["<b>VEHICLE</b><br/>─────────────────<br/><u>vehicle_id</u><br/>model<br/>total_capacity<br/>manufacture_year"]:::entity

  ISA_VEH{ISA}:::isa

  AIRCRAFT["<b>AIRCRAFT</b><br/>─────────────────<br/><u>vehicle_id</u><br/>tail_number<br/>aircraft_type"]:::entity

  TRAIN_E["<b>TRAIN</b><br/>─────────────────<br/><u>vehicle_id</u><br/>train_number<br/>wagon_count"]:::entity

  BUS["<b>BUS</b><br/>─────────────────<br/><u>vehicle_id</u><br/>license_plate<br/>bus_class"]:::entity

  VEHICLE --- ISA_VEH
  ISA_VEH --> AIRCRAFT
  ISA_VEH --> TRAIN_E
  ISA_VEH --> BUS

  %% ═══════════════ SEAT — weak entity of VEHICLE ═══════════════

  CONTAINS{CONTAINS}:::idRel

  SEAT[["<b>SEAT</b><br/>─────────────────<br/><u>seat_number</u><br/>fare_class<br/>is_window<br/>is_aisle"]]:::weakEnt

  VEHICLE ===|"1"| CONTAINS
  CONTAINS ===|"N"| SEAT

  %% ═══════════════ TRIP ═══════════════

  TRIP["<b>TRIP</b><br/>─────────────────<br/><u>trip_id</u><br/>departure_datetime<br/>arrival_datetime<br/>base_price<br/>status"]:::entity

  OPERATES{OPERATES}:::rel
  FOLLOWS{FOLLOWS}:::rel
  ASSIGNED_TO_R{ASSIGNED TO}:::rel

  COMPANY ===|"1"| OPERATES
  OPERATES ===|"N"| TRIP
  TRIP ---|"N"| FOLLOWS
  FOLLOWS ---|"1"| ROUTE
  TRIP ---|"N"| ASSIGNED_TO_R
  ASSIGNED_TO_R ---|"1"| VEHICLE

  %% ═══════════════ STOP — weak entity of TRIP ═══════════════

  HAS_STOP{HAS STOP}:::idRel

  STOP[["<b>STOP</b><br/>─────────────────<br/><u>stop_order</u><br/>city<br/>station_name<br/>station_code<br/>scheduled_arrival<br/>scheduled_departure"]]:::weakEnt

  TRIP ===|"1"| HAS_STOP
  HAS_STOP ===|"N"| STOP

  %% ═══════════════ BOOKING ═══════════════

  BOOKING["<b>BOOKING</b><br/>─────────────────<br/><u>booking_id</u><br/>booking_datetime<br/>total_amount<br/>status"]:::entity

  MAKES{MAKES}:::rel
  COVERS{COVERS}:::rel

  CUSTOMER ===|"1"| MAKES
  MAKES ===|"N"| BOOKING
  BOOKING ---|"N"| COVERS
  COVERS ---|"1"| TRIP

  %% ═══════════════ TICKET — weak entity of BOOKING ═══════════════

  INCLUDES{INCLUDES}:::idRel

  TICKET[["<b>TICKET</b><br/>─────────────────<br/><u>ticket_seq</u><br/>passenger_name<br/>passenger_dob<br/>passenger_id_number<br/>price_paid<br/>status"]]:::weakEnt

  ASGN_SEAT{ASSIGNED SEAT}:::rel

  BOOKING ===|"1"| INCLUDES
  INCLUDES ===|"N"| TICKET
  TICKET -.-|"0..N"| ASGN_SEAT
  ASGN_SEAT -.-|"0..1"| SEAT

  %% ═══════════════ PAYMENT ═══════════════

  PAYMENT["<b>PAYMENT</b><br/>─────────────────<br/><u>payment_id</u><br/>amount<br/>payment_method<br/>transaction_datetime<br/>transaction_ref<br/>status"]:::entity

  PROCESSES{PROCESSES}:::rel

  BOOKING ===|"1"| PROCESSES
  PROCESSES ===|"1"| PAYMENT

  %% ═══════════════ DISCOUNT ═══════════════

  DISCOUNT["<b>DISCOUNT</b><br/>─────────────────<br/><u>discount_id</u><br/>code<br/>name<br/>discount_type<br/>value<br/>valid_from<br/>valid_until<br/>min_purchase_amount<br/>usage_limit"]:::entity

  OFFERS{OFFERS}:::rel

  COMPANY ---|"1"| OFFERS
  OFFERS ---|"N"| DISCOUNT

  %% ═══════════════ APPLIED TO — M:N with attribute ═══════════════

  APPLIED_TO{"APPLIED TO<br/><i>· applied_amount</i>"}:::rel

  BOOKING ---|"N"| APPLIED_TO
  APPLIED_TO ---|"N"| DISCOUNT

  %% ═══════════════ CANCELLATION_POLICY ═══════════════

  CPOLICY["<b>CANCELLATION_POLICY</b><br/>─────────────────<br/><u>policy_id</u><br/>name<br/>description"]:::entity

  DEF_BY{DEFINED BY}:::rel

  COMPANY ---|"1"| DEF_BY
  DEF_BY ---|"N"| CPOLICY

  %% ═══════════════ POLICY_TIER — weak entity of CANCELLATION_POLICY ═══════════════

  DEF_TIER_C{DEFINES TIER}:::idRel

  PTIER[["<b>POLICY_TIER</b><br/>─────────────────<br/><u>tier_id</u><br/>hours_before_departure<br/>refund_percentage<br/>cancellation_fee"]]:::weakEnt

  CPOLICY ===|"1"| DEF_TIER_C
  DEF_TIER_C ===|"N"| PTIER

  %% ═══════════════ REVIEW ═══════════════

  REVIEW["<b>REVIEW</b><br/>─────────────────<br/><u>review_id</u><br/>rating<br/>title<br/>comment<br/>review_date<br/>is_verified"]:::entity

  WRITES{WRITES}:::rel
  WRITTEN_FOR{WRITTEN FOR}:::rel

  CUSTOMER ---|"1"| WRITES
  WRITES ---|"N"| REVIEW
  TRIP ---|"1"| WRITTEN_FOR
  WRITTEN_FOR ---|"N"| REVIEW

  %% ═══════════════ COMPANY_RESPONSE — weak entity of REVIEW ═══════════════

  RESPONDS_TO{RESPONDS TO}:::idRel

  CRESP[["<b>COMPANY_RESPONSE</b><br/>─────────────────<br/><u>response_id</u><br/>response_text<br/>response_date"]]:::weakEnt

  REVIEW ===|"1"| RESPONDS_TO
  RESPONDS_TO -.-|"0..1"| CRESP

  %% ═══════════════ LOYALTY_PROGRAM ═══════════════

  LPROG["<b>LOYALTY_PROGRAM</b><br/>─────────────────<br/><u>program_id</u><br/>name<br/>points_per_currency_unit<br/>description<br/>is_active"]:::entity

  MANAGES{MANAGES}:::rel

  COMPANY ===|"1"| MANAGES
  MANAGES ===|"1"| LPROG

  %% ═══════════════ LOYALTY_TIER — weak entity of LOYALTY_PROGRAM ═══════════════

  DEF_TIER_L{DEFINES TIER}:::idRel

  LTIER[["<b>LOYALTY_TIER</b><br/>─────────────────<br/><u>tier_name</u><br/>min_points_required<br/>bonus_multiplier<br/>extra_perks_description"]]:::weakEnt

  LPROG ===|"1"| DEF_TIER_L
  DEF_TIER_L ===|"N"| LTIER

  %% ═══════════════ ENROLLMENT — M:N CUSTOMER × LOYALTY_PROGRAM ═══════════════

  ENROLLMENT["<b>ENROLLMENT</b><br/>─────────────────<br/><u>customer_id</u><br/><u>program_id</u><br/>enrollment_date<br/>current_points_balance<br/>current_tier<br/>lifetime_points_earned"]:::entity

  ENROLLS_C{ENROLLS}:::rel
  ENROLLS_P{ENROLLS}:::rel

  CUSTOMER ---|"1"| ENROLLS_C
  ENROLLS_C ---|"N"| ENROLLMENT
  LPROG ---|"1"| ENROLLS_P
  ENROLLS_P ---|"N"| ENROLLMENT

  %% ═══════════════ POINT_TRANSACTION — weak entity of ENROLLMENT ═══════════════

  RECORDS{RECORDS}:::idRel

  PTXN[["<b>POINT_TRANSACTION</b><br/>─────────────────<br/><u>pt_id</u><br/>points_delta<br/>transaction_type<br/>transaction_date<br/>reference_booking_id<br/>description"]]:::weakEnt

  ENROLLMENT ===|"1"| RECORDS
  RECORDS ===|"N"| PTXN

  %% ═══════════════ NOTIFICATION ═══════════════

  NOTIFICATION["<b>NOTIFICATION</b><br/>─────────────────<br/><u>notification_id</u><br/>message<br/>notification_type<br/>sent_at<br/>is_read"]:::entity

  SENT_TO{SENT TO}:::rel
  REGARDING{REGARDING}:::rel

  CUSTOMER ===|"1"| SENT_TO
  SENT_TO ===|"N"| NOTIFICATION
  BOOKING ---|"1"| REGARDING
  REGARDING ---|"N"| NOTIFICATION
```
