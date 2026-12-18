from collections.abc import Iterable, Iterator, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import Field

from .models import (
    Active,
    Ask,
    Checked,
    Closed,
    Complete,
    Evidence,
    Free,
    Gap,
    Goal,
    Handoff,
    Idle,
    Interval,
    Model,
    NotSeen,
    Open,
    Profile,
    Request,
    Rhythm,
    Task,
    Unknown,
    Unverified,
)

MINUTE = timedelta(minutes=1)


class WorkScope(Model):
    profile_id: str
    zone: str
    now: datetime
    local_date: date
    is_workday: bool
    query_bounds: Interval
    work: Interval
    morning: Interval
    next_morning: datetime
    slack_id: str | None
    github_login: str | None
    channels: list[str]
    repos: list[str]
    calendars: list[str]
    live_configured: bool
    coding_minutes: int
    coding_buffer_minutes: int
    pomodoro: Rhythm


def scope(profile: Profile, now: datetime) -> WorkScope:
    if now.tzinfo is None:
        raise ValueError("the clock requires a time zone")
    zone = ZoneInfo(profile.zone)
    local = now.astimezone(zone)
    today = local.date()

    def working(day: date) -> bool:
        return day.isoweekday() in profile.workdays and day not in profile.holidays

    def adjacent(step: int) -> date:
        day = today + timedelta(days=step)
        while not working(day):
            day += timedelta(days=step)
        return day

    start = datetime.combine(today, profile.work_start, zone)
    morning_end = min(profile.morning_end, time(12))
    return WorkScope(
        profile_id=profile.profile_id,
        zone=profile.zone,
        now=local,
        local_date=today,
        is_workday=working(today),
        query_bounds=Interval(
            start=datetime.combine(adjacent(-1), time.min, zone), end=local
        ),
        work=Interval(start=start, end=datetime.combine(today, profile.work_end, zone)),
        morning=Interval(start=start, end=datetime.combine(today, morning_end, zone)),
        next_morning=datetime.combine(adjacent(1), profile.work_start, zone),
        slack_id=profile.slack_id,
        github_login=profile.github_login,
        channels=profile.channels,
        repos=profile.repos,
        calendars=profile.calendars,
        live_configured=bool(profile.channels or profile.repos or profile.calendars),
        coding_minutes=profile.coding_minutes,
        coding_buffer_minutes=profile.coding_buffer_minutes,
        pomodoro=profile.pomodoro,
    )


def business_days(profile: Profile, asked: date, today: date) -> int:
    weekdays = set(profile.workdays)
    weeks, tail = divmod((today - asked).days, 7)
    partial = sum(
        (asked + timedelta(days=i + 1)).isoweekday() in weekdays for i in range(tail)
    )
    holidays = sum(
        asked < d <= today and d.isoweekday() in weekdays for d in set(profile.holidays)
    )
    return weeks * len(weekdays) + partial - holidays


class Allocation(Task):
    fits: int
    carry: int
    breaks: list[int]
    requested_focus_minutes: int
    requested_reserved_minutes: int
    focus_minutes: int
    reserved_minutes: int
    missing_break_minutes: int = 0


def break_minutes(rhythm: Rhythm, session: int) -> int:
    if session % rhythm.sessions_per_set == 0:
        return rhythm.long_break_minutes
    return rhythm.short_break_minutes


def allocate(
    rhythm: Rhythm, completed: int, tasks: list[Task], window: int | None
) -> list[Allocation]:
    if not 0 <= completed < rhythm.sessions_per_set:
        raise ValueError(
            "completed_in_set must be between zero and sessions_per_set minus one"
        )
    focus = rhythm.focus_minutes
    remaining = window
    result = []
    for task in tasks:
        breaks = [
            break_minutes(rhythm, completed + i) for i in range(1, task.sessions + 1)
        ]
        completed += task.sessions
        fits = reserved = missing = 0
        for rest in breaks:
            cost = focus + rest
            if remaining is not None:
                if cost > remaining:
                    if remaining >= focus:
                        missing = cost - remaining
                    remaining = 0
                    break
                remaining -= cost
            fits += 1
            reserved += cost
        result.append(
            Allocation(
                **task.model_dump(),
                fits=fits,
                carry=task.sessions - fits,
                breaks=breaks,
                requested_focus_minutes=task.sessions * focus,
                requested_reserved_minutes=task.sessions * focus + sum(breaks),
                focus_minutes=fits * focus,
                reserved_minutes=reserved,
                missing_break_minutes=missing,
            )
        )
    return result


