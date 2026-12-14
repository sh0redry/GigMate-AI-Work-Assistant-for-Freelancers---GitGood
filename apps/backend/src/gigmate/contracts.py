"""Canonical Pydantic domain models; export their schemas with scripts/export_contracts.py."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, WithJsonSchema, model_validator


def valid_id(value: str) -> str:
    UUID(value)
    return value


def valid_utc(value: str) -> str:
    if not value.endswith("Z") or datetime.fromisoformat(value).tzinfo is None:
        raise ValueError("Use a UTC RFC3339 timestamp ending in Z")
    return value


def valid_date(value: str) -> str:
    date.fromisoformat(value)
    return value


def valid_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except KeyError as exc:
        raise ValueError("Use a known IANA timezone") from exc
    return value


Id = Annotated[str, AfterValidator(valid_id), WithJsonSchema({"type": "string", "format": "uuid"})]
UtcTimestamp = Annotated[
    str,
    AfterValidator(valid_utc),
    WithJsonSchema({"type": "string", "format": "date-time", "pattern": "Z$"}),
]
DateString = Annotated[
    str, AfterValidator(valid_date), WithJsonSchema({"type": "string", "format": "date"})
]
Timezone = Annotated[str, AfterValidator(valid_timezone), Field(min_length=1)]
Positive = Annotated[int, Field(ge=1)]
NonNegative = Annotated[int, Field(ge=0)]
Text = Annotated[str, Field(min_length=1)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class WorkspaceCapabilities(Model):
    """Release gates, not connector permissions or claims of live acceptance."""

    calendar_export: bool = True
    create_order: bool = True
    order_status: bool = True
    address_confirmation: bool = True
    manual_assignment: bool = True
    business_sending: bool = True
    automatic_understanding: bool = False
    business_loop_reviewed: bool = True
    manual_field_editing: bool = True


class ReviewItem(Model):
    model_request_id: str | None = None
    id: Id
    conversation_id: Id
    message_id: Id | None
    context_version: Positive
    current_context_version: Positive
    reason: str
    state: str
    observed_at: UtcTimestamp


class ComponentHealth(Model):
    state: Literal["healthy", "unavailable", "stale", "unknown"]
    observed_at: UtcTimestamp | None


class WahaSetup(Model):
    connection_id: Id
    control_version: Annotated[int, Field(ge=0)]
    enabled: bool
    available: bool
    provider_state: str | None
    provider_observed_at: UtcTimestamp | None
    active_operation_id: Id | None
    last_operation_id: Id | None
    provider_sample_stale: bool


class WahaControlCommand(Model):
    expected_version: Annotated[int, Field(ge=0)]
    action: Literal["connect", "recover", "inspect", "discover"]
    offset: Annotated[int, Field(ge=0, le=10000)] = 0
    limit: Annotated[int, Field(ge=1, le=100)] = 100

    @model_validator(mode="after")
    def discovery_only(self):
        if self.action != "discover" and (self.offset != 0 or self.limit != 100):
            raise ValueError("Pagination only applies to discovery")
        return self


class WahaVersionCommand(Model):
    expected_version: Annotated[int, Field(ge=0)]


class WahaSelectionCommand(WahaVersionCommand):
    selected_ids: Annotated[list[Id], Field(max_length=100)]
    consent: Literal[True]

    @model_validator(mode="before")
    @classmethod
    def explicit_consent(cls, value):
        if isinstance(value, dict) and type(value.get("consent")) is not bool:
            raise ValueError("Explicit boolean consent required")
        return value


class WahaChoice(Model):
    conversation_id: Id | None = None
    id: Id
    label: str
    selected: bool
    expires_at: UtcTimestamp | None
    kind: Literal["direct", "group"] = "direct"


class WahaIssueReviewCommand(Model):
    issue_ids: Annotated[list[Id], Field(min_length=1, max_length=100)]
    confirmed_no_import: Annotated[bool, Field(strict=True)]


class WahaIssueReviewResult(Model):
    reviewed: Annotated[int, Field(ge=1)]


class WahaControlResult(Model):
    id: Id
    connection_id: Id
    action: Literal["connect", "recover", "inspect", "discover"]
    state: Literal[
        "pending", "checking", "running", "succeeded", "failed", "result_unknown", "cancelled"
    ]
    control_version: Annotated[int, Field(ge=0)]
    error_code: str | None
    provider_state: str | None
    provider_observed_at: UtcTimestamp | None
    next_offset: Annotated[int, Field(ge=0)] | None = None


class WahaSyncCommand(WahaVersionCommand):
    chat_ids: Annotated[list[Id], Field(min_length=1, max_length=20)]
    since: UtcTimestamp
    until: UtcTimestamp
    max_records: Annotated[int, Field(ge=1, le=1000)] = 500
    consent: Annotated[bool, Field(strict=True)]
    issue_id: Id | None = None
    source_gap_id: Id | None = None


class WahaSyncResult(Model):
    id: Id
    connection_id: Id
    state: Literal["pending", "running", "succeeded", "failed", "cancelled"]
    chat_ids: list[Id]
    since: UtcTimestamp
    until: UtcTimestamp
    max_records: Annotated[int, Field(ge=1, le=1000)]
    issue_id: Id | None
    source_gap_id: Id | None
    imported: Annotated[int, Field(ge=0)]
    duplicates: Annotated[int, Field(ge=0)]
    skipped: Annotated[int, Field(ge=0)]
    pages: Annotated[int, Field(ge=0)]
    attempts: Annotated[int, Field(ge=0)]
    coverage: Literal["in_progress", "provider_exhausted", "limit_reached", "incomplete"]
    complete_history: Literal[False] = False
    error_code: str | None
    created_at: UtcTimestamp
    updated_at: UtcTimestamp


class WahaTimelineMessage(Model):
    id: Id
    chat_id: Id
    conversation_id: Id
    source_message_id: Id | None
    occurred_at: UtcTimestamp
    observed_at: UtcTimestamp
    origin: Literal["live", "history"]
    evidence: Literal["revision", "snapshot"]
    revision: Positive | None
    direction: Literal["incoming", "outgoing"]
    text: str | None
    revoked: bool
    kind: Literal["text", "image", "audio", "document", "video", "other"]
    mimetype: str | None
    filename: str | None
    sender_id: Id | None
    reply_to_id: Id | None
    attachment_reading: Literal["deferred", "not_applicable"]
    processing_state: str | None
    delivery_status: Literal["unknown", "sent", "delivered", "read"] | None


class WahaSourceGapView(Model):
    id: Id
    chat_id: Id
    observed_at: UtcTimestamp
    state: Literal["needs_lookup", "snapshot_found", "unavailable"]


class ConnectorMetrics(Model):
    rejected: Annotated[int, Field(ge=0)]
    retries: Annotated[int, Field(ge=0)]
    lease_recoveries: Annotated[int, Field(ge=0)]
    expired_leases: Annotated[int, Field(ge=0)]
    oldest_pending_seconds: Annotated[float, Field(ge=0)] | None
    timed_jobs: Annotated[int, Field(ge=0)]
    average_processing_ms: Annotated[float, Field(ge=0)] | None
    maximum_processing_ms: Annotated[int, Field(ge=0)] | None
    average_completion_latency_ms: Annotated[float, Field(ge=0)] | None
    last_error_code: Text | None
    last_rejection_at: UtcTimestamp | None


class RecoveryIssue(Model):
    id: Id
    connection_id: Id
    code: Text
    started_at: UtcTimestamp
    last_seen_at: UtcTimestamp
    recovered_at: UtcTimestamp | None
    acknowledged_at: UtcTimestamp | None
    resolution: Literal["reviewed_no_import", "needs_followup"] | None
    occurrences: Annotated[int, Field(ge=1)]


class ConnectorStatus(Model):
    id: Id
    connector: Literal["waha"]
    state: Literal["unknown", "connected", "connecting", "disconnected", "failed"]
    enabled: bool
    live_connected: bool
    stale: bool
    observed_at: UtcTimestamp | None
    last_sync_at: UtcTimestamp | None
    accepted: Annotated[int, Field(ge=0)]
    duplicates: Annotated[int, Field(ge=0)]
    stale_events: Annotated[int, Field(ge=0)]
    pending_jobs: Annotated[int, Field(ge=0)]
    processing_jobs: Annotated[int, Field(ge=0)]
    failed_jobs: Annotated[int, Field(ge=0)]
    api_health: ComponentHealth
    worker_health: ComponentHealth
    monitor_health: ComponentHealth
    provider_health: ComponentHealth
    pipeline_ready: bool
    review_required: bool
    unresolved_issues: Annotated[int, Field(ge=0)]
    metrics: ConnectorMetrics


class ConnectorReceipt(Model):
    event_id: Id
    duplicate: bool
    context_version: Annotated[int, Field(ge=0)]
    durable_acceptance: Literal[True]
    acceptance_kind: Literal["normalized_event", "observation"] = "normalized_event"


class WorkOrderStatus(StrEnum):
    unclassified = "unclassified"
    pending_confirmation = "pending_confirmation"
    confirmed = "confirmed"
    in_progress = "in_progress"
    waiting_customer = "waiting_customer"
    completed = "completed"
    cancelled = "cancelled"


class FieldStatus(StrEnum):
    missing = "missing"
    proposed = "proposed"
    confirmed = "confirmed"
    needs_review = "needs_review"


class ChangeStatus(StrEnum):
    """A requirement change: like a field status, plus the merchant's rejection."""

    missing = "missing"
    proposed = "proposed"
    confirmed = "confirmed"
    needs_review = "needs_review"
    rejected = "rejected"


