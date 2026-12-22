# src/domain/access Specification (recovered)

> Status: **recovered**. Derived by Opennheimer from the code, tests and documentation of `src/domain/access/` at commit `5c79958531f0`. It describes what the code does today, not what it should do. A person confirms it on the project page in Opennheimer, or corrects it in this pull request first; until then it stays marked recovered (OPN-PRJ-004).

## Purpose

Split a composed access code into (room_pin, person_code).

## Requirements

### Requirement: src/domain/access/parser parse

_Status: recovered_

The system SHALL provide the function `parse` of `src/domain/access/parser`, with the behaviour its tests show.

- Code: [`src/domain/access/parser.py:6`](../../../src/domain/access/parser.py)
- Tests: [`tests/test_access.py`](../../../tests/test_access.py)

#### Scenario: parse preserves leading zeroes and trims whitespace
- **GIVEN** the code of `src/domain/access/parser` as it is
- **WHEN** `tests/test_access.py::test_parse_preserves_leading_zeroes_and_trims_whitespace` runs
- **THEN** it passes (supported by [`tests/test_access.py:12`](../../../tests/test_access.py))

#### Scenario: parse rejects bad codes
- **GIVEN** the code of `src/domain/access/parser` as it is
- **WHEN** `tests/test_access.py::test_parse_rejects_bad_codes` runs
- **THEN** it passes (supported by [`tests/test_access.py:21`](../../../tests/test_access.py))

### Requirement: src/domain/access/service execute

_Status: recovered_

The system SHALL provide the function `execute` of `src/domain/access/service`, with the behaviour its tests show.

- Code: [`src/domain/access/service.py:31`](../../../src/domain/access/service.py)
- Tests: [`tests/test_access.py`](../../../tests/test_access.py)

### Requirement: src/domain/access/service set_root_person

_Status: recovered_

The system SHALL provide the function `set_root_person` of `src/domain/access/service`, with the behaviour its tests show.

- Code: [`src/domain/access/service.py:109`](../../../src/domain/access/service.py)
- Tests: [`tests/test_access.py`](../../../tests/test_access.py)

### Requirement: src/domain/access/validator ValidationResult

_Status: recovered_

The system SHALL provide the class `ValidationResult` of `src/domain/access/validator`, with the behaviour its tests show.

- Code: [`src/domain/access/validator.py:13`](../../../src/domain/access/validator.py)
- Tests: [`tests/test_access.py`](../../../tests/test_access.py)

#### Scenario: validation denial reasons
- **GIVEN** the code of `src/domain/access/validator` as it is
- **WHEN** `tests/test_access.py::test_validation_denial_reasons` runs
- **THEN** it passes (supported by [`tests/test_access.py:32`](../../../tests/test_access.py))

#### Scenario: validation allows current permission
- **GIVEN** the code of `src/domain/access/validator` as it is
- **WHEN** `tests/test_access.py::test_validation_allows_current_permission` runs
- **THEN** it passes (supported by [`tests/test_access.py:57`](../../../tests/test_access.py))

### Requirement: src/domain/access/validator validate

_Status: recovered_

The system SHALL provide the function `validate` of `src/domain/access/validator`, with the behaviour its tests show.

- Code: [`src/domain/access/validator.py:18`](../../../src/domain/access/validator.py)
- Tests: [`tests/test_access.py`](../../../tests/test_access.py)
