"""Show the open issues as lanes: chains of tickets one agent can take in order.

Dependencies are GitHub's native "blocked by" links (AGENTS.md). One `gh` GraphQL
query fetches the open issues, with their board status, assignees, open PRs and
blockers. The lanes are found greedily: the longest chain of open tickets first,
then the longest chain of what's left, and so on, so the first lane is the one that
sets how soon everything can finish.
"""

import argparse
import heapq
import json
import logging
import re
import subprocess
import sys
import textwrap
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

log = logging.getLogger("lanes")

QUERY = """
query($owner: String!, $repo: String!, $endCursor: String) {
  repository(owner: $owner, name: $repo) {
    issues(first: 100, states: OPEN, after: $endCursor) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number
        title
        milestone { title }
        assignees(first: 10) { nodes { login } }
        blockedBy(first: 50) { nodes { number state } }
        projectItems(first: 5) {
          nodes {
            fieldValueByName(name: "Status") {
              ... on ProjectV2ItemFieldSingleSelectValue { name }
            }
          }
        }
        closedByPullRequestsReferences(first: 5, includeClosedPrs: false) {
          nodes { number }
        }
      }
    }
  }
}
"""

# Board columns that mean someone is on the ticket.
ACTIVE_STATUSES = frozenset({"In progress", "In review"})
# A Conventional Commits prefix, dropped from titles to save width.
PREFIX = re.compile(r"^[a-z]+(?:\([^()]*\))?!?: ")
# Keeps a ticket's line readable on a phone.
TITLE_WIDTH = 36
WAVE_WIDTH = 40

ACTIVE, READY, BLOCKED = "▶", "●", "○"


class LanesError(Exception):
    """The issues couldn't be fetched, or their links don't form a graph."""


@dataclass(frozen=True)
class Ticket:
    number: int
    title: str
    milestone: str | None = None
    status: str = ""
    assignees: tuple[str, ...] = ()
    prs: tuple[int, ...] = ()
    blockers: tuple[int, ...] = ()
    """The open issues this one is blocked by."""

    @property
    def active(self) -> bool:
        return self.status in ACTIVE_STATUSES or bool(self.prs or self.assignees)

    @property
    def mark(self) -> str:
        if self.active:
            return ACTIVE
        return BLOCKED if self.blockers else READY


def parse(pages: Sequence[Any]) -> list[Ticket]:
    """Tickets from the pages `gh api graphql --paginate --slurp` returns."""
    tickets = []
    for page in pages:
        for node in page["data"]["repository"]["issues"]["nodes"]:
            statuses = [
                (item.get("fieldValueByName") or {}).get("name")
                for item in node["projectItems"]["nodes"]
            ]
            refs = node["closedByPullRequestsReferences"]["nodes"]
            blockers = node["blockedBy"]["nodes"]
            tickets.append(
                Ticket(
                    number=node["number"],
                    title=node["title"],
                    milestone=(node["milestone"] or {}).get("title"),
                    status=next((s for s in statuses if s), ""),
                    assignees=tuple(a["login"] for a in node["assignees"]["nodes"]),
                    prs=tuple(sorted(pr["number"] for pr in refs)),
                    blockers=tuple(
                        sorted(b["number"] for b in blockers if b["state"] == "OPEN")
                    ),
                )
            )
    return sorted(tickets, key=lambda t: t.number)


@dataclass(frozen=True)
class Graph:
    tickets: dict[int, Ticket]
    order: list[int]
    """Topological: every ticket after its blockers, ties by number."""
    inside: dict[int, tuple[int, ...]]
    """Each ticket's blockers among the tickets shown."""
    dependents: dict[int, tuple[int, ...]]
    depth: dict[int, int]
    """The longest chain of blockers above each ticket."""


def build(tickets: Iterable[Ticket]) -> Graph:
    by_number = {t.number: t for t in tickets}
    inside = {
        n: tuple(b for b in t.blockers if b in by_number) for n, t in by_number.items()
    }
    dependents: dict[int, list[int]] = {n: [] for n in by_number}
    for n, blockers in inside.items():
        for b in blockers:
            dependents[b].append(n)

    waiting = {n: len(blockers) for n, blockers in inside.items()}
    queue = [n for n, count in waiting.items() if count == 0]
    heapq.heapify(queue)
    order = []
    while queue:
        n = heapq.heappop(queue)
        order.append(n)
        for d in dependents[n]:
            waiting[d] -= 1
            if waiting[d] == 0:
                heapq.heappush(queue, d)
    if len(order) != len(by_number):
        stuck = sorted(set(by_number) - set(order))
        raise LanesError(f"the blocked-by links form a cycle among {_numbers(stuck)}")

    depth: dict[int, int] = {}
    for n in order:
        depth[n] = 1 + max((depth[b] for b in inside[n]), default=-1)
    return Graph(
        tickets=by_number,
        order=order,
        inside=inside,
        dependents={n: tuple(sorted(ds)) for n, ds in dependents.items()},
        depth=depth,
    )


def lanes(graph: Graph) -> list[list[int]]:
    """Split the graph into chains, longest first. Ties go to lower numbers."""
    remaining = set(graph.order)
    result = []
    while remaining:
        # For each ticket, the longest chain ending at it, and the ticket before it.
        best: dict[int, tuple[int, int | None]] = {}
        for n in graph.order:
            if n not in remaining:
                continue
            before = [b for b in graph.inside[n] if b in remaining]
            if before:
                prev = max(before, key=lambda b: (best[b][0], -b))
                best[n] = (best[prev][0] + 1, prev)
            else:
                best[n] = (1, None)
        node: int | None = max(best, key=lambda n: (best[n][0], -n))
        chain = []
        while node is not None:
            chain.append(node)
            node = best[node][1]
        chain.reverse()
        result.append(chain)
        remaining -= set(chain)
    return result


