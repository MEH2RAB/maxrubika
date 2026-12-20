from datetime import datetime
from typing import Optional, TYPE_CHECKING
import re

if TYPE_CHECKING:
    import maxrubika

class DownloadAvatar:
    async def download_avatar(
        self: "maxrubika.Rubino",
        target_profile: str,
        save_as: bool = True,
        file_name: Optional[str] = None,
        my_profile: Optional[str] = None
    ):
        """
        Download the avatar of a profile.

        Parameters:
            target_profile (str): The profile ID or username.
            save_as (bool, optional): If True, save the file to disk; if False, return raw bytes. Default is True.
            file_name (str, optional): Base name for the saved file (without extension). If not provided, the current date and time are used.
            my_profile (str, optional): The profile that requests. Defaults to self.profile_id.

        Returns:
            Contains 'file' (saved path if save_as=True, otherwise dict with 'file_name' and 'content').
        """
        import aiohttp
        from ..data import Data
        from .exceptions import NoAvatar, ServerError

        profile_data = await self.get_profile_info(
            target_profile=target_profile,
            my_profile=my_profile
        )

        if isinstance(profile_data, dict):
            profile_data = Data(profile_data)

        avatar_url = profile_data.find_keys('main_avatar_url')

        if not avatar_url:
            message = "This profile has no avatar."
            raise NoAvatar()

        if file_name is None:
            file_name = datetime.now().strftime('%Y%m%d_%H%M%S')

        current_name = f"{file_name}.jpg"

        async with aiohttp.ClientSession() as session:
            async with session.get(avatar_url) as resp:
                if resp.status != 200:
                    raise ServerError()
                content = await resp.read()

        if save_as:
            with open(current_name, 'wb') as f:
                f.write(content)
            result_value = current_name
        else:
            result_value = {
                'file_name': current_name,
                'content': content
            }

        result_dict = {
            'status': 'OK',
            'file': result_value
        }

        if getattr(self, 'as_dict', False):
            return result_dict
        return Data(result_dict)