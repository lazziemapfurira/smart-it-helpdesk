"""Invents a year of fictional tickets. The same seed always gives the same tickets.

Nothing here touches a database: scripts/build_demo_data.py saves the result.
Each ticket is walked through its life one step at a time, using the app's own
rules for priority, working hours and pausing.

Patterns put in on purpose, so finding them in Power BI proves the method and is
not a discovery about a real company:
  - Mondays and early mornings are busiest
  - the Warehouse label printer keeps jamming
  - Applications has one technician and too much work, so it is slow
"""

import random
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from app.services.deadlines import HARARE, add_working_time, due_after_pause, harare_time
from app.services.routing import work_out_priority
from scripts.add_starter_data import EMAIL_DOMAIN, HOLIDAYS, ROUTING_RULES, SLA_TARGETS, STAFF

SEED = 2026
HOW_MANY = 2000
FIRST_DAY = date(2025, 12, 1)
# The data stops here, as if someone had taken a photo of the helpdesk.
SNAPSHOT = datetime(2026, 11, 30, 17, tzinfo=HARARE)

HOLIDAYS_IN_2025 = [
    ("2025-12-22", "Unity Day"),
    ("2025-12-25", "Christmas Day"),
    ("2025-12-26", "Boxing Day"),
]
HOLIDAY_DATES = {date.fromisoformat(day) for day, _ in HOLIDAYS_IN_2025 + HOLIDAYS}
TARGETS = {priority: (response, resolution) for priority, response, resolution in SLA_TARGETS}

# How often each thing happens, compared with the others in its list.
WEEKDAY_WEIGHTS = [1.7, 1.1, 1.0, 0.95, 0.85]  # Monday to Friday
HOUR_WEIGHTS = {8: 20, 9: 18, 10: 14, 11: 11, 12: 6, 13: 7, 14: 10, 15: 8, 16: 6}
OUT_OF_HOURS_SHARE = 0.04
DEPARTMENT_WEIGHTS = {
    "Sales": 25, "Finance": 16, "Warehouse": 30, "Transport": 16, "Human Resources": 13,
}
CATEGORY_WEIGHTS = {
    "Hardware": 14, "Printing": 14, "Network": 12, "Software": 21, "Email": 12,
    "Access and accounts": 15, "Security": 4, "Other": 4, "Not sure": 4,
}
IMPACT_WEIGHTS = {"One person": 78, "One department": 18, "Whole company": 4}
URGENCY_WEIGHTS = {"Low": 30, "Medium": 50, "High": 20}

# Time taken compared with the target. 0.5 means half of it, for a typical ticket.
TYPICAL_SHARE_OF_TARGET = 0.5
TEAM_SLOWNESS = {
    "Service Desk": 1.0, "Infrastructure": 1.05, "Applications": 1.7, "Security and Access": 0.9,
}
REOPEN_CHANCE = {
    "Service Desk": 0.05, "Infrastructure": 0.05, "Applications": 0.12, "Security and Access": 0.03,
}
WAITING_CHANCE = 0.25

EXTRA_REQUESTERS = {
    "Sales": ["Anesu", "Panashe", "Tadiwa", "Nyasha", "Tendai", "Farisai", "Rutendo"],
    "Finance": ["Munashe", "Tatenda", "Vimbai", "Takudzwa", "Rumbidzai"],
    "Warehouse": ["Tanaka", "Chiedza", "Ropafadzo", "Tapiwa", "Shamiso", "Sibusiso", "Mandla"],
    "Transport": ["Nomvula", "Thandiwe", "Lindiwe", "Sipho", "Zanele"],
    "Human Resources": ["Bongani", "Kudakwashe", "Simbarashe", "Tariro"],
}

LABEL_PRINTER_JAM = "Warehouse label printer: paper jam"
PRINTER_FAULTS = [
    "paper jam", "shows as offline", "faded print", "prints blank pages", "will not scan",
    "toner warning", "very slow",
]
ROOMS = ["main office", "meeting room", "front desk", "back office"]
NETWORK_FAULTS = [
    "Wi-Fi drops", "no network", "slow internet", "cable point not working", "weak Wi-Fi signal",
    "cannot reach shared drive",
]
PROGRAMS = ["Stock system", "Payroll", "Excel", "Accounts system", "Delivery planner", "PDF reader"]
PROGRAM_FAULTS = [
    "will not open", "crashes on save", "shows an error", "very slow", "needs an update",
    "report is wrong", "will not print", "freezes",
]
EMAIL_FAULTS = [
    "Cannot send email", "Mailbox is full", "Email not arriving on phone", "Shared mailbox missing",
    "Attachment will not open", "Calendar not updating", "Signature is wrong", "Outlook will not open",
    "Emails going to junk", "Out of office will not switch off", "Contact list is missing",
    "Email search not working",
]
ACCESS_REQUESTS = [
    "password reset", "account locked", "new starter needs access", "remove access for leaver",
    "wrong permissions", "cannot log in",
]
DEVICES = ["Laptop", "Desktop", "Monitor", "Keyboard", "Docking station", "Barcode scanner"]
DEVICE_FAULTS = ["will not start", "is damaged", "is very slow", "keeps switching off"]
SECURITY_PROBLEMS = [
    "Suspicious email", "Lost phone", "Unknown login alert", "Virus warning", "Clicked a strange link",
    "USB stick found", "Lost access card",
]
OTHER_REQUESTS = [
    "Move a desk phone", "Projector setup", "Order a headset", "Set up for a visitor",
    "Question about a policy", "Something is beeping", "Screen looks strange", "Help before a meeting",
    "Not sure what is wrong", "Computer made a noise",
]