def render(tickets: Sequence[Ticket]) -> str:
    if not tickets:
        return "No open issues."
    graph = build(tickets)
    by_number = graph.tickets
    width = max(len(f"#{n}") for n in by_number)

    def row(n: int) -> str:
        t = by_number[n]
        text = f"  {t.mark} {f'#{n}':<{width}} {_short(t.title)}"
        if t.prs:
            text += "  PR " + _numbers(t.prs)
        return text

    def note(text: str) -> str:
        return " " * (5 + width) + text

    marks = [t.mark for t in by_number.values()]
    out = [
        (
            f"{len(marks)} open · {marks.count(READY)} ready · "
            f"{marks.count(ACTIVE)} in progress · {marks.count(BLOCKED)} blocked"
        ),
        f"{ACTIVE} in progress  {READY} ready  {BLOCKED} blocked",
        "",
        "Ready to start",
    ]
    ready = [n for n in graph.order if by_number[n].mark == READY]
    out += [row(n) for n in ready] or ["  none"]

    out += ["", "Lanes: one agent each, top to bottom"]
    singles = []
    count = 0
    for chain in lanes(graph):
        first = by_number[chain[0]]
        if (
            len(chain) == 1
            and not first.blockers
            and not graph.dependents[first.number]
        ):
            singles.append(first.number)
            continue
        count += 1
        tickets_word = "ticket" if len(chain) == 1 else "tickets"
        header = f"Lane {count} · {len(chain)} {tickets_word}"
        if first.blockers:
            header += f" · after {_numbers(first.blockers)}"
        out.append(header)
        for prev, n in zip([None, *chain], chain, strict=False):
            out.append(row(n))
            others = [b for b in by_number[n].blockers if b != prev]
            if prev is not None and others:
                out.append(note(f"also after {_numbers(others)}"))
    if singles:
        out.append("Single tickets, nothing waits on them")
        out += [row(n) for n in singles]

    out += ["", "Waves: what can run at the same time (wave · count)"]
    for level in range(max(graph.depth.values()) + 1):
        wave = [n for n in sorted(by_number) if graph.depth[n] == level]
        label = f"{level + 1:>2} · {len(wave):>2}  "
        items = " ".join(f"{n}{ACTIVE if by_number[n].active else ''}" for n in wave)
        out += textwrap.wrap(
            items,
            width=WAVE_WIDTH,
            initial_indent=label,
            subsequent_indent=" " * len(label),
        )

    out += ["", "Dependency tree (+ marks other blockers)"]
    out += _tree(graph)
    return "\n".join(out)


def _tree(graph: Graph) -> list[str]:
    """Each ticket sits under its deepest blocker. Tickets with no links are left out."""
    by_number = graph.tickets
    parent = {
        n: max(blockers, key=lambda b: (graph.depth[b], -b))
        for n, blockers in graph.inside.items()
        if blockers
    }
    children: dict[int, list[int]] = {n: [] for n in by_number}
    for n in sorted(parent):
        children[parent[n]].append(n)

    def label(n: int) -> str:
        t = by_number[n]
        others = [b for b in t.blockers if b != parent.get(n)]
        return f"{n}{t.mark}" + "".join(f" +{b}" for b in others)

    lines = []

    def walk(n: int, prefix: str, last: bool) -> None:
        lines.append(prefix + ("└ " if last else "├ ") + label(n))
        below = prefix + ("  " if last else "│ ")
        for i, child in enumerate(children[n]):
            walk(child, below, i == len(children[n]) - 1)

    for n in graph.order:
        linked = by_number[n].blockers or graph.dependents[n]
        if n not in parent and linked:
            lines.append(label(n))
            for i, child in enumerate(children[n]):
                walk(child, "", i == len(children[n]) - 1)
    return lines or ["  none"]


def _short(title: str) -> str:
    text = PREFIX.sub("", title)
    return text if len(text) <= TITLE_WIDTH else text[: TITLE_WIDTH - 1].rstrip() + "…"


def _numbers(numbers: Iterable[int]) -> str:
    return " ".join(f"#{n}" for n in numbers)


def fetch() -> list[Any]:
    """The open issues of the current directory's GitHub repo, through `gh`."""
    result = subprocess.run(
        [
            "gh",
            "api",
            "graphql",
            "--paginate",
            "--slurp",
            "-F",
            "owner={owner}",
            "-F",
            "repo={repo}",
            "-f",
            f"query={QUERY}",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise LanesError(f"gh: {result.stderr.strip()}")
    pages: list[Any] = json.loads(result.stdout)
    return pages


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
    parser = argparse.ArgumentParser(
        prog="lanes",
        description=(
            "Show the open issues as lanes: chains of tickets one agent can take "
            "in order, from GitHub's blocked-by links. Needs gh, logged in."
        ),
    )
    parser.add_argument("--milestone", help="only this milestone's issues, e.g. v0.1")
    args = parser.parse_args(argv)

    try:
        tickets = parse(fetch())
        if args.milestone:
            tickets = [t for t in tickets if t.milestone == args.milestone]
        print(render(tickets))
    except LanesError as error:
        log.error("%s", error)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
