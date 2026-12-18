import re
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


class Model(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


def convertible(stamp: datetime) -> datetime:
    if not 1 < stamp.year < 9999:
        raise ValueError("timestamp is out of range for time zone conversion")
    return stamp


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Repo = Annotated[str, StringConstraints(pattern=r"^[\w.-]+/[\w.-]+$", to_lower=True)]
PR_PATTERN = r"^[\w.-]+/[\w.-]+#[1-9]\d*$"
PR = Annotated[str, StringConstraints(pattern=PR_PATTERN, to_lower=True)]
Source = Annotated[
    Text, AfterValidator(lambda s: s.lower() if re.fullmatch(PR_PATTERN, s) else s)
]
Minutes = Annotated[int, Field(ge=1, le=1440)]
Day = Annotated[
    date, BeforeValidator(lambda v: date.fromisoformat(v) if isinstance(v, str) else v)
]
Hour = Annotated[
    time, BeforeValidator(lambda v: time.fromisoformat(v) if isinstance(v, str) else v)
]
Stamp = Annotated[
    AwareDatetime,
    BeforeValidator(lambda v: datetime.fromisoformat(v) if isinstance(v, str) else v),
    AfterValidator(convertible),
]


class Rhythm(Model):
    focus_minutes: Minutes = 25
    short_break_minutes: Minutes = 3
    sessions_per_set: int = Field(default=4, ge=1, le=100)
    long_break_minutes: Minutes = 15


class Profile(Model):
    profile_id: Text = "local"
    zone: Text = "UTC"
    workdays: list[Annotated[int, Field(ge=1, le=7)]] = Field(
        default=[1, 2, 3, 4, 5], min_length=1
    )
    holidays: list[Day] = []
    work_start: Hour = time(9)
    morning_end: Hour = time(12)
    work_end: Hour = time(17)
    slack_id: Text | None = None
    github_login: Text | None = None
    channels: list[Text] = []
    repos: list[Repo] = []
    calendars: list[Text] = []
    coding_minutes: Minutes = 90
    coding_buffer_minutes: int = Field(default=10, ge=0, le=1440)
    pomodoro: Rhythm = Rhythm()

    @model_validator(mode="after")
    def check_settings(self) -> Self:
        try:
            ZoneInfo(self.zone)
        except (ValueError, ZoneInfoNotFoundError) as exc:
            raise ValueError("zone must be an IANA time zone") from exc
        if any(t.tzinfo for t in (self.work_start, self.morning_end, self.work_end)):
            raise ValueError("work hours must be local times without an offset")
        if not self.work_start < self.morning_end <= self.work_end:
            raise ValueError("expected work_start < morning_end <= work_end")
        if self.work_start >= time(12):
            raise ValueError("work_start must be before local noon")
        if (self.channels and not self.slack_id) or (
            self.repos and not self.github_login
        ):
            raise ValueError("channels require slack_id and repos require github_login")
        return self


class Interval(Model):
    start: Stamp
    end: Stamp

    @model_validator(mode="after")
    def check_order(self) -> Self:
        if self.end.astimezone(UTC) <= self.start.astimezone(UTC):
            raise ValueError("end must be after start")
        return self


class Checked(Model):
    kind: Literal["checked"]
    busy: list[Interval]


class Free(Interval):
    kind: Literal["free"]


class Unknown(Model):
    kind: Literal["unknown"]
    reason: Text


class Evidence(Model):
    ref: Text
    at: Stamp


class NotSeen(Model):
    checked: Text


class Complete(Model):
    through: Stamp


class Gap(Model):
    gap: Text


class Ask(Model):
    ref: Text
    action: Text
    at: Stamp | None = None
    kind: Literal["pr", "project", "rfc", "other"] = "pr"
    pr: PR | None = None
    audience: Literal["personal", "team", "unclear", "fyi"] = "unclear"
    owner: Text | None = None
    links: list[Text] = []
    rerequest: bool = False
    reply: Evidence | NotSeen | Gap | None = None
    resolved: Evidence | None = None
    requested_by: Stamp | None = None
    agreed_by: Stamp | None = None
    blocker: Text | None = None

    @model_validator(mode="after")
    def check_identity(self) -> Self:
        if (self.kind == "pr") != (self.pr is not None):
            raise ValueError("only a PR ask requires pr in owner/repo#number form")
        if self.rerequest and not (self.pr and self.at):
            raise ValueError("a re-request requires pr and at")
        return self


class Review(Model):
    id: Text
    reviewer: Text
    at: Stamp
    state: Literal["approved", "changes_requested", "commented", "pending", "dismissed"]
    substantive: bool = False


class Open(Model):
    status: Literal["open"]
    head: Text | None = None
    reviewers: list[Text] = []
    reviews: list[Review] = []


class Unverified(Model):
    status: Literal["unknown"]
    reason: Text


class NotReady(Model):
    status: Literal["draft", "closed", "merged"]


class Idle(Model):
    status: Literal["unverified", "unused"]


class Active(Model):
    status: Literal["active"]
    start: Stamp
    stop: Stamp
    eligible: list[Text] = Field(min_length=1)

    @model_validator(mode="after")
    def bounded(self) -> Self:
        elapsed = self.stop.astimezone(UTC) - self.start.astimezone(UTC)
        if not timedelta() < elapsed <= timedelta(hours=1):
            raise ValueError("an active batch must last at most 60 minutes")
        return self


class Closed(Model):
    status: Literal["closed"]
    stopped_at: Stamp


class Goal(Model):
    name: Text
    agreed_by: Stamp | None = None
    last_step: Text | None = None
    next_action: Text | None = None


class Handoff(Model):
    version: int = Field(ge=1, le=1)
    profile_id: Text
    work_date: Day
    batch: Idle | Active | Closed = Field(discriminator="status")
    open_items: dict[Text, Ask] = {}
    verified: dict[PR, Literal["open", "draft"]] = {}
    feedback: dict[PR, Evidence] = {}
    withdrawn: dict[Source, Evidence] = {}
    checkpoints: dict[Source, Stamp] = {}
    gaps: dict[Source, Text] = {}
    goal: Goal | None = None
    cue: Text | None = None
    completed_in_set: int | None = Field(default=None, ge=0)


class Task(Model):
    name: Text
    sessions: int = Field(ge=1, le=100)
    outcomes: list[Text] = []
    suggested: bool = False

    @model_validator(mode="after")
    def check_outcomes(self) -> Self:
        if self.outcomes and len(self.outcomes) != self.sessions:
            raise ValueError("provide one outcome per session")
        return self


class Request(Model):
    intent: Literal[
        "check_in", "preview", "start", "resume", "finish", "focus", "budget"
    ]
    prior: Handoff | None = None
    first_today: bool = False
    child: bool = False
    asks: list[Ask] = []
    prs: dict[
        PR, Annotated[Open | Unverified | NotReady, Field(discriminator="status")]
    ] = {}
    coverage: dict[Source, Complete | Gap] = {}
    availability: Checked | Free | Unknown = Field(
        default=Unknown(kind="unknown", reason="Availability not checked"),
        discriminator="kind",
    )
    minutes: Minutes | None = None
    tasks: list[Task] = []
    completed_in_set: int | None = Field(default=None, ge=0)
    cue: Text | None = None
    goal: Goal | None = None
    next_check_in: Stamp | None = None

    @model_validator(mode="after")
    def check_tasks(self) -> Self:
        if self.intent == "budget" and not self.tasks:
            raise ValueError("a budget requires tasks")
        if self.intent not in ("focus", "budget") and len(self.tasks) > 1:
            raise ValueError("the PR queue has one shared budget")
        return self