class CustomerConfirmation(StrEnum):
    not_requested = "not_requested"
    pending = "pending"
    confirmed = "confirmed"
    ambiguous = "ambiguous"


class ActionState(StrEnum):
    draft = "draft"
    pending_approval = "pending_approval"
    approved = "approved"
    executing = "executing"
    succeeded = "succeeded"
    failed = "failed"
    result_unknown = "result_unknown"
    cancelled = "cancelled"
    expired = "expired"


class SourceRef(Model):
    message_id: Id
    message_revision: Positive


class TimedSchedule(Model):
    kind: Literal["timed"]
    start_at: UtcTimestamp
    end_at: UtcTimestamp
    timezone: Timezone

    @model_validator(mode="after")
    def chronological(self):
        if datetime.fromisoformat(self.end_at) <= datetime.fromisoformat(self.start_at):
            raise ValueError("end_at must follow start_at")
        return self


class DateOnly(Model):
    kind: Literal["date_only"]
    date: DateString
    timezone: Timezone


class InstantDeadline(Model):
    kind: Literal["instant"]
    at: UtcTimestamp
    timezone: Timezone


ScheduleValue = TimedSchedule | DateOnly
DeadlineValue = InstantDeadline | DateOnly
FieldValue = str | int | float | bool | None | TimedSchedule | DateOnly | InstantDeadline


class ProvenancedField(Model):
    value: FieldValue
    status: Annotated[FieldStatus, Field(strict=False)]
    sources: list[SourceRef]
    interpretation: str | None
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        json_schema_extra={
            "allOf": [
                {
                    "if": {"properties": {"status": {"const": "missing"}}},
                    "then": {"properties": {"value": {"type": "null"}}},
                },
                {
                    "if": {"properties": {"status": {"const": "confirmed"}}},
                    "then": {
                        "properties": {
                            "value": {"not": {"type": "null"}},
                            "sources": {"minItems": 1},
                        }
                    },
                },
            ]
        },
    )

    @model_validator(mode="after")
    def consistent(self):
        if self.status == "missing" and self.value is not None:
            raise ValueError("Missing fields must have null values")
        if self.status == "confirmed" and (self.value is None or not self.sources):
            raise ValueError("Confirmed fields require a value and provenance")
        return self


def missing_field():
    return ProvenancedField(value=None, status="missing", sources=[], interpretation=None)


class WorkOrderFields(Model):
    """Key items (schedule, address) decide confirmation; the others are business detail."""

    schedule: ProvenancedField
    address: ProvenancedField
    specification: ProvenancedField = Field(default_factory=missing_field)
    quantity: ProvenancedField = Field(default_factory=missing_field)
    deadline: ProvenancedField = Field(default_factory=missing_field)


class RequirementItem(Model):
    """Required material, a promise either side made, or an open question (方案 §4.3)."""

    id: Id
    kind: Literal["material", "commitment", "question"]
    text: Annotated[str, Field(min_length=1, max_length=300)]
    owner: Literal["merchant", "customer"]
    status: Literal["open", "done", "cancelled"]
    due: DeadlineValue | None = None
    task_id: Id | None = None
    sources: Annotated[list[SourceRef], Field(min_length=1)]


class DeferredItem(Model):
    """A key item the customer said they will confirm later (契约 §3 Customer defers)."""

    until: UtcTimestamp
    follow_up_task_id: Id
    sources: Annotated[list[SourceRef], Field(min_length=1)]


