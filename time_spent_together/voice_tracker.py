import datetime
import discord
import itertools
from config import TOSZIA_ID, MILAN_ID
from time_spent_together.data_control.storage import save_data, add_seconds_to_today


def make_pair_id(id1: int, id2: int) -> str:
    a, b = sorted([id1, id2])
    return f"{a}_{b}"

class VoiceTracker:
    def __init__(self, data):
        self.pairs = data.get("pairs", {})

    def register_pair(self, id1: int, id2: int, name=None):
        pair_id = make_pair_id(id1, id2)

        if pair_id in self.pairs:
            return False  # existiert bereits

        self.pairs[pair_id] = {
            "name": name,
            "members": sorted([id1, id2]),
            "active_since": None,
            "total_seconds": 0,
            "last_seen": {}  # <--- für jeden Member die letzte Offline-Zeit
        }

        save_data(self.serialize())
        return True

    def get_pair(self, id1: int, id2: int):
        pair_id = make_pair_id(id1, id2)

        if pair_id not in self.pairs:
            return None, None

        return pair_id, self.pairs[pair_id]

    def update_tracking_state(self, guild: discord.Guild): #todo fix guild dependency
        active_pairs_now = set()

        for channel in guild.voice_channels:
            members = [m for m in channel.members if not m.bot]

            for a, b in itertools.combinations(members, 2):
                pair_id, pair = self.get_pair(a.id, b.id)

                if not pair:
                    print("no pair")
                    continue  # ❗ Paar existiert nicht → ignorieren

                if self.should_track_pair(a, b):
                    active_pairs_now.add(pair_id)
                    self.start_session(pair)

        # Alle Paare stoppen, die nicht mehr aktiv sind
        for pair_id, pair in self.pairs.items():
            if pair["active_since"] is not None and pair_id not in active_pairs_now:
                self.stop_session(pair_id, pair)

    def get_member_status(self, guild: discord.Guild, member_id: int):
        member = guild.get_member(member_id)
        pair_ids_with_member = [pid for pid, p in self.pairs.items() if member_id in p["members"]]

        # Default-Werte
        status = {"online": False, "name": member.display_name if member else "Unknown"}

        # Prüfen, ob Member offline ist
        if not member or not member.voice or not member.voice.channel:
            # Für alle Paare, in denen der Member ist, Last Seen setzen
            now_ts = datetime.datetime.utcnow().timestamp()
            for pid in pair_ids_with_member:
                pair = self.pairs[pid]
                if str(member_id) not in pair["last_seen"]:
                    pair["last_seen"][str(member_id)] = now_ts
                    save_data(self.serialize())
                status["offline_since_ts"] = pair["last_seen"][str(member_id)]
            return status

        # Wenn online, vorherige Last Seen entfernen
        for pid in pair_ids_with_member:
            pair = self.pairs[pid]
            if str(member_id) in pair["last_seen"]:
                del pair["last_seen"][str(member_id)]
                save_data(self.serialize())

        # Voice-Status prüfen
        voice = member.voice
        mic_muted = voice.self_mute or voice.mute
        deafened = voice.self_deaf or voice.deaf

        status.update({
            "online": True,
            "mic_muted": mic_muted,
            "deafened": deafened,
            "fullmute": mic_muted and deafened,
            "name": member.display_name
        })

        return status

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

    def should_track_pair(self, a: discord.Member, b: discord.Member):

        if not a.voice or not b.voice:
            return False

        if a.voice.channel != b.voice.channel:
            return False

        mic_muted_a = a.voice.self_mute or a.voice.mute
        mic_muted_b = b.voice.self_mute or b.voice.mute

        deaf_a = a.voice.self_deaf or a.voice.deaf
        deaf_b = b.voice.self_deaf or b.voice.deaf

        # Fullmute stoppt
        if (mic_muted_a and deaf_a) or (mic_muted_b and deaf_b):
            return False

        # Beide gemuted stoppt
        if mic_muted_a and mic_muted_b:
            return False

        return True

    def start_session(self, pair):
        if pair["active_since"] is None:
            pair["active_since"] = datetime.datetime.utcnow()

    def stop_session(self, pair_id, pair):
        if pair["active_since"] is not None:
            now = datetime.datetime.utcnow()
            delta = (now - pair["active_since"]).total_seconds()

            pair["total_seconds"] += delta
            pair["active_since"] = None

            add_seconds_to_today(pair_id, int(delta))  # <- jetzt mit pair_id
            save_data(self.serialize())

    def serialize(self):
        return {
            "pairs": self.pairs
        }

    def get_total_seconds(self, pair_id):
        pair = self.pairs.get(pair_id)
        if not pair:
            return 0

        total = pair["total_seconds"]

        if pair["active_since"] is not None:
            total += (datetime.datetime.utcnow() - pair["active_since"]).total_seconds()

        return int(total)

