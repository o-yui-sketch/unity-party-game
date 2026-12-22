extends SceneTree

const ParcelRules = preload("res://scripts/parcel_rules.gd")


func _init() -> void:
	call_deferred("_run")


func _run() -> void:
	var game: Variant = load("res://scenes/main.tscn").instantiate()
	if not game.has_method("_start_game"):
		push_error("Main game script did not load.")
		quit(1)
		return
	root.add_child(game)
	await process_frame
	await process_frame

	assert(game._status_label.size.x >= 240.0)
	assert(game._status_label.size.y < 50.0)

	for index in range(3):
		var should_ship: bool = ParcelRules.should_dispatch(game._current_parcel, game._rules)
		_sort_parcel(game, not should_ship)
		if index < 2:
			game._spawn_next_parcel()

	assert(game._phase == "failed")
	assert(game._mistakes == 3)

	game._start_game()
	for index in range(8):
		var should_ship: bool = ParcelRules.should_dispatch(game._current_parcel, game._rules)
		_sort_parcel(game, should_ship)
		if index < 7:
			game._spawn_next_parcel()

	assert(game._phase == "completed")
	assert(game._resolved_count == 8)
	assert(game._mistakes == 0)

	game._start_game()
	for index in range(3):
		game._parcel_card.position.x = game._playfield.size.x + 1.0
		game._miss_current_parcel()
		if index < 2:
			game._spawn_next_parcel()
	assert(game._phase == "failed")
	assert(game._resolved_count == 3)
	assert(game._mistakes == 3)
	print("Game completion and conveyor miss tests passed.")
	quit()


func _sort_parcel(game: Variant, ship: bool) -> void:
	game._parcel_card.position = Vector2(220, game._belt.position.y + 2.0)
	game._worker.position = game._parcel_card.position
	game._input(_key_event(KEY_SPACE))
	assert(game._is_carrying)
	game._worker.position = game._ship_zone.position if ship else game._hold_zone.position
	game._input(_key_event(KEY_SPACE))
	assert(not game._is_carrying)


func _key_event(key: Key) -> InputEventKey:
	var event := InputEventKey.new()
	event.pressed = true
	event.keycode = key
	event.physical_keycode = key
	return event