class WorkOrder(Model):
    id: Id
    account_id: Id
    conversation_ids: Annotated[list[Id], Field(min_length=1)]
    summary: Text
    source_messages: list[SourceRef] = []
    status: Annotated[WorkOrderStatus, Field(strict=False)]
    version: Positive
    fields: WorkOrderFields
    pending_change_ids: list[Id]
    updated_at: UtcTimestamp
    deferred: dict[Literal["schedule", "address"], DeferredItem] = {}
    requirements: list[RequirementItem] = []
    task_links: dict[str, Id] = {}
    attention: list[Literal["customer_not_replying"]] = []
    archived_at: UtcTimestamp | None = None


class AccountConsent(Model):
    id: Id
    account_id: Id
    allowed_conversation_ids: list[Id]
    scopes: list[Literal["process_text", "prepare_drafts", "approved_send"]]
    status: Literal["active", "paused", "revoked"]
    expires_at: UtcTimestamp | None


SendKind = Literal[
    "text",
    "image",
    "file",
    "audio",
    "voice",
    "video",
    "sticker",
    "location",
    "contact",
    "poll",
    "reaction",
]


class WahaSendContact(Model):
    name: Annotated[str, Field(min_length=1, max_length=128)]
    phone: Annotated[str, Field(pattern=r"^\+[1-9][0-9]{6,14}$")]


class WahaSendPayload(Model):
    kind: SendKind
    text: Annotated[str, Field(min_length=1, max_length=4096)] | None = None
    caption: Annotated[str, Field(max_length=1024)] | None = None
    upload_id: Id | None = None
    reply_snapshot_id: Id | None = None
    target_snapshot_id: Id | None = None
    latitude: Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)] | None = None
    longitude: Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)] | None = None
    title: Annotated[str, Field(min_length=1, max_length=256)] | None = None
    contacts: Annotated[list[WahaSendContact], Field(min_length=1, max_length=10)] | None = None
    options: (
        Annotated[
            list[Annotated[str, Field(min_length=1, max_length=100)]],
            Field(min_length=2, max_length=12),
        ]
        | None
    ) = None
    multiple_answers: bool | None = None
    reaction: Annotated[str, Field(max_length=32)] | None = None

    @model_validator(mode="after")
    def fields_match_kind(self):
        required = {
            "text": {"text"},
            "image": {"upload_id"},
            "file": {"upload_id"},
            "audio": {"upload_id"},
            "voice": {"upload_id"},
            "video": {"upload_id"},
            "sticker": {"upload_id"},
            "location": {"latitude", "longitude", "title"},
            "contact": {"contacts"},
            "poll": {"title", "options", "multiple_answers"},
            "reaction": {"target_snapshot_id", "reaction"},
        }[self.kind]
        allowed = required | ({"reply_snapshot_id"} if self.kind != "reaction" else set())
        if self.kind in {"image", "file", "video", "audio"}:
            allowed.add("caption")
        present = {k for k, v in self.model_dump().items() if v is not None and k != "kind"}
        if not required <= present or not present <= allowed:
            raise ValueError("Fields do not match the message kind")
        if self.options and (
            len(set(self.options)) != len(self.options) or any(not s.strip() for s in self.options)
        ):
            raise ValueError("Poll options must be distinct and nonblank")
        if self.text is not None and not self.text.strip():
            raise ValueError("Text must not be blank")
        if self.title is not None and not self.title.strip():
            raise ValueError("Title must not be blank")
        if self.contacts and any(not c.name.strip() for c in self.contacts):
            raise ValueError("Contact names must not be blank")
        return self


class WahaSendPermissionCommand(Model):
    expected_version: NonNegative
    enabled: bool
    chat_ids: Annotated[list[Id], Field(max_length=100)]
    expires_at: UtcTimestamp | None = None


class WahaSendPermissionView(Model):
    version: NonNegative
    enabled: bool
    chat_ids: list[Id]
    expires_at: UtcTimestamp | None


class WahaSendCapabilities(Model):
    enabled: bool
    kinds: list[SendKind]
    max_upload_bytes: Positive
    automatic_mode: Literal["exact_preapproved_payload"]
    real_agent_configured: bool


class WahaSendUploadView(Model):
    id: Id
    filename: Text
    mimetype: Text
    size_bytes: Positive
    sha256: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    expires_at: UtcTimestamp


class WahaSendDraftCommand(Model):
    expected_control_version: NonNegative
    expected_permission_version: Positive
    chat_id: Id
    expected_context_version: NonNegative
    work_order_id: Id | None = None
    expected_work_order_version: Positive | None = None
    mode: Literal["manual", "agent_assisted", "agent_auto"]
    payload: WahaSendPayload
    policy_id: Id | None = None

    @model_validator(mode="after")
    def paired_bindings(self):
        if (self.work_order_id is None) != (self.expected_work_order_version is None):
            raise ValueError("Work order and version must be supplied together")
        if (self.mode == "agent_auto") != (self.policy_id is not None):
            raise ValueError("Automatic mode requires a policy; other modes do not use one")
        return self


class WahaSendPolicyCommand(Model):
    expected_control_version: NonNegative
    expected_permission_version: Positive
    chat_id: Id
    payload: WahaSendPayload
    expires_at: UtcTimestamp
    maximum_uses: Annotated[int, Field(ge=1, le=100)]
    work_order_id: Id | None = None
    expected_work_order_version: Positive | None = None

    @model_validator(mode="after")
    def paired_work_order(self):
        if (self.work_order_id is None) != (self.expected_work_order_version is None):
            raise ValueError("Work order and version must be supplied together")
        return self


class WahaSendPolicyView(Model):
    id: Id
    chat_id: Id
    version: Positive
    enabled: bool
    payload: WahaSendPayload
    expires_at: UtcTimestamp
    maximum_uses: Positive
    uses: NonNegative
    work_order_id: Id | None
    work_order_version: Positive | None


class WahaSendRevisionCommand(Model):
    expected_revision: Positive


class WahaSendUnknownReviewCommand(WahaSendRevisionCommand):
    acknowledge_possible_delivery: Literal[True]
    note: Annotated[str, Field(min_length=1, max_length=500)]


class WahaSendActionView(Model):
    id: Id
    chat_id: Id
    mode: Literal["manual", "agent_assisted", "agent_auto"]
    revision: Positive
    state: Literal[
        "draft",
        "queued",
        "preparing",
        "dispatching",
        "accepted",
        "failed",
        "cancelled",
        "result_unknown",
    ]
    delivery_status: Literal["not_submitted", "accepted", "sent", "delivered", "read", "unknown"]
    payload: WahaSendPayload
    context_version: NonNegative
    expires_at: UtcTimestamp
    approved_at: UtcTimestamp | None
    provider_message_id: str | None
    error_code: str | None
    created_at: UtcTimestamp
    unknown_reviewed_at: UtcTimestamp | None
    upload: WahaSendUploadView | None
    work_order_id: Id | None
    work_order_version: Positive | None
    work_order_versions: dict[Id, Positive]


