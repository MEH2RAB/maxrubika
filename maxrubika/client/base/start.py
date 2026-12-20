import os
import re
from typing import Optional, TYPE_CHECKING

from rich.console import Console
from rich.text import Text

if TYPE_CHECKING:
    import maxrubika

console = Console()

class Start:
    async def start(self: "maxrubika.Messenger", phone_number: Optional[str] = None):
        """
        Start the client, handling authentication and registration.

        Parameters:
            phone_number (str, optional): Phone number for registration.

        Returns:
            The initialized client instance.
        """
        from ...data import Data
        from ..core.phone_utils import convert_farsi_digits, normalize_phone_number
        from ..core.cipher import Cipher
        from ..core.configs import (
            PLATFORMS,
            RUBIKA_PLATFORM_NAMES,
            RUBIKA_PLATFORM_ALIASES,
            SHAD_PLATFORM_NAMES,
            SHAD_PLATFORM_ALIASES,
            PLATFORM_NAME_TO_KEY
        )
        from ..exceptions import (
            InvalidInput,
            NotRegistered,
            InvalidAccess
        )
        from .. import Methods as method
        from Crypto.PublicKey import RSA
        from Crypto.Signature import pkcs1_15

        if getattr(self, '_manual', False):
            if not hasattr(self, 'connection'):
                await self.connect()
            return self

        if not hasattr(self, 'connection'):
            await self.connect()

        current_platform = self.DEFAULT_PLATFORM['platform']

        if self._original_platform in SHAD_PLATFORM_ALIASES:
            platform_names = SHAD_PLATFORM_NAMES
            current_name = SHAD_PLATFORM_ALIASES[self._original_platform]
        else:
            platform_names = RUBIKA_PLATFORM_NAMES
            if self._original_platform in RUBIKA_PLATFORM_ALIASES:
                current_name = RUBIKA_PLATFORM_ALIASES[self._original_platform]
            else:
                current_name = current_platform

        tried_platforms = [current_name]
        for p in platform_names:
            if p not in tried_platforms:
                tried_platforms.append(p)

        try:
            if self.API_VERSION == 5:
                if self.auth is None:
                    raise NotRegistered
            else:
                if self.auth is None or self.private_key is None:
                    raise NotRegistered

            self.decode_auth = Cipher.decode_auth(self.auth)

            if self.private_key is not None:
                self.import_key = pkcs1_15.new(RSA.import_key(self.private_key.encode()))

            for platform in tried_platforms:
                if platform != self.DEFAULT_PLATFORM['platform']:
                    config_key = PLATFORM_NAME_TO_KEY.get(platform, platform.lower())

                    config = PLATFORMS.get(config_key, {})
                    self.DEFAULT_PLATFORM['platform'] = config.get('platform', platform)
                    self.DEFAULT_PLATFORM['app_version'] = config.get('app_version', '4.4.33')
                    self.DEFAULT_PLATFORM['package'] = config.get('package', 'web.rubika.ir')

                    if hasattr(self, 'connection'):
                        platform_config = config.get('headers', {})
                        if self.DEFAULT_PLATFORM['platform'] == "Android":
                            self.connection.headers.pop("origin", None)
                            self.connection.headers.pop("referer", None)
                        self.connection.headers.update(platform_config)

                try:
                    result = await method.get_me(self)
                    if isinstance(result, dict):
                        result = Data(result)
                    self.guid = result.user_guid
                    self.logger.info('user', extra={'guid': result})
                    return self

                except (InvalidInput, InvalidAccess, NotRegistered):
                    continue

            raise NotRegistered

        except (InvalidInput, InvalidAccess, NotRegistered):
            if not self.continue_on_error:
                raise
            config = PLATFORMS.get(self._original_platform, {})
            self.DEFAULT_PLATFORM['platform'] = current_platform
            self.DEFAULT_PLATFORM['app_version'] = config.get('app_version', '4.4.33')
            self.DEFAULT_PLATFORM['package'] = config.get('package', 'web.rubika.ir')

        while True:
            if phone_number is None:
                phone_text = Text()
                phone_text.append("Enter phone number (e.g., +989123456789): ", style="cyan")
                console.print(phone_text, end='')
                phone_number = input()

            phone_number = normalize_phone_number(phone_number)
            if phone_number is None:
                phone_number = None
                continue

            is_phone_number_true = True
            while is_phone_number_true:
                confirm_text = Text()
                confirm_text.append("\nIs the ", style="cyan")
                confirm_text.append(phone_number, style="bold yellow")
                confirm_text.append(" correct? (y/n): ", style="cyan")
                console.print(confirm_text, end='')
                if input().lower() == 'y':
                    is_phone_number_true = False
                else:
                    retry_text = Text()
                    retry_text.append("\nEnter phone number (e.g., +989123456789): ", style="cyan")
                    console.print(retry_text, end='')
                    phone_number = input()
                    phone_number = normalize_phone_number(phone_number)
                    if phone_number is None:
                        phone_number = None
                        break

            if phone_number is None:
                continue

            try:
                result = await self.send_code(phone_number=phone_number)
                if isinstance(result, dict):
                    result = Data(result)
                break
            except InvalidInput:
                console.print("\nInvalid phone number! Please enter a valid number.\n", style="bright_red")
                phone_number = None

        async def request_code(phone_number, pass_key=None):
            if pass_key is not None:
                res = await self.send_code(phone_number=phone_number, pass_key=pass_key)
            else:
                res = await self.send_code(phone_number=phone_number)
            if isinstance(res, dict):
                res = Data(res)

            if res.status == 'SendPassKey':
                while True:
                    hint = getattr(res, 'hint_pass_key', None)
                    if hint:
                        pass_text = Text()
                        pass_text.append("\nEnter 2-step verification password (hint: ", style="cyan")
                        pass_text.append(hint, style="bold yellow")
                        pass_text.append("): ", style="cyan")
                        console.print(pass_text, end='')
                    else:
                        pass_text = Text()
                        pass_text.append("\nEnter 2-step verification password: ", style="cyan")
                        console.print(pass_text, end='')
                    pk = input()

                    if not pk:
                        console.print("\nPassword cannot be empty!", style="bright_red")
                        continue

                    res = await self.send_code(phone_number=phone_number, pass_key=pk)
                    if isinstance(res, dict):
                        res = Data(res)

                    if res.status == 'InvalidPassKey':
                        console.print("\nIncorrect password! Try again.", style="bright_red")
                        continue

                    break
            return res

        result = await request_code(phone_number)
        saved_phone_code_hash = getattr(result, 'phone_code_hash', None)

        if saved_phone_code_hash is None:
            raise InvalidAccess("Failed to get 'phone_code_hash'.")

        public_key, self.private_key = Cipher.create_keys()
        phone_code = None
        first_prompt = True

        while True:
            if first_prompt:
                if hasattr(result, 'send_type') and result.send_type:
                    code_text = Text()
                    if result.send_type == 'SMS':
                        code_text.append("\nVerification code has been sent to you via ", style="cyan")
                        code_text.append("SMS", style="bold yellow")
                        code_text.append(", please enter the code: ", style="cyan")
                    elif result.send_type == 'Internal':
                        code_text.append("\nVerification code has been sent to you via ", style="cyan")
                        code_text.append("'Login Notifications'", style="bold yellow")
                        code_text.append(" service, please check your account and enter the code: ", style="cyan")
                    elif result.send_type == 'CallCode':
                        code_text.append("\nVerification code will be announced to you via a ", style="cyan")
                        code_text.append("phone call", style="bold yellow")
                        code_text.append(", please answer that call and enter the code: ", style="cyan")
                    else:
                        code_text.append("\nVerification code sent via ", style="cyan")
                        code_text.append(result.send_type, style="bold yellow")
                        code_text.append(", please enter the code: ", style="cyan")
                    console.print(code_text, end='')
                else:
                    code_text = Text()
                    code_text.append("\nPlease enter the verification code: ", style="cyan")
                    console.print(code_text, end='')
                first_prompt = False
            else:
                error_text = Text()
                error_text.append("\nCode is incorrect, please enter correct code: ", style="bright_red")
                console.print(error_text, end='')

            phone_code = input()
            phone_code = convert_farsi_digits(phone_code)
            phone_code = re.sub(r'\D', '', phone_code)

            if not phone_code:
                continue

            result = await self.sign_in(
                phone_code=phone_code,
                phone_number=phone_number,
                phone_code_hash=saved_phone_code_hash,
                public_key=public_key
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

                self.session.insert(
                    auth=self.auth,
                    guid=result.user_guid,
                    user_agent=self.user_agent,
                    phone_number=result.phone,
                    private_key=self.private_key
                )

                session_path = os.path.abspath(f"{self.session_path}.maxrubika")
                session_text = Text()
                session_text.append("\nSession saved to ", style="green")
                session_text.append(session_path, style="bold green")
                session_text.append("\n")
                console.print(session_text)

                device_model = os.path.basename(self.session_name)
                await method.register_device(self, device_model)
                await method.get_me(self)
                await method.get_chats(self, all_pages=False)
                return self

            elif result.status == 'CodeIsInvalid':
                continue

            elif result.status == 'CodeIsExpired':
                expired_text = Text()
                expired_text.append("\nCode expired. Resend login code? (y/n): ", style="bright_red")
                console.print(expired_text, end='')
                answer = input().strip().lower()
                if answer == 'y':
                    result = await request_code(phone_number)
                    saved_phone_code_hash = getattr(result, 'phone_code_hash', None)
                    if saved_phone_code_hash is None:
                        raise InvalidAccess("Failed to get 'phone_code_hash'.")
                    first_prompt = True
                    continue
                else:
                    break

            else:
                error_text = Text()
                error_text.append("\nSign in failed: ", style="bright_red")
                error_text.append(str(result.status), style="red")
                console.print(error_text)
                break

        return self