class NoWindow(Model):
    kind: Literal["no_window"] = "no_window"
    reason: str
    morning_full: bool = Field(default=False, exclude=True)


class Window(Interval):
    kind: Literal["proposed", "active"]
    minutes: int


def review_cutoff(day: WorkScope, goal: Goal | None) -> datetime:
    stop = day.morning.end.astimezone(UTC)
    if goal and goal.agreed_by and goal.agreed_by > day.now:
        stop = min(stop, goal.agreed_by.astimezone(UTC))
    return stop


def openings(
    start: datetime,
    end: datetime,
    availability: Checked | Free,
    buffer: timedelta,
) -> Iterator[tuple[datetime, datetime]]:
    if isinstance(availability, Free):
        start = max(start, availability.start.astimezone(UTC))
        end = min(end, availability.end.astimezone(UTC))
    else:
        for event in sorted(availability.busy, key=lambda e: e.start.astimezone(UTC)):
            left = min(end, event.start.astimezone(UTC) - buffer)
            if left > start:
                yield start, left
            start = max(start, event.end.astimezone(UTC) + buffer)
            if start >= end:
                return
    if start < end:
        yield start, end


def first_gap(
    day: WorkScope,
    availability: Checked | Free | Unknown,
    minutes: int | None,
    coding: bool,
    *,
    completed: int = 0,
    tasks: Sequence[Task] = (),
    goal: Goal | None = None,
) -> Window | NoWindow:
    if not day.is_workday:
        return NoWindow(reason="Not a workday")
    if isinstance(availability, Unknown):
        return NoWindow(reason=availability.reason)
    start = max(day.work.start.astimezone(UTC), day.now.astimezone(UTC))
    end = day.work.end.astimezone(UTC) if coding else review_cutoff(day, goal)
    buffer = MINUTE * day.coding_buffer_minutes if coding else timedelta()
    strict = coding and (minutes is not None or not tasks)
    if strict:
        target = cap = minutes or day.coding_minutes
    else:
        sessions = sum(t.sessions for t in tasks) if coding else 1
        target = sum(
            day.pomodoro.focus_minutes + break_minutes(day.pomodoro, completed + i)
            for i in range(1, sessions + 1)
        )
        cap = max(day.coding_minutes, target) if coding else min(minutes or 60, 60)
        target = min(target, cap)

    best = None
    for left, right in openings(start, end, availability, buffer):
        length = (right - left) // MINUTE
        if length < 1 or (strict and length < target):
            continue
        if best is None or length > best.minutes:
            stop = min(right, left + cap * MINUTE)
            best = Window(
                kind="proposed",
                start=left.astimezone(day.now.tzinfo),
                end=stop.astimezone(day.now.tzinfo),
                minutes=(stop - left) // MINUTE,
            )
        if length >= target:
            break
    if best:
        return best
    if coding:
        return NoWindow(reason="No continuous focus window")
    return NoWindow(reason="No free morning window", morning_full=True)


def ask_times(asks: Iterable[Ask]) -> Iterator[datetime]:
    for ask in asks:
        if ask.at:
            yield ask.at
        for signal in (ask.reply, ask.resolved):
            if isinstance(signal, Evidence):
                yield signal.at