class WahaSendRequestView(Model):
    request_key: Annotated[str, Field(min_length=1, max_length=128)]
    state: Literal["cancelled", "recorded"]
    action: WahaSendActionView | None


class Conversation(Model):
    id: Id
    account_id: Id
    provider_conversation_id: Text
    context_version: NonNegative
    work_order_ids: list[Id]


class ConversationMessage(Model):
    id: Id
    account_id: Id
    conversation_id: Id
    provider_message_id: Text
    revision: Positive
    direction: Literal["incoming", "outgoing"]
    source: Literal["app", "api", "replay"]
    occurred_at: UtcTimestamp
    text: str | None
    revoked: bool


class RequirementChange(Model):
    id: Id
    account_id: Id
    work_order_id: Id
    field: Literal["schedule", "address", "summary", "quantity", "specification", "deadline"]
    old_value: FieldValue
    new_value: FieldValue
    status: Annotated[ChangeStatus, Field(strict=False)]
    customer_confirmation: Annotated[CustomerConfirmation, Field(strict=False)]
    proposer: Literal["customer", "merchant"]
    sources: Annotated[list[SourceRef], Field(min_length=1)]
    base_work_order_version: Positive
    rejection_reason: str | None = None


class Task(Model):
    id: Id
    account_id: Id
    work_order_id: Id
    work_order_version: Positive
    title: Text
    owner_id: Id
    due: DeadlineValue | None
    depends_on: list[Id]
    state: Literal["pending", "blocked", "completed", "cancelled"]
    sources: Annotated[list[SourceRef], Field(min_length=1)]


class CalendarEvent(Model):
    id: Id
    account_id: Id
    work_order_id: Id
    work_order_version: Positive
    schedule: ScheduleValue
    tentative: bool
    buffer_minutes: Annotated[int, Field(ge=0)]
    sources: Annotated[list[SourceRef], Field(min_length=1)]


class ApprovalAction(Model):
    id: Id
    account_id: Id
    work_order_id: Id
    conversation_id: Id
    kind: Literal["send_text"]
    revision: Positive
    state: Annotated[ActionState, Field(strict=False)]
    recipient: Text
    body: Text
    bound_work_order_version: Positive
    bound_context_version: Positive
    snapshot_hash: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]
    expires_at: UtcTimestamp
    approved_by: Id | None
    approved_at: UtcTimestamp | None
    idempotency_key: Text
    provider_message_id: str | None
    delivery_status: Literal["not_submitted", "accepted", "sent", "delivered", "read", "unknown"]
    sources: Annotated[list[SourceRef], Field(min_length=1)]
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        json_schema_extra={
            "allOf": [
                {
                    "if": {
                        "properties": {
                            "state": {
                                "enum": [
                                    "approved",
                                    "executing",
                                    "succeeded",
                                    "failed",
                                    "result_unknown",
                                ]
                            }
                        }
                    },
                    "then": {
                        "properties": {
                            "approved_by": {"type": "string", "format": "uuid"},
                            "approved_at": {"type": "string", "format": "date-time"},
                        }
                    },
                },
                {
                    "if": {"properties": {"state": {"const": "result_unknown"}}},
                    "then": {"properties": {"delivery_status": {"const": "unknown"}}},
                },
            ]
        },
    )

    @model_validator(mode="after")
    def authorized(self):
        if self.state in {"approved", "executing", "succeeded", "failed", "result_unknown"} and (
            not self.approved_by or not self.approved_at
        ):
            raise ValueError("Approved actions need an approving merchant")
        if self.state == "result_unknown" and self.delivery_status != "unknown":
            raise ValueError("Unknown result needs unknown delivery state")
        return self


class AuditLog(Model):
    id: Id
    account_id: Id
    actor_id: Id | None
    entity_type: Text
    entity_id: Id
    action_id: Id | None
    operation: Text
    occurred_at: UtcTimestamp
    request_id: Id


class ManualFieldCommand(Model):
    expected_version: Positive
    expected_context_version: Positive
    conversation_id: Id
    field: Literal["schedule", "address", "summary", "quantity", "specification", "deadline"]
    value: FieldValue
    sources: Annotated[list[SourceRef], Field(min_length=1, max_length=20)]
    customer_confirmed: bool = False
    apply_calendar_update: bool = False

    @model_validator(mode="after")
    def valid_manual_value(self):
        from pydantic import TypeAdapter

        if self.field in {"address", "summary", "specification"}:
            if not isinstance(self.value, str) or not self.value.strip():
                raise ValueError("Text value is required")
        elif self.field == "schedule":
            TypeAdapter(ScheduleValue).validate_python(self.value)
            if not self.apply_calendar_update:
                raise ValueError("Explicit calendar synchronization is required")
        elif self.field == "deadline":
            TypeAdapter(DeadlineValue).validate_python(self.value)
        elif isinstance(self.value, bool) or not (
            isinstance(self.value, (int, float))
            and self.value > 0
            or isinstance(self.value, str)
            and bool(self.value.strip())
        ):
            raise ValueError("A positive quantity or description is required")
        return self


class ConfirmChangeCommand(Model):
    expected_version: Positive
    expected_context_version: Positive
    apply_calendar_update: bool


class AssignmentResult(StrEnum):
    matched = "matched"
    needs_review = "needs_review"


class ProposalCandidate(Model):
    work_order_id: Id
    confidence: Annotated[float, Field(ge=0, le=1)]


class ProposalChange(Model):
    field: Literal["schedule", "address", "summary", "quantity", "specification", "deadline"]
    old_value: FieldValue
    new_value: FieldValue
    field_status: Annotated[FieldStatus, Field(strict=False)]
    customer_confirmation: Annotated[CustomerConfirmation, Field(strict=False)]
    sources: Annotated[list[SourceRef], Field(min_length=1)]
    reason: Text
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        json_schema_extra={
            "allOf": [
                {
                    "if": {"properties": {"field_status": {"const": "missing"}}},
                    "then": {"properties": {"new_value": {"type": "null"}}},
                }
            ]
        },
    )


class NewWorkOrderSuggestedField(Model):
    """One critical field of a new-work-order suggestion.

    ``value`` may be ``None`` when the customer has not supplied the field
    yet; the field name should then also appear in
    :attr:`NewWorkOrderSuggestion.missing_fields`. Suggested values are
    drafts bound to their source message revisions. They deliberately carry
    no ``field_status`` and no ``customer_confirmation``: a suggestion is
    neither a proposal against an existing work order nor any form of
    confirmation, so those concepts do not apply.
    """

    field: Literal["schedule", "address", "summary", "quantity", "specification", "deadline"]
    value: FieldValue
    sources: Annotated[list[SourceRef], Field(min_length=1)]
    reason: Text
    model_config = ConfigDict(extra="forbid", strict=True)