@dataclass(frozen=True)
class Requester:
    full_name: str
    email_name: str
    department: str


def list_requesters() -> list[Requester]:
    """The starter requesters, plus more so that each department looks busy enough."""
    people = [
        Requester(name, email_name, department)
        for name, email_name, role, department, _ in STAFF
        if role == "requester"
    ]
    for department, names in EXTRA_REQUESTERS.items():
        people += [Requester(f"{name} Example", f"{name.lower()}.example", department) for name in names]
    return people


REQUESTERS = list_requesters()
TECHNICIANS = {}  # team name: email names
for _, _email_name, _role, _, _team in STAFF:
    if _role == "technician":
        TECHNICIANS.setdefault(_team, []).append(_email_name)
FULL_NAMES = {email_name: name for name, email_name, *_ in STAFF}


def email_of(email_name: str) -> str:
    return f"{email_name}@{EMAIL_DOMAIN}"


@dataclass(frozen=True)
class Event:
    at: datetime
    actor: str
    event_type: str
    old_value: str | None
    new_value: str | None


@dataclass(frozen=True)
class Comment:
    at: datetime
    author: str
    body: str


class SnapshotReached(Exception):
    """The next step would happen after the data stops."""


@dataclass
class FakeTicket:
    """One ticket, which remembers its own history as it goes through its life."""

    created_at: datetime
    requester: str
    department: str
    category: str
    title: str
    impact: str
    urgency: str
    priority: str
    team: str
    response_due_at: datetime
    resolution_due_at: datetime
    now: datetime
    reference: str = ""
    status: str = "New"
    assignee: str | None = None
    first_responded_at: datetime | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    clock_paused_at: datetime | None = None
    events: list[Event] = field(default_factory=list)
    comments: list[Comment] = field(default_factory=list)

    def wait(self, hours: float) -> None:
        """Let this many working hours pass, but at least a minute."""
        amount = timedelta(seconds=max(60, round(hours * 3600)))
        later = add_working_time(self.now, amount, HOLIDAY_DATES)
        if later > SNAPSHOT:
            raise SnapshotReached
        self.now = later

    def record(self, actor: str, event_type: str, old: str | None = None, new: str | None = None):
        self.events.append(Event(self.now, actor, event_type, old, new))

    def assign(self, technician: str, team: str) -> None:
        self.assignee = technician
        self.record(technician, "assigned", None, FULL_NAMES[technician])
        if team != self.team:
            self.record(technician, "team_changed", self.team, team)
            self.team = team
        self.change_status("Assigned")

    def comment(self, author: str, body: str) -> None:
        self.comments.append(Comment(self.now, author, body))
        self.record(author, "replied")
        if author != self.requester and self.first_responded_at is None:
            self.first_responded_at = self.now

    def change_status(self, new_status: str) -> None:
        """The same effects as working.change_status in the app, at an invented time."""
        self.record(self.assignee, "status_changed", self.status, new_status)
        stopped_at = self.clock_paused_at or self.resolved_at
        if stopped_at and new_status != "Closed":
            old_due = self.resolution_due_at
            self.resolution_due_at = due_after_pause(old_due, stopped_at, self.now, HOLIDAY_DATES)
            old_text, new_text = harare_time(old_due), harare_time(self.resolution_due_at)
            if old_text != new_text:
                self.record(self.assignee, "resolution_due_changed", old_text, new_text)

        self.status = new_status
        self.clock_paused_at = self.now if new_status == "Waiting on user" else None
        if new_status == "Closed":
            self.closed_at = self.now
        else:
            self.resolved_at = self.now if new_status == "Resolved" else None


def pick(rng: random.Random, weights: dict) -> str:
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def pick_moment(rng: random.Random, days: list[date], weights: list[float]) -> datetime:
    """Choose when a ticket is logged: mostly in working hours, sometimes not."""
    if rng.random() < OUT_OF_HOURS_SHARE:
        day = FIRST_DAY + timedelta(days=rng.randrange((SNAPSHOT.date() - FIRST_DAY).days))
        hour = rng.choice([6, 7, 17, 18, 19, 20, 21])
    else:
        day = rng.choices(days, weights=weights)[0]
        hour = pick(rng, HOUR_WEIGHTS)
    return datetime.combine(day, time(hour, rng.randrange(60), rng.randrange(60)), HARARE)


