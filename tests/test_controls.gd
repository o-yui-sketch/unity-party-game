extends SceneTree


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

	assert(not game._is_carrying)
	assert(not game._hold_zone.get_global_rect().intersects(game._ship_zone.get_global_rect()))
	assert(game._parcel_card.size.y == 78.0)
	assert(game._hold_zone.position.y >= 0.0)
	assert(game._ship_zone.position.y + game._ship_zone.size.y <= game._playfield.size.y)
	assert(game.DIFFICULTY_SETTINGS["easy"]["belt_speed"] < game.DIFFICULTY_SETTINGS["normal"]["belt_speed"])
	assert(game.DIFFICULTY_SETTINGS["normal"]["belt_speed"] < game.DIFFICULTY_SETTINGS["hard"]["belt_speed"])

	var old_position: Vector2 = game._worker.position
	game._move_worker(Vector2.RIGHT, 0.2)
	assert(game._worker.position.x > old_position.x)

	game._parcel_card.position = Vector2(220, game._belt.position.y + 2)
	game._worker.position = Vector2.ZERO
	game._input(_key_event(KEY_SPACE))
	assert(not game._is_carrying)

	_place_parcel_near_worker(game)
	game._input(_key_event(KEY_SPACE))
	assert(game._is_carrying)
	game._worker.position = game._ship_zone.position
	game._input(_key_event(KEY_SPACE))
	assert(not game._is_carrying)
	assert(game._resolved_count == 1)

	game._spawn_next_parcel()
	_place_parcel_near_worker(game)
	game._input(_key_event(KEY_SPACE))
	assert(game._is_carrying)
	game._worker.position = game._ship_zone.position
	game._input(_key_event(KEY_SPACE))
	assert(not game._is_carrying)
	assert(game._resolved_count == 2)

	game._spawn_next_parcel()
	_place_parcel_near_worker(game)
	game._input(_key_event(KEY_SPACE))
	assert(game._is_carrying)
	game._worker.position = game._hold_zone.position
	game._input(_key_event(KEY_X))
	assert(not game._is_carrying)
	assert(game._resolved_count == 3)
	assert(game._mistakes == 0)

	print("Worker movement and parcel interaction tests passed.")
	quit()


func _place_parcel_near_worker(game: Variant) -> void:
	game._parcel_card.position = Vector2(220, game._belt.position.y + 2)
	game._worker.position = game._parcel_card.position


func _key_event(key: Key) -> InputEventKey:
	var event := InputEventKey.new()
	event.pressed = true
	event.keycode = key
	event.physical_keycode = key
	return event
