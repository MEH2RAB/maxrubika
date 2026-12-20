from typing import Optional, List, TYPE_CHECKING

if TYPE_CHECKING:
    import maxrubika

class SetWebhook:
    async def set_webhook(
        self: "maxrubika.Bot",
        base_url: str,
        endpoints: Optional[List[str]] = None
    ):
        """
        Set webhook URL for the bot.

        This is a convenience wrapper around `register_all_endpoints`.

        Parameters:
            base_url (str): Base URL of your server (e.g. `"https://myserver.com"`). The path `/wk` will be appended automatically.
            endpoints (list of str, optional): Which endpoints to register. If None, registers all five. Defaults to None.

        Returns:
            Responses for each registration call.
        """
        return await self.register_all_endpoints(
            base_url=base_url,
            endpoints=endpoints
        )