class NewWorkOrderSuggestion(Model):
    """Structured draft for creating a NEW work order from a conversation.

    Recognition output only: the suggestion never creates a work order,
    never marks anything confirmed and grants no execution authority. It
    records what the model recognised (critical fields, each bound to its
    source message revision), what is still missing, and the questions a
    human must resolve before the merchant creates the order manually.
    Customer proposal, customer confirmation and merchant approval remain
    separate facts, as everywhere else in the contract.
    """

    summary: Text
    fields: Annotated[list[NewWorkOrderSuggestedField], Field(min_length=0)]
    missing_fields: Annotated[
        list[Literal["schedule", "address", "summary", "quantity", "specification", "deadline"]],
        Field(min_length=0),
    ]
    unresolved_questions: Annotated[list[Text], Field(min_length=0)]
    confidence: Annotated[float, Field(ge=0, le=1)]
    model_config = ConfigDict(extra="forbid", strict=True)


class ChangeProposal(Model):
    schema_version: Literal["0.1.0"]
    proposal_id: Id
    conversation_id: Id
    work_order_id: Id | None
    base_work_order_version: Positive | None
    base_context_version: Positive
    assignment: Annotated[AssignmentResult, Field(strict=False)]
    candidates: Annotated[list[ProposalCandidate], Field(min_length=0)]
    changes: Annotated[list[ProposalChange], Field(min_length=0)]
    unresolved_questions: Annotated[list[Text], Field(min_length=0)]
    new_work_order: NewWorkOrderSuggestion | None = None
    draft_text: Text | None
    model_version: Text
    prompt_version: Text
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        json_schema_extra={
            "allOf": [
                {
                    "if": {"properties": {"assignment": {"const": "matched"}}},
                    "then": {
                        "properties": {
                            "work_order_id": {"type": "string", "format": "uuid"},
                            "base_work_order_version": {"type": "integer", "minimum": 1},
                            "new_work_order": {"type": "null"},
                        }
                    },
                },
                {
                    "if": {"properties": {"assignment": {"const": "needs_review"}}},
                    "then": {
                        "properties": {
                            "work_order_id": {"type": "null"},
                            "base_work_order_version": {"type": "null"},
                        }
                    },
                },
            ]
        },
    )

    @model_validator(mode="after")
    def no_executing_authority(self):
        # AI proposals may not be marked formally confirmed or authorize execution.
        for change in self.changes:
            if change.field_status == "confirmed":
                raise ValueError("AI proposals must not mark a field as confirmed")
        # A new-work-order suggestion is recognition for the *absence* of a
        # matching work order: it may only ride a needs_review proposal that
        # targets no existing order, and can never smuggle a second fact
        # alongside a matched change proposal.
        if self.new_work_order is not None:
            if self.assignment.value == "matched":
                raise ValueError("A new-work-order suggestion requires needs_review")
            if self.work_order_id is not None:
                raise ValueError("A new-work-order suggestion cannot target an existing work order")
        return self


class EvaluationCase(Model):
    case_id: Text
    scenario: Text
    data_classification: Literal["synthetic"]
    input_event: dict
    expected_assignment: Annotated[AssignmentResult, Field(strict=False)]
    expected_min_confidence: Annotated[float, Field(ge=0, le=1)] | None = None
    expected_change_fields: list[
        Literal["schedule", "address", "summary", "quantity", "specification", "deadline"]
    ] = Field(default_factory=list)
    # Batch 3: when set, the case also asserts whether the provider emitted a
    # ``new_work_order`` suggestion. ``None`` (the default) leaves the
    # suggestion surface unchecked for older manifests.
    expected_new_work_order: bool | None = None
    note: Text | None = None
    provider: Text | None = None


class EvaluationRun(Model):
    run_id: Id
    started_at: UtcTimestamp
    finished_at: UtcTimestamp
    provider_name: Text
    model_version: Text
    prompt_version: Text
    case_count: Positive
    passed: Positive
    failed: Positive
    cases: Annotated[list[EvaluationCase], Field(min_length=0)]


class CreateWorkOrderCommand(Model):
    conversation_id: Id
    summary: Annotated[str, Field(min_length=1, max_length=120)]
    schedule: TimedSchedule | DateOnly | None = None
    # The customer message(s) where the time was stated; required with a schedule.
    schedule_sources: list[SourceRef] = []
    address: Annotated[str, Field(min_length=1, max_length=300)] | None = None
    # The customer message(s) where the address was stated; required with an address.
    address_sources: list[SourceRef] = []
    confirm_additional_order: bool = False
    from_proposal_id: Id | None = None
    expected_context_version: Positive | None = None

    @model_validator(mode="after")
    def proposal_needs_context(self):
        if self.from_proposal_id and self.expected_context_version is None:
            raise ValueError("A new-order suggestion requires its current context version")
        return self


class RejectCommand(Model):
    expected_version: Positive
    reason: Text


class ApproveActionCommand(Model):
    expected_version: Positive
    expected_context_version: Positive
    expected_action_revision: Positive
    snapshot_hash: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]


class ReissueActionCommand(Model):
    expected_context_version: Positive


class SendApprovedActionCommand(Model):
    """Merchant hands an approved business reply to the WhatsApp sending gateway.

    The connection, control and send-permission versions are the ones the
    merchant sees on the sending page; the action revision and snapshot hash
    are the exact approved reply.
    """

    connection_id: Id
    expected_control_version: NonNegative
    expected_permission_version: Positive
    expected_action_revision: Positive
    snapshot_hash: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]


class AssignMessageCommand(Model):
    """Merchant decides an unassigned message: which open order it belongs to, or none."""

    action: Literal["assign", "dismiss"]
    work_order_id: Id | None = None
    expected_context_version: Positive

    @model_validator(mode="after")
    def target_matches_action(self):
        if (self.action == "assign") != (self.work_order_id is not None):
            raise ValueError("Assign needs a work order; dismiss takes none")
        return self


class DismissSuggestionCommand(Model):
    """Merchant discards an AI new-order suggestion: the message is not a new job."""

    expected_context_version: Positive


class MessageAssignmentResult(Model):
    job_id: Id
    conversation_id: Id
    action: Literal["assign", "dismiss"]
    work_order_id: Id | None
    state: str


class DeferItemCommand(Model):
    """The customer will confirm a key item later; ``until`` defaults to 3 days."""

    field: Literal["schedule", "address"]
    until: UtcTimestamp | None = None
    sources: Annotated[list[SourceRef], Field(min_length=1)]
    expected_version: Positive


