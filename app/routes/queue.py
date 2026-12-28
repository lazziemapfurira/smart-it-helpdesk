"""The ticket queue, for technicians and admins only."""

from fastapi import APIRouter, Request

from app.dependencies import Connection, SupportStaff
from app.services import queue
from app.services.queue import Filters
from app.services.routing import PRIORITIES
from app.services.tickets import list_categories
from app.templating import render

router = APIRouter()


@router.get("/queue")
def show_queue(
    request: Request,
    connection: Connection,
    staff: SupportStaff,
    search: str = "",
    status: str = queue.OPEN,
    category_id: str = "",
    assigned: str = queue.ANYONE,
    priority: str = "",
    team_id: str = "",
):
    categories = list_categories(connection)
    teams = queue.list_teams(connection)
    filters = queue.clean_filters(
        Filters(search, status, category_id, assigned, priority, team_id), categories, teams
    )
    tickets, total = queue.find_tickets(connection, filters, staff.staff_id)
    return render(
        request,
        "queue.html",
        staff,
        tickets=tickets,
        total=total,
        filters=filters,
        # Pairs of (value sent, text shown).
        statuses=[(queue.OPEN, "All open"), *((name, name) for name in queue.STATUSES), (queue.ALL, "All")],
        categories=[("", "All"), *categories],
        priorities=[("", "All"), *((name, name) for name in PRIORITIES)],
        teams=[("", "All"), *teams],
        assignments=[(queue.ANYONE, "Anyone"), (queue.NOBODY, "Nobody yet"), (queue.ME, "Me")],
    )
