extends RefCounted


static func should_dispatch(parcel: Dictionary, player_rules: Array[Dictionary]) -> bool:
	if player_rules.is_empty():
		return false

	for rule in player_rules:
		if not rule.has("feature") or not rule.has("value"):
			return false

		var feature: String = rule["feature"]
		if not parcel.has(feature) or parcel[feature] != rule["value"]:
			return false

	return true