def history(day: WorkScope, request: Request) -> Handoff | None:
    prior = request.prior
    confirmed = request.first_today and not request.child
    initial = Idle(status="unused" if confirmed else "unverified")
    if prior is None:
        return Handoff(
            version=1,
            profile_id=day.profile_id,
            work_date=day.local_date,
            batch=initial,
        )
    if prior.profile_id != day.profile_id or prior.work_date > day.local_date:
        return None
    observations = [
        *prior.checkpoints.values(),
        *(f.at for f in prior.feedback.values()),
        *(w.at for w in prior.withdrawn.values()),
        *ask_times(prior.open_items.values()),
    ]
    if any(
        t > day.now or t.astimezone(day.now.tzinfo).date() > prior.work_date
        for t in observations
    ):
        return None
    batch = prior.batch
    if isinstance(batch, Active):
        times = [batch.start, batch.stop]
        if not all(
            key in prior.open_items and prior.open_items[key].pr
            for key in batch.eligible
        ):
            return None
    elif isinstance(batch, Closed):
        times = [batch.stopped_at]
    else:
        times = []
    if any(t.astimezone(day.now.tzinfo).date() != prior.work_date for t in times):
        return None
    if prior.work_date < day.local_date:
        return prior.model_copy(
            update={
                "work_date": day.local_date,
                "completed_in_set": None,
                "verified": {},
                "batch": initial,
            }
        )
    if times and (
        not day.is_workday
        or times[0].astimezone(UTC) > day.now.astimezone(UTC)
        or times[0] < day.morning.start
        or times[0] > day.morning.end
    ):
        return None
    if isinstance(batch, Idle) and confirmed:
        return prior.model_copy(update={"batch": initial})
    return prior


def merge_ask(original: Ask, update: Ask) -> Ask:
    if original.at and update.at and update.at < original.at:
        original, update = update, original
    links = dict.fromkeys([*original.links, update.ref, *update.links])
    links.pop(original.ref, None)
    reply = original.reply
    if not isinstance(reply, Evidence):
        reply = update.reply or reply
    audience = "personal" if update.audience == "personal" else original.audience
    return original.model_copy(
        update={
            "links": list(links),
            "at": original.at or (update.at if original.ref == update.ref else None),
            "audience": audience,
            "reply": reply,
            "owner": update.owner or original.owner,
            "requested_by": update.requested_by or original.requested_by,
            "agreed_by": update.agreed_by or original.agreed_by,
            "blocker": update.blocker or original.blocker,
        }
    )


def latest_feedback(pr: Open, login: str, prior: Evidence | None) -> Evidence | None:
    mine = [r for r in pr.reviews if r.reviewer.casefold() == login]
    submitted = [
        Evidence(ref=r.id, at=r.at)
        for r in mine
        if r.state in ("approved", "changes_requested")
        or (r.state == "commented" and r.substantive)
    ]
    if prior and all(r.id != prior.ref for r in mine):
        submitted.append(prior)
    return max(submitted, key=lambda entry: (entry.at, entry.ref), default=None)


def pending_key(ask: Ask) -> str:
    return f"{ask.pr}?{ask.ref}"


