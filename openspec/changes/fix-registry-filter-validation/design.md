# Design

- New `BadRequestError(PinpadError)`: `status_code = 400`, `code = "invalid_parameter"`,
  raised with `details={"parameter": <name>}`. The existing JSON shape
  `{error, message, details}` is reused, so no new error envelope.
- Integer parameters (`page`, `size`): parsed with a strict integer read; an empty string,
  a non-integer or a fraction (`1.5`) raises `BadRequestError`. Parsed values then go through
  the existing clamping.
- Date parameters (`from`, `to`): a value matching `YYYY-MM-DD` exactly is a date. For `from`
  it means start of that day (as today). For `to` it means `created_at < (date + 1 day)`.
  Any other value is read with `datetime.fromisoformat`; if that fails, or the value carries a
  UTC offset (the stored timestamps are naive), it raises `BadRequestError` for that parameter.
- The validation runs before any database query.
