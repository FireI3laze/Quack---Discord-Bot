import asyncio
import logging
import signal

from discord.ext import commands, tasks
from cogs.tracker_events import TrackerEvents
from config import *
from minecraftStats.leaderboard import build_leaderboard, get_surrounding_leaderboard, format_leaderboard
from services.embed_service import EmbedService
from discord import Embed


from discord import app_commands, Interaction
import discord

from minecraftStats import ftp_downloader, constants

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True
intents.voice_states = True

handler = logging.FileHandler(filename='discord.log', encoding='utf-8', mode='w')

from container import AppContainer

# Statt einzelner Tracker/Storage-Instanzen
app = AppContainer()
tracker = app.tracker
storage = app.storage

class Quack(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix=">", intents=intents)
        self.app = app


bot = Quack()

GUILD = discord.Object(id=GUILD_ID) #todo temp

has_initialized = False

embed_update_pending = False
embed_last_update = None
IMMEDIATE_WINDOW = 2
EMBED_UPDATE_COOLDOWN = 2

embed_service = EmbedService(bot, tracker, storage)

async def main():
    # ================= Cog laden =================
    # TrackerEvents bekommt Bot, Tracker & EmbedService
    await bot.load_extension("cogs.pair_commands")
    await bot.load_extension("cogs.tracker_events")
    await bot.add_cog(TrackerEvents(bot, tracker, embed_service))

    print("Cogs loaded")

if __name__ == "__main__":
    asyncio.run(main())

@bot.event
async def on_ready():
    global has_initialized

    if has_initialized:
        print("🔁 Reconnected")
    else:
        has_initialized = True
        print("🤖 Bot ready")

    '''
    guild_commands = await bot.tree.sync(guild=GUILD)
    print(f"✅ Test guild synced {len(guild_commands)} commands.")
    for command in guild_commands:
        print("/" + command.name)
    '''

    await bot.tree.sync(guild=GUILD)
    print("Synced test guild commands.")

    if not embed_update_worker.is_running():
        embed_update_worker.start()

    await sync_voice_state_on_start()

    synced = await bot.tree.sync()
    print(f"🌍 Globally synced {len(synced)} application commands.")
    #for command in synced:
        #print("/" + command.name)

    ftp_downloader.download_stats_via_ftp_sync()
    ftp_downloader.usercache.load_usercache()

@bot.event
async def on_guild_join(guild: discord.Guild):
    try:
        synced = await bot.tree.sync(guild=guild)
        print(f"➕ Synced {len(synced)} commands in new guild: {guild.name}")
    except Exception as e:
        print(f"❌ Failed to sync in {guild.name}: {e}")

async def sync_voice_state_on_start():
    guild = bot.get_guild(GUILD_ID)
    if not guild:
        return

    print("Trying to Update Tracking State")
    tracker.update_tracking_state(guild)
    print("Tracking State Updated")
    await embed_service.request_update()

@tasks.loop(seconds=2)
async def embed_update_worker():
    if embed_service.embed_update_pending:
        await embed_service.update()
        embed_service.embed_update_pending = False



# === Slash Commands ===#
@bot.tree.command(
    name="purge",
    description="Delete a number of messages in this channel"
)
@app_commands.describe(
    amount="Number of messages to delete (1–100)"
)
async def purge(interaction: Interaction, amount: int):

    # 🔹 Nur TextChannel erlauben
    if not isinstance(interaction.channel, discord.TextChannel):
        await interaction.response.send_message(
            "⚠️ This command can only be used in text channels.",
            ephemeral=True
        )
        return

    # 🔹 Limit prüfen (Discord erlaubt max. 100 pro Bulk)
    if amount < 1 or amount > 100:
        await interaction.response.send_message(
            "⚠️ You can delete between 1 and 100 messages.",
            ephemeral=True
        )
        return

    # 🔹 Rechte prüfen
    if not interaction.channel.permissions_for(interaction.guild.me).manage_messages:
        await interaction.response.send_message(
            "❌ I don't have permission to manage messages.",
            ephemeral=True
        )
        return

    await interaction.response.defer(ephemeral=True)

    try:
        deleted = await interaction.channel.purge(limit=amount)
        await interaction.followup.send(
            f"🗑 Deleted {len(deleted)} messages.",
            ephemeral=True
        )
    except Exception as e:
        await interaction.followup.send(
            f"❌ Error while deleting messages:\n{e}",
            ephemeral=True
        )


