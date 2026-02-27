from config import GUILD_ID
from time_spent_together.embed_builder import build_embed

class EmbedService:
    def __init__(self, bot, tracker, storage):
        self.bot = bot
        self.tracker = tracker
        self.storage = storage
        self.embed_update_pending = False
        self.embed_last_update = None

    async def request_update(self):
        self.embed_update_pending = True

    async def update(self):
        for pair_id, pair in self.tracker.pairs.items():
            channel_id = pair.get("embed_channel_id")
            message_id = pair.get("embed_message_id")
            if not channel_id or not message_id:
                continue
            channel = self.bot.get_channel(channel_id)
            if not channel:
                continue
            members = pair["members"]
            embed = build_embed(self.tracker, self.bot.get_guild(GUILD_ID), members[0], members[1])  #todo GUILD_ID darf nicht statisch sein
            try:
                msg = await channel.fetch_message(message_id)
                await msg.edit(content=None, embed=embed)
            except:
                msg = await channel.send(embed=embed)
                pair["embed_message_id"] = msg.id
                self.storage.save_pairs(self.tracker.serialize())