from data.pair_storage import PairStorage
from core.tracker import TrackerWrapper


class AppContainer:

    def __init__(self):
        self.storage = PairStorage()
        self.tracker = TrackerWrapper(self.storage.load_pairs())