# ================ LEADERBOARD ================
# # =============================================
@bot.tree.command(name="mc_stats", description="Show a player's statistic")
@app_commands.describe(
    target="Player name or leaderboard rank",
    category="Statistic category",
    stat="Statistic name"
)
async def mc_stats(interaction: discord.Interaction, target: str, category: str, stat: str):
    await interaction.response.defer()
    full_stat = constants.DISTANCE_ALIASES.get(
        f"{category}:{stat}",
        f"minecraft:{category}:{stat}"
    )
    leaderboard = await build_leaderboard(full_stat)
    if not leaderboard or all(v == 0 for _, v in leaderboard):
        await interaction.followup.send(f"⚠️ The category `{category}` or stat `{stat}` doesn't exist.", ephemeral=True)
        return
    surrounding, start_rank = get_surrounding_leaderboard(leaderboard, target)
    if not surrounding:
        await interaction.followup.send(f"⚠️ Player or rank `{target}` doesn't exist.", ephemeral=True)
        return
    embed = Embed(title="Statistic", description=format_leaderboard(full_stat, target, surrounding, start_rank), color=0x00BFFF)
    await interaction.followup.send(embed=embed)

# === Autocomplete Handler ===
@mc_stats.autocomplete("category")
async def category_autocomplete(interaction: discord.Interaction, current: str):
    CATEGORIES = ["mined", "crafted", "used", "killed", "custom"]
    return [
        app_commands.Choice(name=cat, value=cat)
        for cat in CATEGORIES
        if current.lower() in cat.lower()
    ][:25]

@mc_stats.autocomplete("stat")
async def stat_autocomplete(interaction: discord.Interaction, current: str):
    category = getattr(interaction.namespace, "category", None)

    # Wenn keine Kategorie gewählt -> abbrechen, keine Vorschläge
    if not category:
        return [
            app_commands.Choice(
                name="⚠️ Please select a category first",
                value="none"
            )
        ]

    if category not in ftp_downloader.DYNAMIC_STATS:
        return []

    stats_for_category = list(ftp_downloader.DYNAMIC_STATS[category])

    if category == "custom":
        alias_list = []
        for alias_full, target in constants.DISTANCE_ALIASES.items():
            alias_short = alias_full.split(":", 1)[1]
            target_key = target.split(":")[-1]
            if target_key in ftp_downloader.DYNAMIC_STATS.get("custom", []):
                alias_list.append(alias_short)

        alias_set = set(alias_list)

        remaining = [
            s for s in stats_for_category
            if not (s.endswith("_one_cm") and any(s in t for t in constants.DISTANCE_ALIASES.values()))
            and s not in alias_set
        ]

        stats_for_category = alias_list + remaining

    current_lower = (current or "").lower()
    filtered = [
        app_commands.Choice(name=stat, value=stat)
        for stat in stats_for_category
        if current_lower in stat.lower()
    ][:25]

    return filtered

async def cleanup():
    for pair_id, pair in tracker.pairs.items():
        if pair["active_since"] is not None:
            tracker.stop_session(pair_id, pair)

    storage.save_pairs(tracker.serialize())
    await bot.close()

def handle_signal():
    asyncio.get_event_loop().create_task(cleanup())


signal.signal(signal.SIGINT, lambda *_: handle_signal())
signal.signal(signal.SIGTERM, lambda *_: handle_signal())


bot.run(TOKEN)
