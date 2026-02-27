from discord.ext import commands

from services.embed_service import EmbedService


class TrackerEvents(commands.Cog):
    def __init__(self, bot, tracker, embed_service: EmbedService):
        self.bot = bot
        self.tracker = tracker
        self.embed_service = embed_service  # <-- Instanz, kein Modul

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        if member.bot:
            return
        self.tracker.update_tracking_state(member.guild)
        await self.embed_service.request_update()

async def setup(bot):
    pass