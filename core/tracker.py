from time_spent_together.voice_tracker import VoiceTracker, make_pair_id


class TrackerWrapper:

    def __init__(self, initial_data):
        self.tracker = VoiceTracker(initial_data)

    def serialize(self):
        return self.tracker.serialize()

    def update_tracking_state(self, guild):
        self.tracker.update_tracking_state(guild)

    def stop_session(self, pair_id, pair):
        self.tracker.stop_session(pair_id, pair)

    def is_any_active(self):
        return self.tracker.is_any_active()

    @property
    def pairs(self):
        return self.tracker.pairs

    def get_total_seconds(self, pair_id):
        return self.tracker.get_total_seconds(pair_id)

    def get_member_status(self, guild, member_id):
        return self.tracker.get_member_status(guild, member_id)


    # ... andere Methoden ...

    def register_pair(self, requester_id, target_id, name=None):
        return self.tracker.register_pair(requester_id, target_id, name=name)