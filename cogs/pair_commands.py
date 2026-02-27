import re
from datetime import datetime

import discord
from discord.ext import commands
from discord import app_commands, Interaction, Member, TextChannel, Embed
from typing import Optional

from config import GUILD_ID
from core import tracker
from time_spent_together import ranking, embed_builder
from time_spent_together.Pairfinder import find_user_pair
from time_spent_together.embed_builder import build_embed
from time_spent_together.voice_tracker import make_pair_id

GUILD=discord.Object(id=GUILD_ID)

class PairCog(commands.Cog):
    def __init__(self, bot, tracker, storage):
        self.bot = bot
        self.tracker = tracker
        self.storage = storage

    @app_commands.command(name="tst", description="Time spent together")
    @app_commands.describe(
        query="Date (DD.MM.YYYY or MM.YYYY) or 'day X' or 'month X' or 'total days/months'",
        user="Optional: Tag the other member of the pair",
        pair_name="Optional: Name of the pair if multiple exist"
    )
    async def tst(self, interaction: Interaction, query: str, user: Optional[Member] = None, pair_name: Optional[str] = None):
        user_id = interaction.user.id

        # 🔹 Suche passende Paare immer, auch für Total
        matching_pairs = find_user_pair(self.tracker, user_id, user.id if user else None, pair_name)

        if not matching_pairs:
            await interaction.response.send_message(
                "⚠️ No matching pair found for you. Please specify the other member or pair name if multiple exist.",
                ephemeral=True
            )
            return

        if len(matching_pairs) > 1 and not (pair_name or user):
            await interaction.response.send_message(
                "⚠️ Multiple pairs found. Please specify the pair name or tag the other member.",
                ephemeral=True
            )
            return

        pair_id, pair_data = matching_pairs[0]

        pair_name_display = pair_data.get("name", "(no name)")  # Name des Paares
        member_mentions = " and ".join(
            f"<@{uid}>" for uid in pair_data["members"])  # Discord-Mentions der Mitglieder

        # ========================= Tagesabfrage =========================
        day_match = re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", query)
        if day_match:
            dt = datetime.datetime.strptime(query, "%d.%m.%Y").date()
            month_key = dt.strftime("%Y-%m")

            all_months = self.storage.load_all_months(pair_id)
            seconds = all_months.get(month_key, {}).get(dt.isoformat(), 0)

            embed = discord.Embed(
                title=f"📅 {query} – Daily Time | {pair_name_display}",
                description=f"Time spent: **{embed_builder.format_seconds(seconds)}**",
                color=0x00BFFF
            )
            await interaction.response.send_message(embed=embed)
            return

        # ========================= Monatsabfrage =========================
        month_match = re.fullmatch(r"\d{2}\.\d{4}", query)
        if month_match:
            dt = datetime.strptime(query, "%m.%Y")
            month_key = dt.strftime("%Y-%m")

            all_months = self.storage.load_all_months(pair_id)
            month_data = all_months.get(month_key, {})

            active_days = [
                (datetime.fromisoformat(date_str), seconds)
                for date_str, seconds in month_data.items()
                if seconds > 0
            ]

            if not active_days:
                embed = discord.Embed(
                    title=f"📆 {query} – Monthly Summary",
                    description="No tracked time.",
                    color=0x00BFFF
                )
                await interaction.response.send_message(embed=embed)
                return

            total = sum(seconds for _, seconds in active_days)
            average = total // len(active_days)

            ranked_by_time = sorted(active_days, key=lambda x: x[1], reverse=True)
            medal_lookup = {date_obj: medal for date_obj, medal in
                            zip([d for d, _ in ranked_by_time[:3]], ["🥇", "🥈", "🥉"])}
            active_days.sort(key=lambda x: x[0])

            embed = discord.Embed(
                title=f"📆 {query} – Monthly Summary | {pair_name_display}",
                description=(
                    f"**Total:** {embed_builder.format_seconds(total)}\n"
                    f"**Active Days:** {len(active_days)}\n"
                    f"**Daily Average:** {embed_builder.format_seconds(average)}"
                ),
                color=0x00BFFF
            )

            lines = [f"• **{d.day}th** — {embed_builder.format_seconds(s)} {medal_lookup.get(d, '')}" for d, s in
                     active_days]

            chunk = ""
            for line in lines:
                if len(chunk) + len(line) + 1 > 1024:
                    embed.add_field(name="Active Days", value=chunk, inline=False)
                    chunk = ""
                chunk += line + "\n"

            if chunk:
                embed.add_field(name="Active Days", value=chunk, inline=False)

            await interaction.response.send_message(embed=embed)
            return

        # ========================= Tages-Rank =========================
        rank_day_match = re.fullmatch(r"day\s+(\d+)", query)
        if rank_day_match:
            pos = int(rank_day_match.group(1))
            rank = ranking.build_day_ranking(pair_id=pair_id)

            if pos < 1 or pos > len(rank):
                embed = discord.Embed(
                    title=f"⚠️ Invalid Position",
                    description=f"Day #{pos} does not exist.",
                    color=0xFF0000
                )
                await interaction.response.send_message(embed=embed)
                return

            date, seconds = rank[pos - 1]
            formatted_date = datetime.date.fromisoformat(date).strftime("%d.%m.%Y")
            embed = discord.Embed(
                title=f"🥇 Day #{pos} – {formatted_date} | {pair_name_display}",
                description=f"Time spent: **{embed_builder.format_seconds(seconds)}**",
                color=0x00BFFF
            )
            await interaction.response.send_message(embed=embed)
            return

        # ========================= Monats-Rank =========================
        rank_month_match = re.fullmatch(r"month\s+(\d+)", query)
        if rank_month_match:
            pos = int(rank_month_match.group(1))
            rank = ranking.build_month_ranking(pair_id=pair_id)

            if pos < 1 or pos > len(rank):
                embed = discord.Embed(
                    title="⚠️ Invalid Position",
                    description=f"Month #{pos} does not exist.",
                    color=0xFF0000
                )
                await interaction.response.send_message(embed=embed)
                return

            month, seconds = rank[pos - 1]
            dt = datetime.datetime.strptime(month, "%Y-%m")
            formatted_month = dt.strftime("%m.%Y")
            embed = discord.Embed(
                title=f"🏆 Month #{pos} – {formatted_month} | {pair_name_display}",
                description=f"Time spent: **{embed_builder.format_seconds(seconds)}**",
                color=0x00BFFF
            )
            await interaction.response.send_message(embed=embed)
            return

        # ========================= Total-Abfragen =========================
        total_match = re.fullmatch(r"total\s+(days|months)", query)
        if total_match:
            period = total_match.group(1)
            all_months = self.storage.load_all_months(pair_id)

            if period == "days":
                total_days = sum(
                    1
                    for month_data in all_months.values()
                    for seconds in month_data.values()
                    if seconds > 0
                )
                embed = discord.Embed(
                    title="📊 Total Tracked Days",
                    description=f"Total tracked days for {pair_name_display}: **{total_days}**",
                    color=0x00BFFF
                )

            elif period == "months":
                total_months = sum(
                    1
                    for month_data in all_months.values()
                    if any(seconds > 0 for seconds in month_data.values())
                )
                embed = discord.Embed(
                    title="📊 Total Tracked Months",
                    description=f"Total tracked months for {pair_name_display}: **{total_months}**",
                    color=0x00BFFF
                )

            await interaction.response.send_message(embed=embed)
            return
        pass


    # =================== PAIR ADD ===================

    @app_commands.command(
        name="tst_invite",
        description="Register a new tracking pair"
    )
    @app_commands.describe(
        user="User you want to track time with",
        pair_name="A custom name for this pair",
        channel="Optional: Channel to post the confirmation embed"
    )
    async def tst_invite(
            self,
            interaction: discord.Interaction,
            user: discord.Member,
            pair_name: str,
            channel: Optional[discord.TextChannel] = None
    ):
        # ❌ Keine Bots
        if user.bot:
            await interaction.response.send_message(
                "You cannot register a pair with a bot.",
                ephemeral=True
            )
            return

        # ❌ Kein Self-Pair
        if user.id == interaction.user.id:
            await interaction.response.send_message(
                "You cannot register a pair with yourself.",
                ephemeral=True
            )
            return

        pair_id = make_pair_id(interaction.user.id, user.id)

        # ❌ Prüfen, ob Pair existiert
        existing_pair = self.tracker.pairs.get(pair_id)
        if existing_pair:
            await interaction.response.send_message(
                "⚠️ This pair already exists.",
                ephemeral=True
            )
            return

        # 🔹 View erstellen
        from time_spent_together.buttons.PairConfirmView import PairConfirmView
        view = PairConfirmView(self.tracker, interaction.user.id, user.id, pair_name)

        view.embed_channel_id = None
        view.embed_message_id = None

        # 🔹 Placeholder-Nachricht
        content = (
            f"{user.mention}, {interaction.user.mention} wants to track time together.\n"
            f"**Pair Name:** {pair_name}\n"
            f"Press the button to confirm."
        )

        if channel:
            msg = await channel.send(content=content, view=view)
            await interaction.response.send_message(
                f"Confirmation message posted in {channel.mention}.",
                ephemeral=True
            )
            # IDs in View speichern
            view.embed_channel_id = msg.channel.id
            view.embed_message_id = msg.id

        else:
            msg = await interaction.response.send_message(content=content, view=view, ephemeral=False)
            # Um die Message-ID zu bekommen, musst du fetchen:
            msg = await interaction.original_response()


    # =================== PAIR REMOVE ===================

    @app_commands.command(
        name="tst_remove",
        description="Remove a tracking pair"
    )
    @app_commands.describe(
        user="Tag the other user in the pair (optional if pair_name is given)",
        pair_name="Name of the pair to remove (optional if only one pair exists with the user)"
    )
    async def tst_remove(self, interaction: Interaction, user: Optional[Member] = None, pair_name: Optional[str] = None):
        user_id = interaction.user.id
        matching_pairs = find_user_pair(self.tracker, user_id, user.id if user else None, pair_name)

        if not matching_pairs:
            await interaction.response.send_message(
                "⚠️ No matching pair found for you.",
                ephemeral=True
            )
            return

        if len(matching_pairs) > 1 and not (pair_name or user):
            await interaction.response.send_message(
                "⚠️ Multiple pairs found. Please specify the pair name or tag the other member.",
                ephemeral=True
            )
            return

        pair_id_to_remove, pair_data = matching_pairs[0]
        members_mentions = " and ".join(f"<@{uid}>" for uid in pair_data["members"])
        pair_name_display = pair_data.get("name", "(no name)")

        # 🔹 Warnung senden mit Buttons
        embed = Embed(
            title="⚠️ Caution: Confirm deletion",
            description=(
                f"Pair **{pair_name_display}** between {members_mentions} will be **permanently deleted**, "
                "upon confirmation.\n\n"
                "Cancel stops the process."
            ),
            color=0xFFAA00
        )

        from time_spent_together.buttons.PairRemoveConfirmView import PairRemoveConfirmView
        view = PairRemoveConfirmView(self.tracker, pair_id_to_remove, pair_data["members"], pair_name_display)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=False)


    # =================== PAIR RENAME ===================

    @app_commands.command(name="tst_rename", description="Change the name of a pair")
    @app_commands.describe(
        user="Tag the other member of the pair (optional if only one pair exists)",
        pair_name="Current name of the pair (optional if only one pair exists)",
        new_name="New name for the pair (required)"
    )
    async def tst_rename(
            self,
            interaction: Interaction,
            new_name: str,
            user: Optional[Member] = None,
            pair_name: Optional[str] = None
    ):
        user_id = interaction.user.id

        # 🔹 Suche passende Paare
        matching_pairs = find_user_pair(self.tracker, user_id, user.id if user else None, pair_name)

        if not matching_pairs:
            await interaction.response.send_message(
                "⚠️ No matching pair found for you.",
                ephemeral=True
            )
            return

        if len(matching_pairs) > 1 and not (pair_name or user):
            await interaction.response.send_message(
                "⚠️ Multiple pairs found. Please specify the pair name or tag the other member.",
                ephemeral=True
            )
            return

        pair_id, pair_data = matching_pairs[0]
        other_member_id = next(uid for uid in pair_data["members"] if uid != user_id)

        from time_spent_together.buttons.PairRenameView import PairRenameView
        view = PairRenameView(self.tracker, user_id, other_member_id, new_name)

        await interaction.response.send_message(
            content=(
                f"<@{other_member_id}>, <@{user_id}> wants to rename your pair **{pair_data.get('name', '(no name)')}** "
                f"to **{new_name}**.\nPress the button to confirm."
            ),
            view=view
        )


    # =================== PAIR SET EMBED ===================

    @app_commands.command(
        name="tst_set_embed",
        description="Set or move the embed channel for a pair"
    )
    @app_commands.describe(
        user="Tag the other member of the pair (optional if only one pair exists)",
        pair_name="Name of the pair (optional if only one pair exists)",
        channel="Text channel to post or move the embed panels"
    )
    async def tst_set_embed(
            self,
            interaction: Interaction,
            channel: TextChannel,
            user: Optional[discord.Member] = None,
            pair_name: Optional[str] = None
    ):
        user_id = interaction.user.id

        # 🔹 Finde das passende Pair
        matching_pairs = find_user_pair(self.tracker, user_id, user.id if user else None, pair_name)

        if not matching_pairs:
            await interaction.response.send_message(
                "⚠️ No matching pair found for you.",
                ephemeral=True
            )
            return

        if len(matching_pairs) > 1 and not (pair_name or user):
            await interaction.response.send_message(
                "⚠️ Multiple pairs found. Please specify the pair name or tag the other member.",
                ephemeral=True
            )
            return

        pair_id, pair_data = matching_pairs[0]

        # 🔹 Channel aktualisieren
        old_channel_id = pair_data.get("embed_channel_id")
        old_message_id = pair_data.get("embed_message_id")

        pair_data["embed_channel_id"] = channel.id

        guild = self.bot.get_guild(GUILD_ID)

        # 🔹 Embed vorbereiten
        if len(pair_data.get("members", [])) == 2:
            embed = build_embed(
                self.tracker,
                guild,
                pair_data["members"][0],
                pair_data["members"][1]
            )

            # 🔹 Existierendes Embed verschieben, falls vorhanden
            if old_channel_id and old_message_id:
                old_channel = self.bot.get_channel(old_channel_id)
                try:
                    old_msg = await old_channel.fetch_message(old_message_id)
                    # 🔹 Alten Inhalt löschen und Embed neu in neuen Channel senden
                    await old_msg.delete()
                except Exception:
                    pass  # Nachricht existiert evtl. nicht mehr

            # 🔹 Embed im neuen Channel posten
            msg = await channel.send(embed=embed)
            pair_data["embed_message_id"] = msg.id

        self.storage.save_pairs(self.tracker.serialize())

        await interaction.response.send_message(
            f"✅ Embed channel for pair **{pair_data.get('name', '(no name)')}** has been set to {channel.mention}.",
            ephemeral=True
        )


    # =================== PAIR REMOVE EMBED ===================

    @app_commands.command(
        name="tst_remove_embed",
        description="Remove the embed panel of a pair"
    )
    @app_commands.describe(
        user="Tag the other member of the pair (optional if only one pair exists)",
        pair_name="Name of the pair (optional if only one pair exists)"
    )
    async def tst_remove_embed(
            self,
            interaction: Interaction,
            user: Optional[Member] = None,
            pair_name: Optional[str] = None
    ):
        user_id = interaction.user.id

        # 🔎 Passendes Pair finden
        matching_pairs = find_user_pair(
            self.tracker,
            user_id,
            user.id if user else None,
            pair_name
        )

        if not matching_pairs:
            await interaction.response.send_message(
                "⚠️ No matching pair found for you.",
                ephemeral=True
            )
            return

        if len(matching_pairs) > 1 and not (pair_name or user):
            await interaction.response.send_message(
                "⚠️ Multiple pairs found. Please specify the pair name or tag the other member.",
                ephemeral=True
            )
            return

        pair_id, pair_data = matching_pairs[0]

        channel_id = pair_data.get("embed_channel_id")
        message_id = pair_data.get("embed_message_id")

        if not channel_id or not message_id:
            await interaction.response.send_message(
                "⚠️ This pair does not have an active embed panel.",
                ephemeral=True
            )
            return

        # 🔥 Embed-Nachricht löschen
        try:
            channel = self.bot.get_channel(channel_id)
            if channel:
                msg = await channel.fetch_message(message_id)
                await msg.delete()
        except Exception:
            pass  # Falls Nachricht bereits gelöscht wurde → ignorieren

        # 🧹 Panel-Daten entfernen
        pair_data["embed_channel_id"] = None
        pair_data["embed_message_id"] = None

        self.storage.save_pairs(self.tracker.serialize())

        await interaction.response.send_message(
            f"🗑 Embed panel for pair **{pair_data.get('name', '(no name)')}** has been removed.",
            ephemeral=True
        )


    # =================== PAIR LIST ===================

    @app_commands.command(
        name="tst_list",
        description="List all your tracking pairs"
    )
    async def tst_list(self, interaction: Interaction):
        user_id = interaction.user.id

        # 🔹 Finde alle Paare, bei denen der Aufrufer beteiligt ist
        user_pairs = [
            (pair_id, pair_data)
            for pair_id, pair_data in self.tracker.pairs.items()
            if user_id in pair_data.get("members", [])
        ]

        if not user_pairs:
            await interaction.response.send_message(
                "⚠️ You are not part of any pairs.",
                ephemeral=True
            )
            return

        # 🔹 Embed vorbereiten
        embed = Embed(
            title="📋 Your Tracking Pairs",
            color=0x00BFFF
        )

        for pair_id, pair_data in user_pairs:
            pair_name = pair_data.get("name", "(no name)")
            members_mentions = " and ".join(f"<@{uid}>" for uid in pair_data["members"])

            # 🔹 Gesamte Zeit berechnen
            total_seconds = pair_data.get("total_seconds", 0)
            total_time = embed_builder.format_seconds(int(total_seconds))

            # 🔹 Optional: Link zur Embed-Nachricht
            embed_link = None
            channel_id = pair_data.get("embed_channel_id")
            message_id = pair_data.get("embed_message_id")
            if channel_id and message_id:
                embed_link = f"https://discord.com/channels/{GUILD_ID}/{channel_id}/{message_id}"

            # 🔹 Field bauen
            field_value = f"Members: {members_mentions}\nTotal Time: **{total_time}**"
            if embed_link:
                field_value += f"\n[Embed Link]({embed_link})"

            embed.add_field(name=f"{pair_name}", value=field_value, inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)

async def setup(bot):
    # Zugriff auf tracker und storage über bot.app_container
    await bot.add_cog(PairCog(bot, bot.app.tracker, bot.app.storage))