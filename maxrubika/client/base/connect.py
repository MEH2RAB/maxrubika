from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import maxrubika

class Connect:
    async def connect(self: "maxrubika.Messenger"):
        """
        Establish a connection to the Rubika API.

        Creates an Api instance and loads stored session information
        (auth, guid, private_key, user_agent) if available.

        Returns:
            Messenger instance with active connection.
        """
        from ..core.api import Api

        self.connection = Api(client=self)

        if not self.connection.api_url or not self.connection.wss_url:
            await self.connection.get_dcs()

        information = self.session.information()
        if information:
            self.logger.info(
                "the session information was read (phone=%s, guid=%s)",
                information[0], information[2],
            )
        else:
            self.logger.info("no session information found")

        if information:
            self.auth = information[1]
            self.guid = information[2]
            self.private_key = information[4]

            if isinstance(information[3], str):
                self.user_agent = information[3] or self.user_agent

        return self