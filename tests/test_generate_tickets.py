"""The generated year must be repeatable, obey the app's rules and hold the planned patterns."""

from collections import Counter

import pytest

from app.services.deadlines import HARARE
from app.services.routing import work_out_priority
from app.services.working import NEXT_STATUSES
from scripts.build_demo_data import check_demo_database
from scripts.generate_tickets import (
    FIRST_DAY,
    HOLIDAY_DATES,
    LABEL_PRINTER_JAM,
    SNAPSHOT,
    generate_tickets,
)


@pytest.fixture(scope="module")
def tickets():
    return generate_tickets()


def test_same_seed_gives_the_same_tickets(tickets):
    assert generate_tickets() == tickets
    assert generate_tickets(how_many=50, seed=1) != generate_tickets(how_many=50, seed=2)


def test_references_are_in_order_without_gaps(tickets):
    assert len(tickets) == 2000
    for year in (2025, 2026):
        numbers = [int(t.reference[-5:]) for t in tickets if t.created_at.year == year]
        assert numbers == list(range(1, len(numbers) + 1))


def test_nothing_happens_outside_the_period(tickets):
    for ticket in tickets:
        moments = [event.at for event in ticket.events]
        assert ticket.created_at.astimezone(HARARE).date() >= FIRST_DAY
        assert moments == sorted(moments)
        assert moments[-1] <= SNAPSHOT


def test_every_status_change_is_one_the_app_allows(tickets):
    for ticket in tickets:
        status = "New"
        for event in ticket.events:
            if event.event_type == "status_changed":
                assert event.old_value == status
                allowed = ["Assigned"] if status == "New" else NEXT_STATUSES[status]
                assert event.new_value in allowed
                status = event.new_value
        assert status == ticket.status


def test_priority_follows_the_table(tickets):
    assert all(t.priority == work_out_priority(t.impact, t.urgency) for t in tickets)


def test_planned_patterns_are_there(tickets):
    weekdays = Counter(t.created_at.astimezone(HARARE).weekday() for t in tickets)
    assert weekdays.most_common(1)[0][0] == 0  # Monday

    titles = Counter(t.title for t in tickets)
    assert titles.most_common(1)[0][0] == LABEL_PRINTER_JAM

    def share_late(team):
        done = [t for t in tickets if t.team == team and t.resolved_at]
        return sum(t.resolved_at > t.resolution_due_at for t in done) / len(done)

    others = ["Service Desk", "Infrastructure", "Security and Access"]
    assert share_late("Applications") > 2 * max(share_late(team) for team in others)


def test_few_tickets_are_logged_on_holidays(tickets):
    on_holidays = [t for t in tickets if t.created_at.astimezone(HARARE).date() in HOLIDAY_DATES]
    assert len(on_holidays) < 20


@pytest.mark.parametrize("name", ["helpdesk_dev", "helpdesk_test", "", "demo"])
def test_only_a_demo_database_can_be_emptied(name):
    with pytest.raises(RuntimeError, match="Refusing"):
        check_demo_database(name)