def reconcile(
    day: WorkScope, request: Request, prior: Handoff
) -> tuple[Handoff, dict[str, str]]:
    verified = prior.verified.copy()
    feedback = prior.feedback.copy()
    withdrawn = prior.withdrawn.copy()
    gaps = prior.gaps.copy()
    checkpoints = prior.checkpoints.copy()
    mine = day.github_login.casefold() if day.github_login else None
    assigned = set()
    for source, read in request.coverage.items():
        if isinstance(read, Gap):
            gaps[source] = read.gap
            verified.pop(source, None)
        elif not isinstance(request.prs.get(source), Unverified) and (
            source not in checkpoints or read.through >= checkpoints[source]
        ):
            checkpoints[source] = read.through
            gaps.pop(source, None)
    for pr, state in request.prs.items():
        if isinstance(state, Unverified) or isinstance(request.coverage.get(pr), Gap):
            verified.pop(pr, None)
            if isinstance(state, Unverified):
                gaps[pr] = state.reason
            continue
        gaps.pop(pr, None)
        if state.status in ("open", "draft"):
            verified[pr] = state.status
        if isinstance(state, Open) and mine is not None:
            if any(user.casefold() == mine for user in state.reviewers):
                assigned.add(pr)
            last = latest_feedback(state, mine, feedback.get(pr))
            if last:
                feedback[pr] = last
            else:
                feedback.pop(pr, None)

    items: dict[str, Ask] = {}
    resolved: dict[str, str] = {}
    incoming = sorted(request.asks, key=lambda a: a.at or day.now)
    for old_key, ask in [*prior.open_items.items(), *((None, a) for a in incoming)]:
        pr = ask.pr
        identity = pr or f"{ask.ref} | {ask.action}"
        key = old_key or identity
        proof = withdrawn.get(identity)
        if proof and (ask.at is None or ask.at <= proof.at) and not ask.resolved:
            continue
        if pr:
            state = request.prs.get(pr)
            if state and state.status in ("merged", "closed") and pr not in gaps:
                resolved[key] = state.status
                continue
            if pr in assigned:
                ask = ask.model_copy(update={"audience": "personal"})
            last = feedback.get(pr)
            if last and ask.at and ask.at <= last.at:
                resolved[key] = last.ref
                continue
            if ask.rerequest:
                key = f"{pr}@{last.ref}" if last else pending_key(ask)
                if key in items and items[key].ref != ask.ref:
                    key = pending_key(ask)
            elif last:
                round_key = f"{pr}@{last.ref}"
                if round_key in items:
                    key = round_key
                elif ask.at:
                    continue
                else:
                    verified.pop(pr, None)
                    gaps[pr] = "Unknown ask time relative to submitted feedback"
        if ask.resolved:
            if not proof or ask.resolved.at > proof.at:
                withdrawn[identity] = ask.resolved
            items.pop(key, None)
            resolved[key] = ask.resolved.ref
        elif ask.audience != "fyi" and key not in resolved:
            items[key] = merge_ask(items[key], ask) if key in items else ask
    for ask in items.values():
        if ask.pr and ask.pr not in verified:
            gaps.setdefault(ask.pr, "PR status not checked")
    open_prs = {a.pr for a in items.values()}
    goal = request.goal or prior.goal
    if request.goal and prior.goal and request.goal.name == prior.goal.name:
        goal = prior.goal.model_copy(update=request.goal.model_dump(exclude_unset=True))
    progress = request.completed_in_set
    if progress is None:
        progress = prior.completed_in_set
    state = prior.model_copy(
        update={
            "open_items": items,
            "verified": {
                pr: status for pr, status in verified.items() if pr in open_prs
            },
            "feedback": feedback,
            "withdrawn": withdrawn,
            "checkpoints": checkpoints,
            "gaps": gaps,
            "goal": goal,
            "cue": request.cue or prior.cue,
            "completed_in_set": progress,
        }
    )
    return state, resolved


def validate_observations(now: datetime, request: Request) -> None:
    observed = list(ask_times(request.asks))
    observed.extend(
        review.at
        for pr in request.prs.values()
        if isinstance(pr, Open)
        for review in pr.reviews
    )
    observed.extend(
        c.through for c in request.coverage.values() if isinstance(c, Complete)
    )
    if any(stamp > now for stamp in observed):
        raise ValueError("observations and checkpoints cannot be in the future")


class Queue(Model):
    ordered: list[str]
    deferred: list[str] = Field(default_factory=list)
    shared: list[str]
    uncertain: list[str]
    drafts: list[str]
    other: list[str]
    resolved: dict[str, str]
    business_days: dict[str, int | None]
    needs_reply: list[str]
    at_risk: list[str]
    before_check_in: list[str]


