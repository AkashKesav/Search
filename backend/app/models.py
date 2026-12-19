from typing import Literal

from pydantic import BaseModel, Field

ApplicationStatus = Literal["saved", "applied", "interview", "offer", "rejected", "withdrawn"]
JobStatus = Literal["OPEN", "CLOSED", "FILLED", "EXPIRED"]
SearchFrequency = Literal["daily", "weekly"]
ACTIVE_STATUSES = {"saved", "applied", "interview", "offer"}


class JobIn(BaseModel):
    jobId: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=300)
    company: str = Field(min_length=1, max_length=200)
    location: str = ""
    country: str = ""
    remote: bool = False
    seniority: str = "mid"
    visaSponsorship: bool = False
    salaryMin: int | None = None
    salaryMax: int | None = None
    deadline: int | None = None
    tags: list[str] = Field(default_factory=list)
    description: str = ""
    status: JobStatus = "OPEN"
    postedAt: int
    url: str = ""


class ProfileUpdate(BaseModel):
    skills: list[str] | None = None
    targetRoles: list[str] | None = None
    locations: list[str] | None = None
    needsVisaSponsorship: bool | None = None
    resumeText: str | None = Field(default=None, max_length=20000)
    emailOptIn: bool | None = None


class ApplicationCreate(BaseModel):
    jobId: str = Field(min_length=1, max_length=128)
    status: ApplicationStatus = "saved"
    notes: str = Field(default="", max_length=5000)


class ApplicationUpdate(BaseModel):
    status: ApplicationStatus | None = None
    notes: str | None = Field(default=None, max_length=5000)


class SavedSearchFilters(BaseModel):
    q: str = ""
    remote: bool | None = None
    seniority: str | None = None
    visa: bool | None = None
    country: str | None = None
    minSalary: int | None = None
    tags: list[str] = Field(default_factory=list)
    deadlineBefore: int | None = None


class SavedSearchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    filters: SavedSearchFilters = Field(default_factory=SavedSearchFilters)
    frequency: SearchFrequency = "daily"
    enabled: bool = True


class SavedSearchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    filters: SavedSearchFilters | None = None
    frequency: SearchFrequency | None = None
    enabled: bool | None = None


class AgentRunCreate(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    clientRequestId: str | None = Field(default=None, max_length=128)


class ConfirmActionsRequest(BaseModel):
    actionIds: list[str] | None = None


class UnsubscribeRequest(BaseModel):
    token: str


class AdminJobsRequest(BaseModel):
    jobs: list[JobIn]
