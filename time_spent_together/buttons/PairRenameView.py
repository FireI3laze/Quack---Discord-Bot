import discord

class PairRenameView(discord.ui.View):
    def __init__(self, tracker, requester_id: int, target_id: int, new_name: str):
        super().__init__(timeout=60)
        self.tracker = tracker
        self.requester_id = requester_id
        self.target_id = target_id
        self.new_name = new_name

    @discord.ui.button(label="Confirm Rename", style=discord.ButtonStyle.green)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        # ❗ Nur der getaggte Partner darf bestätigen
        if interaction.user.id != self.target_id:
            await interaction.response.send_message(
                "Only the mentioned user can confirm this rename.",
                ephemeral=True
            )
            return

        # 🔹 Prüfen, ob ein anderes Pair schon den Namen hat
        for pair in self.tracker.pairs.values():
            if pair.get("name") == self.new_name:
                await interaction.response.edit_message(
                    content=f"⚠️ Another pair already has the name **{self.new_name}**.",
                    view=None
                )
                return

        # 🔹 Das Pair finden, an dem beide beteiligt sind
        target_pair_id = None
        for pid, pair in self.tracker.pairs.items():
            members = pair.get("members", [])
            if self.requester_id in members and self.target_id in members:
                target_pair_id = pid
                break

        if not target_pair_id:
            await interaction.response.edit_message(
                content="⚠️ This pair no longer exists.",
                view=None
            )
            return

        # ✅ Name ändern
        self.tracker.pairs[target_pair_id]["name"] = self.new_name
        from time_spent_together.data_control.storage import save_data
        save_data(self.tracker.serialize())

        await interaction.response.edit_message(
            content=f"✅ Pair renamed successfully to **{self.new_name}**!",
            view=None
        )

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True