def invent_title(rng: random.Random, category: str, department: str, asset_number: int) -> str:
    if category == "Printing":
        if department == "Warehouse" and rng.random() < 0.6:
            return LABEL_PRINTER_JAM
        place = rng.choice(["office", "reception", "upstairs"])
        return f"{department} {place} printer: {rng.choice(PRINTER_FAULTS)}"
    if category == "Network":
        return f"{department} {rng.choice(ROOMS)}: {rng.choice(NETWORK_FAULTS)}"
    if category == "Software":
        return f"{rng.choice(PROGRAMS)} {rng.choice(PROGRAM_FAULTS)}"
    if category == "Email":
        return rng.choice(EMAIL_FAULTS)
    if category == "Access and accounts":
        return f"{rng.choice(PROGRAMS)}: {rng.choice(ACCESS_REQUESTS)}"
    if category == "Hardware":
        return f"{rng.choice(DEVICES)} {asset_number:03d} {rng.choice(DEVICE_FAULTS)}"
    if category == "Security":
        return rng.choice(SECURITY_PROBLEMS)
    return rng.choice(OTHER_REQUESTS)


def invent_request(rng: random.Random, created_at: datetime) -> FakeTicket:
    department = pick(rng, DEPARTMENT_WEIGHTS)
    requester = rng.choice([person for person in REQUESTERS if person.department == department])
    category = pick(rng, CATEGORY_WEIGHTS)
    title = invent_title(rng, category, department, REQUESTERS.index(requester) + 1)
    impact, urgency = pick(rng, IMPACT_WEIGHTS), pick(rng, URGENCY_WEIGHTS)
    if title == LABEL_PRINTER_JAM:
        impact = "One department"  # nobody in the Warehouse can print labels

    priority = work_out_priority(impact, urgency)
    response_due, resolution_due = (
        add_working_time(created_at, timedelta(hours=hours), HOLIDAY_DATES)
        for hours in TARGETS[priority]
    )
    ticket = FakeTicket(
        created_at, requester.email_name, department, category, title, impact, urgency, priority,
        ROUTING_RULES[category], response_due, resolution_due, now=created_at,
    )
    ticket.record(requester.email_name, "created", None, "New")
    return ticket


def live_through(rng: random.Random, ticket: FakeTicket) -> None:
    """Take a ticket from New towards Closed, stopping early if the data stops first."""
    team = ticket.team
    if ticket.category == "Not sure" and rng.random() < 0.5:
        team = rng.choice(sorted(TECHNICIANS))  # sorted by hand to the right team
    technician = rng.choice(TECHNICIANS[team])

    typical = TYPICAL_SHARE_OF_TARGET * TEAM_SLOWNESS[team]
    response_target, resolution_target = TARGETS[ticket.priority]
    # A log-normal spread: most tickets are near typical, and a few take far longer.
    response_hours = response_target * typical * rng.lognormvariate(0, 0.6)
    work_hours = resolution_target * typical * rng.lognormvariate(0, 0.55)

    try:
        share = rng.uniform(0.3, 0.9)
        ticket.wait(response_hours * share)
        ticket.assign(technician, team)
        ticket.wait(response_hours * (1 - share))
        ticket.comment(technician, "Thank you for reporting this. I am looking into it.")
        ticket.wait(rng.uniform(0.05, 0.4))
        ticket.change_status("In progress")

        work_hours = max(work_hours - response_hours, 0.25)
        if rng.random() < WAITING_CHANCE:
            before = work_hours * rng.uniform(0.2, 0.8)
            ticket.wait(before)
            ticket.comment(technician, "Could you send me more detail, please?")
            ticket.change_status("Waiting on user")
            ticket.wait(6 * rng.lognormvariate(0, 0.8))
            ticket.comment(ticket.requester, "Here is the detail you asked for.")
            ticket.change_status("In progress")
            work_hours -= before

        ticket.wait(work_hours)
        ticket.change_status("Resolved")

        if rng.random() < REOPEN_CHANCE[team]:
            ticket.wait(rng.uniform(1, 16))
            ticket.comment(ticket.requester, "Sorry, the problem has come back.")
            ticket.change_status("In progress")
            ticket.wait(resolution_target * rng.uniform(0.1, 0.4))
            ticket.change_status("Resolved")

        ticket.wait(rng.uniform(9, 27))
        ticket.change_status("Closed")
    except SnapshotReached:
        pass


def generate_tickets(how_many: int = HOW_MANY, seed: int = SEED) -> list[FakeTicket]:
    """Return the tickets in the order they were logged, with references."""
    rng = random.Random(seed)
    all_days = [
        FIRST_DAY + timedelta(days=number)
        for number in range((SNAPSHOT.date() - FIRST_DAY).days + 1)
    ]
    days = [day for day in all_days if day.weekday() < 5 and day not in HOLIDAY_DATES]
    weights = [WEEKDAY_WEIGHTS[day.weekday()] for day in days]

    moments = sorted(pick_moment(rng, days, weights) for _ in range(how_many))
    tickets = []
    numbers = {}
    for created_at in moments:
        ticket = invent_request(rng, created_at)
        numbers[created_at.year] = numbers.get(created_at.year, 0) + 1
        ticket.reference = f"HD-{created_at.year}-{numbers[created_at.year]:05d}"
        live_through(rng, ticket)
        tickets.append(ticket)
    return tickets