LocalTime = Annotated[str, Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]


class TimeRange(Model):
    start: LocalTime
    end: LocalTime

    @model_validator(mode="after")
    def ordered(self):
        if self.start >= self.end:
            raise ValueError("A range must end after it starts")
        return self


class ScheduleSettings(Model):
    """User-set working time (方案 §4.4). Buffers are the user's own numbers, not travel time."""

    timezone: Timezone = "Asia/Hong_Kong"
    work_days: Annotated[list[Annotated[int, Field(ge=1, le=7)]], Field(min_length=1)] = [
        1,
        2,
        3,
        4,
        5,
        6,
    ]
    work_hours: TimeRange = TimeRange(start="09:00", end="19:00")
    breaks: list[TimeRange] = [TimeRange(start="12:30", end="13:30")]
    default_duration_minutes: Annotated[int, Field(ge=15, le=720)] = 60
    buffer_minutes: Annotated[int, Field(ge=0, le=240)] = 30
    preparation_minutes: Annotated[int, Field(ge=0, le=1440)] = 60
    version: NonNegative = 0


class UpdateScheduleSettingsCommand(Model):
    expected_version: NonNegative
    settings: ScheduleSettings


class Slot(Model):
    start_at: UtcTimestamp
    end_at: UtcTimestamp
    label: Text


class ScheduleRisk(Model):
    code: Literal[
        "schedule_conflict",
        "outside_working_hours",
        "during_break",
        "buffer_too_short",
        "preparation_time_short",
        "in_the_past",
    ]
    detail: Text
    related_work_order_ids: list[Id] = []


class ScheduleCheck(Model):
    """Deterministic checks for one order's time, plus free slots the merchant may offer."""

    work_order_id: Id
    risks: list[ScheduleRisk]
    suggestions: list[Slot]


class AddRequirementCommand(Model):
    kind: Literal["material", "commitment", "question"]
    text: Annotated[str, Field(min_length=1, max_length=300)]
    owner: Literal["merchant", "customer"]
    due: DeadlineValue | None = None
    sources: Annotated[list[SourceRef], Field(min_length=1)]
    expected_version: Positive


class UpdateRequirementCommand(Model):
    status: Literal["done", "cancelled"]
    expected_version: Positive


class EditActionCommand(Model):
    """Merchant edits a draft before approving it (new revision and snapshot hash)."""

    body: Annotated[str, Field(min_length=1, max_length=4096)]
    expected_action_revision: Positive
    snapshot_hash: Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]


class SummaryEntry(Model):
    kind: str | None = None
    title: Text
    at: UtcTimestamp | None = None
    work_order_id: Id | None = None
    task_id: Id | None = None
    calendar_event_id: Id | None = None
    action_id: Id | None = None
    change_id: Id | None = None
    job_id: Id | None = None
    open_items: list[str] = []


class Suggestion(Model):
    code: Literal["task_overdue", "material_missing", "dependency_at_risk", "day_overbooked"]
    detail: Text
    work_order_id: Id | None = None
    task_id: Id | None = None


class DailySummary(Model):
    """方案 §4.6 每日摘要: each entry points at the record it comes from."""

    date: Annotated[str, Field(pattern=r"^\d{4}-\d{2}-\d{2}$")]
    timezone: Timezone
    today: list[SummaryEntry]
    waiting_for_customer: list[SummaryEntry]
    due_soon: list[SummaryEntry]
    needs_decision: list[SummaryEntry]
    suggestions: list[Suggestion]


class ChecklistItem(Model):
    kind: Literal["confirmed", "unfinished"]
    title: Text
    task_id: Id | None = None
    change_id: Id | None = None
    action_id: Id | None = None
    requirement_id: Id | None = None


class DeliveryChecklist(Model):
    """方案 §4.6 交付前检查: confirmed requirements to check and what is still unfinished."""

    work_order_id: Id
    ready: bool
    items: list[ChecklistItem]


class ArchiveCommand(Model):
    expected_version: Positive


class SetWorkOrderStatusCommand(Model):
    """Merchant moves an order along its life cycle (see TRANSITIONS in workorders)."""

    status: Literal["in_progress", "waiting_customer", "completed", "cancelled"]
    expected_version: Positive
    # Completing with unfinished checklist items needs the merchant's explicit acknowledgement.
    acknowledge_open_items: bool = False


class InspectWorkOrderCommand(Model):
    """Look up an exact completed command; never execute or resubmit it."""

    kind: Literal["create", "status", "confirm"]
    order_id: Id | None = None
    change_id: Id | None = None
    command: CreateWorkOrderCommand | SetWorkOrderStatusCommand | ConfirmChangeCommand

    @model_validator(mode="after")
    def bind_scope(self):
        expected = {
            "create": CreateWorkOrderCommand,
            "status": SetWorkOrderStatusCommand,
            "confirm": ConfirmChangeCommand,
        }[self.kind]
        if not isinstance(self.command, expected):
            raise ValueError("Command kind does not match its body")
        if (self.order_id is not None) != (self.kind != "create"):
            raise ValueError("An order is required only for status/confirmation")
        if (self.change_id is not None) != (self.kind == "confirm"):
            raise ValueError("A change is required only for confirmation")
        return self


class RejectActionCommand(ApproveActionCommand):
    reason: Text


class WahaMediaCommand(WahaVersionCommand):
    snapshot_id: Id
    consent_download: Literal[True]
    process: bool = False
    consent_model: bool = False
    timezone: Timezone | None = None

    @model_validator(mode="before")
    @classmethod
    def real_consent(cls, value):
        if isinstance(value, dict) and value.get("consent_download") is not True:
            raise ValueError("Explicit download consent required")
        return value

    @model_validator(mode="after")
    def processing_consent(self):
        if self.process and not self.consent_model:
            raise ValueError("Explicit processing consent required")
        return self


class WahaMediaSegment(Model):
    text: Annotated[str, Field(max_length=4000)]
    page: Annotated[int, Field(ge=1, le=200)] | None = None
    start_ms: Annotated[int, Field(ge=0, le=7200000)] | None = None
    end_ms: Annotated[int, Field(ge=0, le=7200000)] | None = None

    @model_validator(mode="after")
    def location(self):
        if (self.start_ms is None) != (self.end_ms is None):
            raise ValueError("Both time bounds are required")
        if self.end_ms is not None and self.end_ms <= self.start_ms:
            raise ValueError("Invalid time bounds")
        if self.page is not None and self.start_ms is not None:
            raise ValueError("Use a page or audio segment, not both")
        return self


class WahaMediaSuggestion(Model):
    field: Literal["summary", "schedule", "address", "requirements", "other"]
    text: Annotated[str, Field(min_length=1, max_length=2000)]
    source_indices: Annotated[
        list[Annotated[int, Field(ge=0, le=199)]], Field(min_length=1, max_length=20)
    ]


