from time_spent_together.data_control.storage import load_data, save_data
from time_spent_together.data_control import storage


class PairStorage:

    def load_pairs(self):
        return load_data()

    def save_pairs(self, data):
        save_data(data)

    def load_all_months(self, pair_id):
        return storage.load_all_months(pair_id)