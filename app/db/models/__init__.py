"""ORM models for the Compiler-as-a-Service platform."""

from app.db.models.api_key import ApiKey
from app.db.models.audit import AuditLog
from app.db.models.client import Client, ClientMember, ClientRole
from app.db.models.assessment import (
    Assessment,
    AssessmentActivityLog,
    AssessmentAssignment,
    AssessmentAttempt,
    AssessmentCodeDraft,
    AssessmentQuestion,
    AssessmentQuestionLink,
    AssessmentQuestionVersion,
    AssessmentSubmission,
    AssessmentTestCase,
    AssessmentTestResult,
    AssessmentWebhookDelivery,
    AssessmentWebhookEndpoint,
)
from app.db.models.embed import EmbedAllowedOrigin, EmbedConfiguration, EmbedSession
from app.db.models.packages import (
    InstallJobStatus,
    Package,
    PackageApprovalStatus,
    PackageCacheMetadata,
    PackageInstallJob,
    PackageVersion,
    ProjectDependency,
    PythonProject,
    RuntimeEnvironment,
    RuntimeProfile,
)
from app.db.models.submission import CodeSubmission, ExecutionLog
from app.db.models.subscription import ClientSubscription, SubscriptionPlan
from app.db.models.usage import ApiUsageCounter
from app.db.models.user import User

__all__ = [
    "User",
    "Client",
    "ClientMember",
    "ClientRole",
    "ApiKey",
    "EmbedConfiguration",
    "EmbedAllowedOrigin",
    "EmbedSession",
    "Assessment",
    "AssessmentQuestion",
    "AssessmentQuestionVersion",
    "AssessmentTestCase",
    "AssessmentQuestionLink",
    "AssessmentAssignment",
    "AssessmentAttempt",
    "AssessmentCodeDraft",
    "AssessmentSubmission",
    "AssessmentTestResult",
    "AssessmentActivityLog",
    "AssessmentWebhookEndpoint",
    "AssessmentWebhookDelivery",
    "CodeSubmission",
    "ExecutionLog",
    "ApiUsageCounter",
    "SubscriptionPlan",
    "ClientSubscription",
    "AuditLog",
    "RuntimeEnvironment",
    "RuntimeProfile",
    "Package",
    "PackageVersion",
    "PackageApprovalStatus",
    "PythonProject",
    "ProjectDependency",
    "PackageInstallJob",
    "InstallJobStatus",
    "PackageCacheMetadata",
]
