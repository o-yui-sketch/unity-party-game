extends SceneTree

const ParcelRules = preload("res://scripts/parcel_rules.gd")


func _init() -> void:
	var parcel := {"color": "赤", "shape": "丸"}
	var matching_rules: Array[Dictionary] = [
		{"feature": "color", "value": "赤"},
		{"feature": "shape", "value": "丸"},
	]
	var one_rule_fails: Array[Dictionary] = [
		{"feature": "color", "value": "赤"},
		{"feature": "shape", "value": "三角"},
	]
	var missing_feature: Array[Dictionary] = [
		{"feature": "weight", "value": "軽い"},
	]
	var no_rules: Array[Dictionary] = []

	assert(ParcelRules.should_dispatch(parcel, matching_rules))
	assert(not ParcelRules.should_dispatch(parcel, one_rule_fails))
	assert(not ParcelRules.should_dispatch(parcel, missing_feature))
	assert(not ParcelRules.should_dispatch(parcel, no_rules))
	print("Parcel rule tests passed.")
	quit()
