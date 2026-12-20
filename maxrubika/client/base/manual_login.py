import os
import re
from typing import Optional, TYPE_CHECKING

from ..core.phone_utils import convert_farsi_digits, normalize_phone_number

if TYPE_CHECKING:
    import maxrubika

class LoginResult:
    def __init__(self, status, send_type=None, phone_code_hash=None, phone_number=None):
        self.status = status
        self.send_type = send_type
        self.phone_code_hash = phone_code_hash
        self.phone_number = phone_number

    def __repr__(self):
        return (
            f"LoginResult(status={self.status!r}, send_type={self.send_type!r}, "
            f"phone_code_hash={self.phone_code_hash!r}, phone_number={self.phone_number!r})"
        )

class ManualLogin:
    async def request_login(
        self: "maxrubika.Messenger",
        phone_number: str,
        password: Optional[str] = None,
    ) -> LoginResult:
        """
        Login step 1 (manual mode).

        - Normalizes the phone number
        - Connects if needed
        - Sends the login code (with or without password)
        - Returns a LoginResult containing status, send_type,
          phone_code_hash, and the normalized phone_number
        """
        from ...data import Data
        from ..exceptions import InvalidInput

        if not hasattr(self, 'connection'):
            await self.connect()

        normalized = normalize_phone_number(phone_number)
        if normalized is None:
            raise InvalidInput("Invalid phone number.")

        if password is not None:
            result = await self.send_code(phone_number=normalized, pass_key=password)
        else:
            result = await self.send_code(phone_number=normalized)

        if isinstance(result, dict):
            result = Data(result)

        return LoginResult(
            status=getattr(result, 'status', None),
            send_type=getattr(result, 'send_type', None),
            phone_code_hash=getattr(result, 'phone_code_hash', None),
            phone_number=normalized,
        )

    async def verify_login(
        self: "maxrubika.Messenger",
        code: str,
        phone_number: Optional[str] = None,
        phone_code_hash: Optional[str] = None,
        login_result: Optional[LoginResult] = None,
        session_name: Optional[str] = None,
    ):
        """
        Login step 2 (manual mode).

        Can be called in two ways:
          verify_login("123456", phone_number=..., phone_code_hash=...)
          verify_login("123456", login_result=result)

        Optionally pass `session_name` to choose the session file name.
        If omitted, it falls back to `maxrubika_<auth[:10]>`.
        """
        from ...data import Data
        from ..core.cipher import Cipher
        from ..core.session import Session
        from ..exceptions import InvalidInput, InvalidAccess
        from .. import Methods as method
        from Crypto.PublicKey import RSA
        from Crypto.Signature import pkcs1_15
        from rich.console import Console
        from rich.text import Text

        code = convert_farsi_digits(str(code))
        code = re.sub(r'\D', '', code)
        if not code:
            raise InvalidInput("Invalid verification code.")

        if login_result is not None:
            phone_number = login_result.phone_number
            phone_code_hash = login_result.phone_code_hash

        if phone_number is None or phone_code_hash is None:
            message = "You must provide either 'login_result' or both 'phone_number' and 'phone_code_hash'."
            raise InvalidAccess(message)

        normalized = normalize_phone_number(phone_number)
        if normalized is None:
            raise InvalidInput("Invalid phone number.")

        public_key, self.private_key = Cipher.create_keys()

        result = await self.sign_in(
            phone_code=code,
            phone_number=normalized,
            phone_code_hash=phone_code_hash,
            public_key=public_key,
        )
        if isinstance(result, dict):
            result = Data(result)

        if result.status == 'OK':
            result.auth = Cipher.decrypt_RSA_OAEP(self.private_key, result.auth)
            self.key = Cipher.passphrase(result.auth)
            self.auth = result.auth
            self.decode_auth = Cipher.decode_auth(self.auth)
            self.import_key = pkcs1_15.new(RSA.import_key(self.private_key.encode()))
            self.guid = result.user_guid

            if getattr(self, 'session', None) is None or not getattr(self.session, 'filename', None):
                chosen_name = session_name or f"maxrubika_{self.auth[:10]}"
                self.session_name = chosen_name
                self.session_path = chosen_name
                self.session = Session(chosen_name, create_file=True)

            self.session.insert(
                auth=self.auth,
                guid=result.user_guid,
                user_agent=self.user_agent,
                phone_number=result.phone,
                private_key=self.private_key,
            )

            session_path = os.path.abspath(f"{self.session_path}.maxrubika") if getattr(self, 'session_path', None) else None
            if session_path:
                console = Console()
                session_text = Text()
                session_text.append("\nSession saved to ", style="green")
                session_text.append(session_path, style="bold green")
                session_text.append("\n")
                console.print(session_text)

            device_model = (
                os.path.basename(self.session_name)
                if getattr(self, 'session_name', None)
                else "manual_login"
            )
            await method.register_device(self,device_model)
            await method.get_me(self)
            await method.get_chats(self, all_pages=False)

            return self

        return result