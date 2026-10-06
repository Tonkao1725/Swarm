"""Gate 1 scalar task/accounting transactions, independent of Gate 2."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AccountingRequest:
    scout_id: int
    operation: str
    acquisition_id: str | None = None


@dataclass(frozen=True, slots=True)
class AccountingAck:
    applied: bool
    amount: float = 0.
    complete: bool = False
    time_s: float = 0.
    trip_complete: bool = False


@dataclass(frozen=True, slots=True)
class EnergyAck:
    before: float
    consumed: float
    depleted_started: bool


@dataclass(frozen=True, slots=True)
class NestAck:
    before: float
    amount: float
    after: float
