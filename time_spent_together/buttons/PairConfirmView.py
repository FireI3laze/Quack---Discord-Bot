import discord

from time_spent_together.data_control.storage import save_data
from time_spent_together.voice_tracker import make_pair_id


class PairConfirmView(discord.ui.View):
    def __init__(self, tracker, requester_id: int, target_id: int, pair_name: str):
        super().__init__(timeout=60)
        self.tracker = tracker
        self.requester_id = requester_id
        self.target_id = target_id
        self.pair_name = pair_name

    @discord.ui.button(label="Confirm Pair", style=discord.ButtonStyle.green)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        # ❗ Nur die getaggte Person darf bestätigen
        if interaction.user.id != self.target_id:
            await interaction.response.send_message(
                "Only the mentioned user can confirm this request.",
                ephemeral=True
            )
            return

        # ❌ Prüfen, ob einer der beiden jetzt schon ein Pair mit diesem Namen hat
        for pair in self.tracker.pairs.values():
            if pair.get("name") == self.pair_name:
                if self.requester_id in pair["members"] or self.target_id in pair["members"]:
                    await interaction.response.edit_message(
                        content="⚠️ One of you is already in a pair with this name.",
                        view=None
                    )
                    return

        # ❌ Prüfen, ob die beiden schon ein Pair bilden (anderer Name)
        for pair in self.tracker.pairs.values():
            members = pair.get("members", [])
            if self.requester_id in members and self.target_id in members:
                await interaction.response.edit_message(
                    content="⚠️ You are already in a pair together (even with a different name).",
                    view=None
                )
                return

        # ✅ Paar registrieren
        # In PairConfirmView.confirm
        created = self.tracker.register_pair(self.requester_id, self.target_id, name=self.pair_name)
        if not created:
            await interaction.response.edit_message(
                content="⚠️ This pair already exists.",
                view=None
            )
            return

        # Embed IDs setzen
        if self.embed_channel_id is None or self.embed_message_id is None:
            await interaction.response.edit_message(
                content=f"✅ Pair successfully registered with name **{self.pair_name}**!",
                view=None
            )
            return

        pair_id = make_pair_id(self.requester_id, self.target_id)
        self.tracker.pairs[pair_id]["embed_channel_id"] = self.embed_channel_id
        self.tracker.pairs[pair_id]["embed_message_id"] = self.embed_message_id
        save_data(self.tracker.serialize())

        await interaction.response.edit_message(
            content=f"✅ Pair successfully registered with name **{self.pair_name}**. An updating embed will replace this message shortly!",
            view=None
        )

    async def on_timeout(self):
        # Buttons deaktivieren nach Timeout
        for child in self.children:
            child.disabled = True