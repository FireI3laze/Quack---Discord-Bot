from typing import Optional, List, Tuple, Dict

def find_user_pair(
    tracker,
    user_id: int,
    other_user_id: Optional[int] = None,
    pair_name: Optional[str] = None
) -> List[Tuple[str, Dict]]:
    """
    Findet alle Paare, die zu einem User passen, optional gefiltert nach Partner oder Pair-Name.
    Gibt eine Liste von Tuples zurück: (pair_id, pair_data)
    """
    matching_pairs = []

    for pid, pair in tracker.pairs.items():
        members = pair.get("members", [])
        name = pair.get("name", "")

        # Nur Paare, in denen user_id beteiligt ist
        if user_id not in members:
            continue

        # Wenn ein anderer User angegeben wurde, nur Paare mit diesem Member
        if other_user_id and other_user_id not in members:
            continue

        # Wenn ein Pair-Name angegeben wurde, nur Paare mit diesem Namen
        if pair_name and pair_name != name:
            continue

        matching_pairs.append((pid, pair))

    return matching_pairs