def rank(
    profile: Profile,
    day: WorkScope,
    state: Handoff,
    request: Request,
    resolved: dict[str, str],
) -> Queue:
    ready, shared, uncertain, drafts, other, replies = [], [], [], [], [], []
    ages = {}
    risk = {}
    for key, ask in state.open_items.items():
        if ask.audience == "team":
            shared.append(key)
            continue
        if ask.audience == "unclear":
            uncertain.append(key)
            continue
        deadlines = [
            ask.agreed_by,
            (ask.requested_by or day.now) if ask.blocker else None,
        ]
        urgent = [d for d in deadlines if d and d < day.next_morning]
        if urgent:
            risk[key] = min(urgent)
        if ask.pr:
            asked = ask.at.astimezone(day.now.tzinfo).date() if ask.at else None
            ages[key] = business_days(profile, asked, day.local_date) if asked else None
            status = state.verified.get(ask.pr)
            if status is None or key == pending_key(ask):
                uncertain.append(key)
                continue
            if status == "draft":
                drafts.append(key)
                continue
            ready.append(key)
        else:
            other.append(key)
        if isinstance(ask.reply, NotSeen) and ask.ref not in state.gaps:
            replies.append(key)

    def priority(key: str):
        ask = state.open_items[key]
        return (
            key not in risk,
            risk.get(key, day.next_morning),
            ask.at is None,
            ask.at or day.now,
            key,
        )

    at_risk = sorted(risk, key=priority)
    return Queue(
        ordered=sorted(ready, key=priority),
        shared=shared,
        uncertain=uncertain,
        drafts=drafts,
        other=other,
        resolved=resolved,
        business_days=ages,
        needs_reply=replies,
        at_risk=at_risk,
        before_check_in=[
            k
            for k in at_risk
            if request.next_check_in and risk[k] <= request.next_check_in
        ],
    )


def refresh(day: WorkScope, request: Request, state: Handoff) -> Active | Closed | Idle:
    batch = state.batch
    if not isinstance(batch, Active):
        return batch
    drafts = {pr for pr, status in state.verified.items() if status == "draft"}
    eligible = [
        k
        for k in batch.eligible
        if k in state.open_items and state.open_items[k].pr not in drafts
    ]
    start = batch.start.astimezone(UTC)
    stop = min(batch.stop.astimezone(UTC), review_cutoff(day, state.goal))
    now = day.now.astimezone(UTC)
    if isinstance(request.availability, Checked):
        for event in request.availability.busy:
            if event.end > start and event.start < stop:
                stop = max(start, event.start.astimezone(UTC))
    elif isinstance(request.availability, Free) and request.availability.start <= now:
        stop = min(stop, max(start, request.availability.end.astimezone(UTC)))
    if not request.child and request.intent in ("start", "resume") and request.minutes:
        stop = min(stop, now + request.minutes * MINUTE)
    if (
        not eligible
        or now >= stop
        or (request.intent == "finish" and not request.child)
    ):
        return Closed(
            status="closed", stopped_at=min(now, stop).astimezone(day.now.tzinfo)
        )
    return Active(
        status="active",
        start=batch.start,
        stop=stop.astimezone(day.now.tzinfo),
        eligible=eligible,
    )


def timing(
    day: WorkScope, request: Request, state: Handoff, ordered: list[str]
) -> Window | NoWindow | None:
    batch = state.batch
    if request.intent == "budget":
        return None
    if request.intent == "focus":
        return first_gap(
            day,
            request.availability,
            request.minutes,
            coding=True,
            completed=state.completed_in_set or 0,
            tasks=request.tasks,
        )
    if isinstance(batch, Active):
        remaining = (batch.stop.astimezone(UTC) - day.now.astimezone(UTC)) // MINUTE
        return Window(kind="active", start=day.now, end=batch.stop, minutes=remaining)
    if isinstance(batch, Closed):
        return NoWindow(reason="Today's PR batch is closed")
    if request.intent not in ("start", "preview"):
        return NoWindow(reason="No active PR batch")
    if not ordered:
        return NoWindow(reason="No verified personal PRs ready")
    if request.intent == "start" and not request.child and batch.status == "unverified":
        return NoWindow(
            reason="Recover today's handoff or confirm the morning is unused"
        )
    return first_gap(
        day,
        request.availability,
        request.minutes,
        coding=False,
        completed=state.completed_in_set or 0,
        goal=state.goal,
    )


