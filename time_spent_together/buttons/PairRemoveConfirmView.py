import discord
import os
import shutil

from time_spent_together.data_control.storage import save_data

class PairRemoveConfirmView(discord.ui.View):
    def __init__(self, tracker, pair_id, members, pair_name):
        super().__init__(timeout=None)
        self.tracker = tracker
        self.pair_id = pair_id
        self.members = members
        self.pair_name = pair_name

    @discord.ui.button(label="Confirm", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        pair_data = self.tracker.pairs.get(self.pair_id)
        if not pair_data:
            await interaction.response.send_message("⚠️ Pair not found.", ephemeral=True)
            return

        # =============================
        # 🔹 1. Embed löschen (falls vorhanden)
        # =============================
        channel_id = pair_data.get("embed_channel_id")
        message_id = pair_data.get("embed_message_id")

        if channel_id and message_id:
            channel = interaction.client.get_channel(channel_id)
            if channel:
                try:
                    msg = await channel.fetch_message(message_id)
                    await msg.delete()
                except discord.NotFound:
                    pass
                except Exception as e:
                    print(f"Error deleting embed message: {e}")

        # =============================
        # 🔹 2. Datenordner löschen
        # =============================
        pair_folder = os.path.join("libs", "data", self.pair_id)

        if os.path.exists(pair_folder):
            try:
                shutil.rmtree(pair_folder)
                print(f"Deleted data folder for pair {self.pair_id}")
            except Exception as e:
                print(f"Error deleting pair folder {pair_folder}: {e}")

        # =============================
        # 🔹 3. Pair aus Tracker entfernen
        # =============================
        self.tracker.pairs.pop(self.pair_id, None)
        save_data(self.tracker.serialize())

        await interaction.response.send_message(
            f"✅ Pair **{self.pair_name}** has been permanently deleted.",
            ephemeral=False
        )

        self.stop()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("❌ Deletion cancelled.", ephemeral=True)
        self.stop()