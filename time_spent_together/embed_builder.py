import discord
import datetime

def format_seconds(seconds: int):
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    return f"{hours:02d}h {minutes:02d}m {secs:02d}s"

def format_member_status(status):
    if not status["online"]:
        unix_ts = status.get("offline_since_ts")
        if unix_ts:
            return f"⚫ {status['name']} — Offline (since <t:{int(unix_ts)}:R>)"
        return f"⚫ {status['name']} — Offline"
    if status.get("fullmute"):
        return f"🔇 {status['name']} — Muted & Deafened"
    if status.get("mic_muted"):
        return f"🎙️❌ {status['name']} — Mic Muted"
    return f"🎙️ {status['name']} — Active"

def build_embed(tracker, guild, user_a_id: int, user_b_id: int):
    from time_spent_together.voice_tracker import make_pair_id

    pair_id = make_pair_id(user_a_id, user_b_id)
    total = tracker.get_total_seconds(pair_id)
    active = tracker.pairs.get(pair_id, {}).get("active_since") is not None
    formatted = format_seconds(total)

    status_a = tracker.get_member_status(guild, user_a_id)
    status_b = tracker.get_member_status(guild, user_b_id)

    embed = discord.Embed(
        title="🎙️ Voice Time Tracker",
        description="Shared Voice Activity\n-------------------------",
        color=discord.Color.green() if active else discord.Color.blurple(),
        timestamp=datetime.datetime.now()
    )

    embed.add_field(
        name="⏱️ Total Time Together",
        value=f"```{formatted}```",
        inline=False
    )

    embed.add_field(
        name="👥 Current Status",
        value=f"{format_member_status(status_a)}\n{format_member_status(status_b)}",
        inline=False
    )

    embed.add_field(
        name="Tracking",
        value="🟢 Actively counting" if active else "⏸️ Paused",
        inline=False
    )

    embed.set_image(url="https://i.imgur.com/0y9pBHs.gif")

    return embed