################################################################ Old
    '''
    def get_member_status(self, guild: discord.Guild, member_id: int):
        member = guild.get_member(member_id)
        is_online = member and member.voice and member.voice.channel

        if not is_online:
            # NUR setzen, wenn wir noch GAR KEINE Zeit für diesen User haben
            # Wir nutzen den String der ID als Key, da JSON Keys immer Strings sind
            member_key = str(member_id)
            if member_key not in self.last_seen:
                self.last_seen[member_key] = datetime.datetime.now().timestamp()
                # Wichtig: Speichern, damit die neue Offline-Zeit einen Absturz überlebt
                save_data(self.serialize())

            return {
                "online": False,
                "name": member.display_name if member else "Unknown",
                "offline_since_ts": self.last_seen[member_key]
            }

        # Wenn der User ONLINE ist:
        # Falls er vorher in last_seen war, löschen wir ihn jetzt
        member_key = str(member_id)
        if member_key in self.last_seen:
            del self.last_seen[member_key]
            save_data(self.serialize())

        voice = member.voice
        mic_muted = voice.self_mute or voice.mute
        deafened = voice.self_deaf or voice.deaf

        return {
            "online": True,
            "mic_muted": mic_muted,
            "deafened": deafened,
            "fullmute": mic_muted and deafened,
            "name": member.display_name
        }

    def serialize(self):
        return {
            "active_since": self.active_since,
            "total_seconds": self.total_seconds,
            "last_seen": self.last_seen
        }

    def both_in_same_channel(self, guild: discord.Guild):
        a = guild.get_member(TOSZIA_ID)
        b = guild.get_member(MILAN_ID)
        if not a or not b or not a.voice or not b.voice: return False
        return a.voice.channel == b.voice.channel

    def both_muted(self, guild: discord.Guild):
        a = guild.get_member(TOSZIA_ID)
        b = guild.get_member(MILAN_ID)

        if not a or not b or not a.voice or not b.voice:
            return False

        muted_a = a.voice.self_mute or a.voice.mute
        muted_b = b.voice.self_mute or b.voice.mute

        return muted_a and muted_b

    '''
    # ----------------------------
    # Tracking Logic
    # ----------------------------

    '''
    def update_tracking_state(self, guild: discord.Guild):

        status_a = self.get_member_status(guild, TOSZIA_ID)
        status_b = self.get_member_status(guild, MILAN_ID)

        together = self.both_in_same_channel(guild)

        if not together:
            self.stop_session()
            return

        # Regel 1: Wenn jemand Fullmuted ist → sofort stoppen
        if status_a["fullmute"] or status_b["fullmute"]:
            self.stop_session()
            return

        # Regel 2: Wenn beide Mic gemuted sind → stoppen
        if status_a["mic_muted"] and status_b["mic_muted"]:
            self.stop_session()
            return

        # Sonst läuft Tracking
        self.start_session()
    
    def start_session(self):
        if self.active_since is None:
            self.active_since = datetime.datetime.utcnow()

    def stop_session(self):
        if self.active_since is not None:
            now = datetime.datetime.utcnow()
            delta = (now - self.active_since).total_seconds()
            self.total_seconds += delta
            self.active_since = None
            add_seconds_to_today(int(delta))
            save_data(self.serialize())

    def get_total_seconds(self):
        total = self.total_seconds
        if self.active_since is not None:
            total += (datetime.datetime.utcnow() - self.active_since).total_seconds()
        return int(total)
    
    def is_active(self):
        return self.active_since is not None
    '''

    def is_any_active(self):
        return any(
            pair["active_since"] is not None
            for pair in self.pairs.values()
        )