class WahaMediaResult(Model):
    provider: Annotated[str, Field(min_length=1, max_length=80)]
    model_version: Annotated[str, Field(min_length=1, max_length=100)]
    prompt_version: Annotated[str, Field(min_length=1, max_length=100)]
    coverage: Literal["complete", "partial", "unknown"] = "unknown"
    segments: Annotated[list[WahaMediaSegment], Field(max_length=200)]
    summary: Annotated[str, Field(max_length=4000)] | None = None
    suggestions: Annotated[list[WahaMediaSuggestion], Field(max_length=30)] = Field(
        default_factory=list
    )
    unresolved_questions: Annotated[
        list[Annotated[str, Field(max_length=1000)]], Field(max_length=30)
    ] = Field(default_factory=list)
    # Stable ``media:instruction-text-detected:<field>`` markers written by
    # gigmate.media.injection when attachment content (or the vendor answer)
    # carries instruction-shaped text. Review signal only: it never grants,
    # removes or infers authority, and an empty list is the untainted case.
    injection_markers: Annotated[
        list[Annotated[str, Field(max_length=80)]], Field(max_length=20)
    ] = Field(default_factory=list)

    @model_validator(mode="after")
    def bounded_sources(self):
        if sum(len(segment.text) for segment in self.segments) > 100000:
            raise ValueError("Extraction text limit exceeded")
        if any(i >= len(self.segments) for item in self.suggestions for i in item.source_indices):
            raise ValueError("Suggestion source is missing")
        return self


class WahaMediaReviewCommand(Model):
    expected_attachment_version: Annotated[int, Field(ge=1)]
    expected_context_version: Annotated[int, Field(ge=0)]
    expected_result_job_id: Id
    reviewed: Literal[True]
    note: Annotated[str, Field(max_length=2000)] = ""

    @model_validator(mode="before")
    @classmethod
    def explicit_review(cls, value):
        if isinstance(value, dict) and value.get("reviewed") is not True:
            raise ValueError("Explicit source review required")
        return value


class WahaMediaInputContext(Model):
    message_sent_at: UtcTimestamp | None = None
    timezone: Timezone | None = None
    timezone_source: Literal["merchant_choice", "unknown"] = "unknown"
    source_occurred_at: UtcTimestamp
    source_observed_at: UtcTimestamp


class WahaMediaEvidence(Model):
    schema_version: Literal["0.1.0"] = "0.1.0"
    account_id: Id
    conversation_id: Id
    snapshot_id: Id
    attachment_id: Id
    attachment_version: Annotated[int, Field(ge=1)]
    context_version: Annotated[int, Field(ge=0)]
    result_job_id: Id
    source_fingerprint: Text
    sha256: Text
    input_context: WahaMediaInputContext | None
    result: WahaMediaResult
    reviewed_at: UtcTimestamp
    review_note: str
    expires_at: UtcTimestamp
    business_confirmation_required: Literal[True] = True


class WahaAttachmentView(Model):
    id: Id
    snapshot_id: Id
    version: Annotated[int, Field(ge=1)]
    context_version: Annotated[int, Field(ge=0)]
    state: Literal["pending", "downloaded", "processed", "stale", "expired"]
    mimetype: str | None
    size_bytes: int | None
    sha256: str | None
    preview_available: bool
    source_fingerprint: str
    expires_at: UtcTimestamp
    result: WahaMediaResult | None
    result_job_id: Id | None
    reviewed_at: UtcTimestamp | None
    review_note: str | None
    latest_job_id: Id | None
    input_context: WahaMediaInputContext | None = None


class WahaMediaJobView(Model):
    id: Id
    attachment_id: Id
    state: Literal[
        "pending", "running", "retry_wait", "succeeded", "failed", "cancelled", "result_unknown"
    ]
    stage: Literal["download", "processing", "reconciling"]
    attempts: int
    error_code: str | None
    updated_at: UtcTimestamp


class WahaMediaCapabilities(Model):
    enabled: bool
    processor_configured: bool
    max_bytes: int
    accepted_types: list[str]


class WorkOrderEvidenceCommand(Model):
    """Merchant decision to keep one reviewed attachment as work-order evidence.

    This is a merchant action, not a customer confirmation and not an AI
    write: every identity field is echoed from the reviewed evidence the
    merchant actually saw, so a newer result or file cannot inherit it.
    """

    attachment_id: Id
    expected_attachment_version: Annotated[int, Field(ge=1)]
    expected_context_version: Annotated[int, Field(ge=0)]
    expected_result_job_id: Id
    note: Annotated[str, Field(max_length=2000)] | None = None


class AgentDraftCommand(Model):
    """A bounded request for one merchant-facing draft (follow-up or polish).

    This is *not* free-form Q&A and grants no execution authority: the draft is
    text a merchant reads and then sends through the existing approval path, or
    discards. ``base_proposal_id`` reuses text the extraction seam already
    produced under its own gates (budget, provenance, time basis); ``text`` is
    merchant-written input that the server only stores. Neither turns the model
    into a sender.
    """

    kind: Literal["follow_up", "polish"]
    base_proposal_id: Id | None = None
    text: Annotated[str, Field(max_length=4000)] | None = None
    note: Annotated[str, Field(max_length=2000)] | None = None

    @model_validator(mode="after")
    def _one_source(self):
        if (self.base_proposal_id is None) == (self.text is None):
            raise ValueError("exactly one of base_proposal_id or text is required")
        return self


class AgentDraftView(Model):
    id: Id
    work_order_id: Id
    conversation_id: Id
    kind: Literal["follow_up", "polish"]
    text: str
    context_version: int
    base_work_order_version: int | None
    proposal_id: Id | None
    status: Literal["proposed", "consumed", "revoked", "expired"]
    expires_at: str
    revoked_at: str | None
    consumed_at: str | None
    note: str | None
    created_at: str
    # A draft is a proposal surface only: it never sends, never confirms and
    # never grants authority. Stated in the payload so a client cannot mistake
    # it for a send receipt.
    execution_authority: Literal[False] = False


class WorkOrderEvidenceView(Model):
    id: Id
    work_order_id: Id
    conversation_id: Id
    attachment_id: Id
    attachment_version: Annotated[int, Field(ge=1)]
    context_version: Annotated[int, Field(ge=0)]
    result_job_id: Id
    sha256: str
    mimetype: str | None
    review_note: str | None
    note: str | None
    created_at: UtcTimestamp
    # ``stale`` is computed on read: when the source message, attachment
    # version, context or reviewed result changes, the link is retained (it is
    # a historical merchant decision) but flagged so consumers cannot treat it
    # as current proof.
    stale: bool
    stale_reason: str | None


