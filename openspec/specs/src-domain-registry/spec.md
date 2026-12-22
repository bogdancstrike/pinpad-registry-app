# src/domain/registry Specification (recovered)

> Status: **recovered**. Derived by Opennheimer from the code, tests and documentation of `src/domain/registry/` at commit `5c79958531f0`. It describes what the code does today, not what it should do. A person confirms it on the project page in Opennheimer, or corrects it in this pull request first; until then it stays marked recovered (OPN-PRJ-004).

## Purpose

Append-only registry / audit events + query helpers.

## Requirements

### Requirement: src/domain/registry/service register_granted

_Status: recovered_

The system SHALL provide the function `register_granted` of `src/domain/registry/service`, with the behaviour its tests show.

- Code: [`src/domain/registry/service.py:11`](../../../src/domain/registry/service.py)
- Tests: [`tests/test_registry.py`](../../../tests/test_registry.py)

### Requirement: src/domain/registry/service register_denied

_Status: recovered_

The system SHALL provide the function `register_denied` of `src/domain/registry/service`, with the behaviour its tests show.

- Code: [`src/domain/registry/service.py:30`](../../../src/domain/registry/service.py)
- Tests: [`tests/test_registry.py`](../../../tests/test_registry.py)

### Requirement: src/domain/registry/service register_error

_Status: recovered_

The system SHALL provide the function `register_error` of `src/domain/registry/service`, with the behaviour its tests show.

- Code: [`src/domain/registry/service.py:47`](../../../src/domain/registry/service.py)
- Tests: [`tests/test_registry.py`](../../../tests/test_registry.py)

### Requirement: src/domain/registry/service list_events

_Status: recovered_

The system SHALL provide the function `list_events` of `src/domain/registry/service`, with the behaviour its tests show.

- Code: [`src/domain/registry/service.py:81`](../../../src/domain/registry/service.py)
- Tests: [`tests/test_registry.py`](../../../tests/test_registry.py)
