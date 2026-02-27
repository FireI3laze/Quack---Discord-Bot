from time_spent_together.data_control import storage

# ==============================================
# Daily Ranking (pair-intern)
# ==============================================
def build_day_ranking(pair_id: str):
    """
    Gibt ein List[Tuple[date_str, seconds]] sortiert nach Zeit absteigend zurück.
    pair_id: ID des Paares, für das das Ranking erstellt wird
    """
    all_months = storage.load_all_months(pair_id)

    all_days = []
    for month_data in all_months.values():
        for date, seconds in month_data.items():
            all_days.append((date, seconds))

    return sorted(all_days, key=lambda x: x[1], reverse=True)


# ==============================================
# Monthly Ranking (pair-intern)
# ==============================================
def build_month_ranking(pair_id: str):
    """
    Gibt ein List[Tuple[month_str, total_seconds]] sortiert nach Zeit absteigend zurück.
    pair_id: ID des Paares, für das das Ranking erstellt wird
    """
    all_months = storage.load_all_months(pair_id)

    month_totals = []
    for month, month_data in all_months.items():
        total = sum(month_data.values())
        month_totals.append((month, total))

    return sorted(month_totals, key=lambda x: x[1], reverse=True)