T = TypeVar("T")


class Detail(Model, Generic[T]):
    data: T
    request_id: Id


class Page(Model, Generic[T]):
    items: list[T]
    next_cursor: str | None
    request_id: Id


class SetTaskStatusCommand(Model):
    expected_version: Positive
    expected_state: Literal["pending", "blocked"]
    state: Literal["completed", "cancelled"]


class NewOrderSuggestionView(Model):
    id: Id
    conversation_id: Id
    context_version: Positive
    suggestion: NewWorkOrderSuggestion
    sources: Annotated[list[SourceRef], Field(min_length=1)]
    created_at: UtcTimestamp


class WorkspaceQuery(Model):
    question: Annotated[str, Field(min_length=1, max_length=200)]


class WorkspaceQueryResult(Model):
    supported: bool
    intent: Literal["today", "tomorrow", "waiting", "open_items", "unsupported"]
    day: date
    items: list[SummaryEntry]


# --- Bounded merchant assistant (ADR 0011). Target wire shapes: batch 0 defines them,
# no route serves them yet, so they appear in the domain schema but not in OpenAPI.

AssistantIntent = Literal[
    "availability", "order_status", "reply_draft", "polish", "clarify", "unsupported"
]


class AssistantContext(Model):
    """What the merchant explicitly selected. The server re-resolves ownership and
    versions; a missing selection is never filled by guessing (for example the
    first of several open orders)."""

    conversation_id: Id | None = None
    expected_context_version: NonNegative | None = None
    work_order_id: Id | None = None
    expected_work_order_version: Positive | None = None
    # Customer message revisions the merchant pointed at ("reply to this message").
    selected_sources: Annotated[list[SourceRef], Field(max_length=8)] = []

    @model_validator(mode="after")
    def _bound(self):
        if (self.conversation_id is None) != (self.expected_context_version is None):
            raise ValueError("conversation_id and expected_context_version go together")
        if (self.work_order_id is None) != (self.expected_work_order_version is None):
            raise ValueError("work_order_id and expected_work_order_version go together")
        if self.selected_sources and self.conversation_id is None:
            raise ValueError("selected_sources require a selected conversation")
        return self


class AssistantTurnCommand(Model):
    """One merchant question. Sent with an Idempotency-Key; the turn runs as a durable job."""

    thread_id: Id | None = None
    question: Annotated[str, Field(min_length=1, max_length=1000)]
    context: AssistantContext = AssistantContext()


class AssistantCitation(Model):
    """Where an answer statement comes from: a customer message revision, an order
    version, or the server's own free-slot computation."""

    kind: Literal["message", "work_order", "free_slots"]
    message: SourceRef | None = None
    work_order_id: Id | None = None
    work_order_version: Positive | None = None

    @model_validator(mode="after")
    def _shape(self):
        if (self.kind == "message") != (self.message is not None):
            raise ValueError("message citations carry exactly a message source")
        if (self.kind == "work_order") != (self.work_order_id is not None):
            raise ValueError("work_order citations carry exactly an order id")
        if (self.work_order_id is None) != (self.work_order_version is None):
            raise ValueError("work_order_id and work_order_version go together")
        return self


class AssistantAnswer(Model):
    kind: Literal["slots", "orders", "draft", "clarification", "unsupported"]
    # Server-rendered text; slot times, counts and order facts come from tool results.
    text: Annotated[str, Field(min_length=1, max_length=2000)]
    slots: list[Slot] = []
    work_order_ids: list[Id] = []
    # A generated reply or polish is stored as an agent draft and only referenced here.
    draft_id: Id | None = None
    unverified_claims: list[Annotated[str, Field(min_length=1, max_length=200)]] = []
    citations: list[AssistantCitation] = []
    # Stated in the payload so no client can mistake an answer for an approval or receipt.
    execution_authority: Literal[False] = False

    @model_validator(mode="after")
    def _draft(self):
        if (self.kind == "draft") != (self.draft_id is not None):
            raise ValueError("draft answers reference exactly one draft")
        return self


class AssistantTurnView(Model):
    id: Id
    thread_id: Id
    status: Literal["queued", "running", "completed", "failed", "unknown", "superseded"]
    # Question and answer text are cleared after the retention window (scrubbed_at set).
    question: Text | None
    intent: AssistantIntent | None
    context: AssistantContext
    answer: AssistantAnswer | None
    # Stable code only (for example ASSISTANT_DISABLED, ASSISTANT_BUDGET_EXCEEDED,
    # ASSISTANT_CONTEXT_STALE); never provider text or customer content.
    error_code: str | None
    # Which path produced the answer: rule-based fallback or the reviewed model.
    engine: Literal["rules", "model"] | None
    created_at: UtcTimestamp
    completed_at: UtcTimestamp | None
    scrubbed_at: UtcTimestamp | None = None


class AssistantDraftView(Model):
    """Reply or polish text the assistant prepared; never a send, approval or confirmation.

    ``status`` is computed on read: a new, edited or revoked message in the chat,
    a changed order, revoked consent or a no-longer-current cited revision makes an
    unconsumed draft ``revoked`` (with ``revoke_reason``); ``consumed`` happens once.
    """

    id: Id
    turn_id: Id
    conversation_id: Id
    work_order_id: Id | None
    base_work_order_version: Positive | None
    context_version: NonNegative
    kind: Literal["reply_draft", "polish"]
    # Cleared after the retention window (scrubbed_at set).
    text: Annotated[str, Field(min_length=1, max_length=1000)] | None
    sources: list[SourceRef]
    unverified_claims: list[Annotated[str, Field(min_length=1, max_length=200)]]
    status: Literal["proposed", "consumed", "revoked", "expired"]
    revoke_reason: (
        Literal["merchant", "context_changed", "order_changed", "consent_revoked", "source_changed"]
        | None
    )
    expires_at: UtcTimestamp
    created_at: UtcTimestamp
    consumed_at: UtcTimestamp | None
    revoked_at: UtcTimestamp | None
    scrubbed_at: UtcTimestamp | None
    execution_authority: Literal[False] = False


class AssistantCapabilities(Model):
    """What the assistant uses, shown to the merchant before asking (owner decision O2)."""

    enabled: bool
    engine: Literal["rules", "model"]
    # Vendor name only when a model engine is enabled; never credentials or endpoints.
    vendor: Text | None
    # Whether bounded consented customer text may be sent to that vendor.
    sends_customer_text: bool
    daily_turns: Positive
    # Stable code when the model engine was selected but a gate is missing; rules answer.
    model_unavailable_reason: Text | None = None