def queue_task(rhythm: Rhythm, completed: int, minutes: int) -> Task:
    sessions = 0
    while minutes >= rhythm.focus_minutes:
        sessions += 1
        minutes -= rhythm.focus_minutes + break_minutes(rhythm, completed + sessions)
    return Task(name="PR queue", sessions=max(1, sessions), suggested=True)


class Result(Queue):
    timing: Window | NoWindow | None
    completed_in_set: int
    fresh_assumed: bool
    allocations: list[Allocation]
    spare_minutes: int | None
    goal_at_risk: bool
    gaps: dict[str, str]
    handoff: Handoff | None


def decide(profile: Profile, now: datetime, request: Request) -> Result:
    day = scope(profile, now)
    validate_observations(day.now, request)
    prior = history(day, request)
    inconsistent = prior is None
    if prior is None:
        prior = Handoff(
            version=1,
            profile_id=day.profile_id,
            work_date=day.local_date,
            batch=Idle(status="unverified"),
        )
    state, resolved = reconcile(day, request, prior)
    queue = rank(profile, day, state, request, resolved)
    batch = refresh(day, request, state)
    state = state.model_copy(update={"batch": batch})
    if isinstance(request.availability, Checked):
        for source in ["calendar", *day.calendars]:
            if source in state.gaps:
                missing = Unknown(kind="unknown", reason=state.gaps[source])
                request = request.model_copy(update={"availability": missing})
                break
    when = timing(day, request, state, queue.ordered)
    if (
        request.intent == "start"
        and not request.child
        and isinstance(batch, Idle)
        and isinstance(when, Window)
        and when.start.astimezone(UTC) == day.now.astimezone(UTC)
    ):
        batch = Active(
            status="active", start=when.start, stop=when.end, eligible=queue.ordered
        )
        state = state.model_copy(update={"batch": batch})
        when = when.model_copy(update={"kind": "active"})

    if isinstance(batch, Active):
        eligible = set(batch.eligible)
        queue = queue.model_copy(
            update={
                "ordered": [key for key in queue.ordered if key in eligible],
                "deferred": [key for key in queue.ordered if key not in eligible],
            }
        )
    elif (
        isinstance(batch, Closed)
        or not day.is_workday
        or day.now >= day.morning.end
        or (isinstance(when, NoWindow) and when.morning_full)
    ):
        queue = queue.model_copy(update={"ordered": [], "deferred": queue.ordered})

    tasks = request.tasks
    completed = state.completed_in_set or 0
    window = request.minutes if when is None else 0
    if isinstance(when, Window):
        window = when.minutes
        if not tasks and request.intent != "focus" and queue.ordered:
            tasks = [queue_task(day.pomodoro, completed, window)]
    allocations = allocate(day.pomodoro, completed, tasks, window)
    spare = (
        window - sum(a.reserved_minutes for a in allocations)
        if window is not None and not isinstance(when, NoWindow)
        else None
    )
    gaps = state.gaps.copy()
    for key, ask in state.open_items.items():
        if ask.rerequest and key == pending_key(ask):
            gaps[key] = "Confirm the preceding review before starting another round"
        if isinstance(ask.reply, Gap):
            gaps[f"reply:{ask.ref}"] = ask.reply.gap
    if inconsistent:
        gaps["history"] = "Inconsistent handoff. Recover the original."
    if isinstance(batch, Active) and isinstance(request.availability, Unknown):
        gaps["calendar"] = request.availability.reason
    return Result(
        **queue.model_dump(),
        timing=when,
        completed_in_set=completed,
        fresh_assumed=state.completed_in_set is None,
        allocations=allocations,
        spare_minutes=spare,
        goal_at_risk=bool(
            queue.at_risk
            and state.goal
            and state.goal.agreed_by
            and state.goal.agreed_by < day.next_morning
        ),
        gaps=gaps,
        handoff=None if request.child or inconsistent else state,
    )
