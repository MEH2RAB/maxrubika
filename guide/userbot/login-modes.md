# Login Mode

The `login_mode` parameter, added in version **1.23.0** to the `Messenger` and `Shad` classes, lets you specify the account login type and session creation method.

This parameter accepts two values:

- **`terminal`** (default): If no session exists, the phone number and login code are requested from you in the terminal.
- **`manual`**: Use this mode if you want to log in directly without using the terminal.

## Manual Mode

In this mode, only two methods are available:

- `request_login`
- `verify_login`

### Example 1 — Using the `request_login` result

```python
from maxrubika import Messenger

with Messenger(login_mode="manual") as app:
    result = app.request_login(phone_number="09111111111", password=None)
    print(result)

    app.verify_login(code="Code", login_result=result)
```

### Example 2 — Using the `request_login` fields

```python
from maxrubika import Messenger

with Messenger(login_mode="manual") as app:
    result = app.request_login(phone_number="09111111111", password=None)
    print(result)

    app.verify_login(
        code="Code",
        phone_number=result.phone_number,
        phone_code_hash=result.phone_code_hash,
    )
```

## Notes

- The `verify_login` method accepts an optional parameter named `session_name`. If not provided, the **first 10 characters of auth** are used as the session name.
- If `request_login` returns a `status` field equal to **`SendPassKey`**, it means your account has two-step verification and the password was not provided in the `password` parameter.
- If `request_login` returns a `status` field equal to **`InvalidPassKey`**, it means the entered two-step verification password is incorrect.
- If any of the `session`, `string_session`, `auth`, or `private_key` parameters are provided in the constructor, the `manual` mode is ignored and login is performed through the terminal.

## Examples
- [Manual mode example](https://github.com/MEH2RAB/maxrubika/blob/main/examples/userbot/login_manual.py)
- [Terminal mode example](https://github.com/MEH2RAB/maxrubika/blob/main/examples/userbot/create_session_interactive.py)