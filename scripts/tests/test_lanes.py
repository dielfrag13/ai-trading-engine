from typing import Any

import pytest

from trading_scripts import lanes
from trading_scripts.lanes import LanesError, Ticket, build, parse, render


def node(
    number: int,
    title: str,
    *,
    blockers: dict[int, str] | None = None,
    status: str | None = None,
    prs: tuple[int, ...] = (),
    assignees: tuple[str, ...] = (),
    milestone: str | None = "v0.1",
) -> dict[str, Any]:
    """One issue, shaped like the GraphQL query's answer."""
    return {
        "number": number,
        "title": title,
        "milestone": {"title": milestone} if milestone else None,
        "assignees": {"nodes": [{"login": a} for a in assignees]},
        "blockedBy": {
            "nodes": [{"number": n, "state": s} for n, s in (blockers or {}).items()]
        },
        "projectItems": {
            "nodes": [{"fieldValueByName": {"name": status} if status else None}]
        },
        "closedByPullRequestsReferences": {"nodes": [{"number": n} for n in prs]},
    }


def pages(*nodes: dict[str, Any]) -> list[Any]:
    return [{"data": {"repository": {"issues": {"nodes": list(nodes)}}}}]


EXAMPLE = pages(
    node(1, "build: scaffold the build", status="In progress", prs=(10,)),
    node(2, "feat(engine/core): the core types", blockers={1: "OPEN"}),
    node(3, "feat(engine/core): the event bus", blockers={2: "OPEN"}),
    node(4, "feat(engine/brokers): the broker", blockers={2: "OPEN", 8: "OPEN"}),
    node(5, "feat(engine/app): the app", blockers={3: "OPEN", 4: "OPEN"}),
    node(6, "docs: write notes", blockers={9: "CLOSED"}),
    node(8, "chore: a tool"),
)


def test_parse_keeps_open_blockers_and_the_board_status() -> None:
    [ticket] = parse(
        pages(
            node(
                7,
                "feat: x",
                blockers={3: "OPEN", 2: "CLOSED", 1: "OPEN"},
                status="Ready",
                milestone=None,
            )
        )
    )
    assert ticket == Ticket(number=7, title="feat: x", status="Ready", blockers=(1, 3))


@pytest.mark.parametrize(
    ("ticket", "mark"),
    [
        (Ticket(1, "t"), "●"),
        (Ticket(1, "t", blockers=(2,)), "○"),
        (Ticket(1, "t", status="In progress", blockers=(2,)), "▶"),
        (Ticket(1, "t", status="In review"), "▶"),
        (Ticket(1, "t", prs=(5,)), "▶"),
        (Ticket(1, "t", assignees=("someone",)), "▶"),
        (Ticket(1, "t", status="Ready"), "●"),
    ],
)
def test_mark(ticket: Ticket, mark: str) -> None:
    assert ticket.mark == mark


def test_lanes_take_the_longest_chain_first() -> None:
    graph = build(parse(EXAMPLE))
    assert lanes.lanes(graph) == [[1, 2, 3, 5], [8, 4], [6]]
    assert graph.depth == {1: 0, 2: 1, 3: 2, 4: 2, 5: 3, 6: 0, 8: 0}


def test_a_cycle_is_an_error() -> None:
    tickets = [Ticket(1, "a", blockers=(2,)), Ticket(2, "b", blockers=(1,))]
    with pytest.raises(LanesError, match="cycle among #1 #2"):
        build(tickets)


EXAMPLE_OUTPUT = [
    "7 open · 2 ready · 1 in progress · 4 blocked",
    "▶ in progress  ● ready  ○ blocked",
    "",
    "Ready to start",
    "  ● #6 write notes",
    "  ● #8 a tool",
    "",
    "Lanes: one agent each, top to bottom",
    "Lane 1 · 4 tickets",
    "  ▶ #1 scaffold the build  PR #10",
    "  ○ #2 the core types",
    "  ○ #3 the event bus",
    "  ○ #5 the app",
    "       also after #4",
    "Lane 2 · 2 tickets",
    "  ● #8 a tool",
    "  ○ #4 the broker",
    "       also after #2",
    "Single tickets, nothing waits on them",
    "  ● #6 write notes",
    "",
    "Waves: what can run at the same time (wave · count)",
    " 1 ·  3  1▶ 6 8",
    " 2 ·  1  2",
    " 3 ·  2  3 4",
    " 4 ·  1  5",
    "",
    "Dependency tree (+ marks other blockers)",
    "1▶",
    "└ 2○",
    "  ├ 3○",
    "  │ └ 5○ +4",
    "  └ 4○ +8",
    "8●",
]


def test_render() -> None:
    assert render(parse(EXAMPLE)) == "\n".join(EXAMPLE_OUTPUT)


def test_render_shortens_long_titles() -> None:
    text = render([Ticket(1, "feat(engine): " + "word " * 20)])
    assert "  ● #1 word word word word word word word…" in text


def test_render_with_no_issues() -> None:
    assert render([]) == "No open issues."


def test_main_filters_by_milestone(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        lanes,
        "fetch",
        lambda: pages(
            node(1, "feat: first", milestone="v0.1"),
            node(2, "feat: second", blockers={1: "OPEN"}, milestone="v0.2"),
        ),
    )
    assert lanes.main(["--milestone", "v0.2"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("1 open · 0 ready · 0 in progress · 1 blocked\n")
    assert "Lane 1 · 1 ticket · after #1\n  ○ #2 second\n" in out


def test_main_reports_a_failed_fetch(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> list[Any]:
        raise LanesError("gh: not logged in")

    monkeypatch.setattr(lanes, "fetch", fail)
    assert lanes.main([]) == 2
