extends Node2D

const ParcelRules = preload("res://scripts/parcel_rules.gd")
const WorkerScene = preload("res://scenes/worker.tscn")
const ParcelScene = preload("res://scenes/parcel.tscn")

const MAX_PARCELS := 8
const MAX_MISTAKES := 3
const WORKER_SPEED := 250.0
const PICKUP_RADIUS := 92.0
const STATION_RADIUS := 118.0

const DIFFICULTY_SETTINGS: Dictionary = {
	"easy": {"belt_speed": 58.0, "next_delay": 1.1},
	"normal": {"belt_speed": 80.0, "next_delay": 0.8},
	"hard": {"belt_speed": 102.0, "next_delay": 0.55},
}

const ATTRIBUTE_VALUES: Dictionary = {
	"color": ["赤", "青", "黄"],
	"shape": ["丸", "四角", "三角"],
	"mark": ["星", "月", "無印"],
	"weight": ["軽い", "普通", "重い"],
}

const RULE_POOL: Array[Dictionary] = [
	{"feature": "color", "value": "赤", "display": "赤い荷物"},
	{"feature": "color", "value": "青", "display": "青い荷物"},
	{"feature": "color", "value": "黄", "display": "黄色い荷物"},
	{"feature": "shape", "value": "丸", "display": "丸い荷物"},
	{"feature": "shape", "value": "四角", "display": "四角い荷物"},
	{"feature": "shape", "value": "三角", "display": "三角の荷物"},
	{"feature": "mark", "value": "星", "display": "星印の荷物"},
	{"feature": "mark", "value": "月", "display": "月印の荷物"},
	{"feature": "mark", "value": "無印", "display": "印のない荷物"},
	{"feature": "weight", "value": "軽い", "display": "軽い荷物"},
	{"feature": "weight", "value": "普通", "display": "普通の重さの荷物"},
	{"feature": "weight", "value": "重い", "display": "重い荷物"},
]

const INK := Color("#edf1ed")
const MUTED := Color("#9aaeb5")
const PANEL := Color("#1b2b34")
const PANEL_DARK := Color("#15232b")
const ACCENT := Color("#e5b35c")
const GREEN := Color("#72a96b")
const RED := Color("#c86a60")

var _rng := RandomNumberGenerator.new()
var _player_count := 2
var _difficulty := "normal"
var _belt_speed := 80.0
var _next_parcel_delay := 0.8
var _rules: Array[Dictionary] = []
var _parcels: Array[Dictionary] = []
var _current_parcel: Dictionary = {}
var _resolved_count := 0
var _mistakes := 0
var _phase := "playing"
var _feedback_message := ""
var _feed_timer := 0.0
var _has_active_parcel := false
var _is_carrying := false
var _belt_offset := 0.0

var _status_label: Label
var _rule_cards: HBoxContainer
var _playfield: Control
var _stage: Node2D
var _belt: Panel
var _belt_markers: Array[Panel] = []
var _hold_zone: Panel
var _ship_zone: Panel
var _parcel_card: Node2D
var _parcel_number_label: Label
var _parcel_features_label: Label
var _worker: CharacterBody2D
var _worker_sprite: AnimatedSprite2D
var _feedback_label: Label


func _ready() -> void:
	_rng.randomize()
	_build_ui()
	_start_game()


func _process(delta: float) -> void:
	_animate_belt(delta)

	if _phase == "feedback":
		_update_worker_animation(Vector2.ZERO)
		_feed_timer -= delta
		if _feed_timer <= 0.0:
			_spawn_next_parcel()
		return
	if _phase != "playing":
		_update_worker_animation(Vector2.ZERO)
		return

	var direction := _movement_input()
	if direction != Vector2.ZERO:
		_move_worker(direction, delta)
	_update_worker_animation(direction)

	if not _has_active_parcel:
		return
	if _is_carrying:
		_update_carried_parcel_position()
		return

	_parcel_card.position.x += _belt_speed * delta
	if _parcel_card.position.x >= _playfield.size.x:
		_miss_current_parcel()


func _input(event: InputEvent) -> void:
	if not event is InputEventKey or _phase != "playing":
		return
	var key_event := event as InputEventKey
	if not key_event.pressed or key_event.echo:
		return
	var key := key_event.physical_keycode
	if key == KEY_NONE:
		key = key_event.keycode
	match key:
		KEY_SPACE, KEY_ENTER, KEY_KP_ENTER:
			_interact()
		KEY_X:
			_discard_to_hold()
		_:
			return
	get_viewport().set_input_as_handled()


func _movement_input() -> Vector2:
	var direction := Vector2.ZERO
	if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT):
		direction.x -= 1.0
	if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT):
		direction.x += 1.0
	if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP):
		direction.y -= 1.0
	if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN):
		direction.y += 1.0
	return direction.normalized()


func _move_worker(direction: Vector2, delta: float) -> void:
	if not is_instance_valid(_worker):
		return
	_worker.velocity = direction.normalized() * WORKER_SPEED
	_worker.move_and_slide()
	var maximum := _playfield.size - Vector2(96, 110)
	_worker.position = _worker.position.clamp(Vector2.ZERO, maximum)


func _update_worker_animation(direction: Vector2) -> void:
	if not is_instance_valid(_worker_sprite):
		return
	if direction.x < 0.0:
		_worker_sprite.flip_h = true
	elif direction.x > 0.0:
		_worker_sprite.flip_h = false
	if direction != Vector2.ZERO:
		if _worker_sprite.animation != "walk":
			_worker_sprite.play("walk")
	elif _worker_sprite.animation != "idle":
		_worker_sprite.play("idle")


func _interact() -> void:
	if not _has_active_parcel:
		_show_feedback("次の荷物がベルトに流れてくるのを待ってください。", MUTED)
		return
	if not _is_carrying:
		if _distance_between(_worker, _parcel_card) <= PICKUP_RADIUS:
			_is_carrying = true
			_parcel_card.visible = false
			_worker.set("carrying", true)
			_update_carried_parcel()
			_show_feedback("荷物を持ちました。発送または保留エリアへ運んでください。", ACCENT)
		else:
			_show_feedback("荷物の近くまで移動して拾ってください。", MUTED)
		return
	var hold_distance := _distance_to_zone(_hold_zone)
	var ship_distance := _distance_to_zone(_ship_zone)
	if hold_distance <= STATION_RADIUS and hold_distance <= ship_distance:
		_resolve_parcel(false)
	elif ship_distance <= STATION_RADIUS:
		_resolve_parcel(true)
	else:
		_show_feedback("荷物を持ったまま発送／保留エリアまで運んでください。", MUTED)


func _discard_to_hold() -> void:
	if not _is_carrying:
		_show_feedback("荷物を持ってから保留エリアでXを押してください。", MUTED)
		return
	if _distance_to_zone(_hold_zone) > STATION_RADIUS:
		_show_feedback("保留エリアまで荷物を運んでください。", MUTED)
		return
	_resolve_parcel(false)


func _resolve_parcel(ship: bool) -> void:
	if not _has_active_parcel or not _is_carrying:
		return
	var expected_ship: bool = ParcelRules.should_dispatch(_current_parcel, _rules)
	var correct := ship == expected_ship
	var expected_text := "発送" if expected_ship else "保留"
	var message := (
		"正解！「%s」に仕分けました。" % expected_text
		if correct
		else "誤仕分けです。正解は「%s」でした。" % expected_text
	)
	_finish_parcel(correct, message)


func _miss_current_parcel() -> void:
	if not _has_active_parcel or _is_carrying:
		return
	_finish_parcel(false, "荷物がベルトの右端を通過しました。ミスです。")


func _finish_parcel(correct: bool, message: String) -> void:
	_has_active_parcel = false
	_is_carrying = false
	_worker.set("carrying", false)
	_resolved_count += 1
	if not correct:
		_mistakes += 1
	_parcel_card.visible = false

	if _mistakes >= MAX_MISTAKES:
		_phase = "failed"
		_feedback_message = message + "\nミスが3回になりました。"
	elif _resolved_count >= MAX_PARCELS:
		_phase = "completed"
		_feedback_message = "荷物8個を処理しました。仕分け完了！"
	else:
		_phase = "feedback"
		_feed_timer = _next_parcel_delay
		_feedback_message = message
	_refresh_ui()


func _spawn_next_parcel() -> void:
	if _resolved_count >= MAX_PARCELS:
		return
	_current_parcel = _parcels[_resolved_count]
	_parcel_card.set_parcel(_current_parcel)
	_parcel_card.position = Vector2(-100, _belt.position.y + 32)
	_parcel_card.visible = true
	_has_active_parcel = true
	_is_carrying = false
	_worker.set("carrying", false)
	_phase = "playing"
	_show_feedback("荷物がベルトに流れています。近づいて拾ってください。", MUTED)
	_update_status()


func _update_carried_parcel_position() -> void:
	_worker.update_carry_position(_current_parcel)


func _update_carried_parcel() -> void:
	_worker.update_carry_position(_current_parcel)


func _distance_between(first: Node, second: Node) -> float:
	var first_position := Vector2()
	var second_position := Vector2()
	if first is Node2D:
		first_position = (first as Node2D).position + Vector2(48, 48)
	if second is Node2D:
		second_position = (second as Node2D).position + Vector2(48, 48)
	return first_position.distance_to(second_position)


func _distance_to_zone(zone: Control) -> float:
	return (_worker.position + Vector2(48, 48)).distance_to(
		zone.position + zone.size / 2.0
	)


func _animate_belt(delta: float) -> void:
	if _playfield.size.x <= 0.0:
		return
	_belt_offset = fposmod(_belt_offset + _belt_speed * delta, _playfield.size.x)
	for index in range(_belt_markers.size()):
		_belt_markers[index].position.x = fposmod(index * 92.0 + _belt_offset, _playfield.size.x)


func _layout_playfield() -> void:
	if not is_instance_valid(_playfield):
		return
	var width := _playfield.size.x
	var height := _playfield.size.y
	if is_instance_valid(_belt):
		_belt.position = Vector2(0, 145)
		_belt.size = Vector2(width, 96)
	for marker in _belt_markers:
		if not is_instance_valid(marker):
			continue
		marker.size = Vector2(52, 12)
		marker.position.y = 187 if not is_instance_valid(_belt) else _belt.position.y + 42
	if is_instance_valid(_hold_zone):
		_hold_zone.position = Vector2(24, height - 130)
	if is_instance_valid(_ship_zone):
		_ship_zone.position = Vector2(width - 196, height - 130)
	if is_instance_valid(_worker):
		_worker.position = Vector2((width - 96) / 2.0, height - 150)


func _start_game() -> void:
	_resolved_count = 0
	_mistakes = 0
	_phase = "playing"
	_feedback_message = ""
	_feed_timer = 0.0
	_has_active_parcel = false
	_is_carrying = false
	var settings: Dictionary = DIFFICULTY_SETTINGS[_difficulty]
	_belt_speed = settings["belt_speed"]
	_next_parcel_delay = settings["next_delay"]
	_assign_rules()
	_create_parcels()
	_layout_playfield()
	_spawn_next_parcel()
	_refresh_ui()


func _assign_rules() -> void:
	_rules.clear()
	var available: Array[Dictionary] = RULE_POOL.duplicate(true)
	var features: Array[String] = []
	for rule in available:
		if not features.has(rule["feature"]):
			features.append(rule["feature"])
	features.shuffle()
	for index in range(_player_count):
		var feature: String = features[index]
		var values: Array = ATTRIBUTE_VALUES[feature]
		var value: String = values[_rng.randi_range(0, values.size() - 1)]
		for rule in available:
			if rule["feature"] == feature and rule["value"] == value:
				_rules.append(rule)
				break


func _create_parcels() -> void:
	_parcels.clear()
	for index in range(MAX_PARCELS):
		var parcel := _random_parcel()
		if index < 2:
			for rule in _rules:
				parcel[rule["feature"]] = rule["value"]
		else:
			var rule: Dictionary = _rules[(index - 2) % _rules.size()]
			var alternatives: Array = ATTRIBUTE_VALUES[rule["feature"]].duplicate()
			alternatives.erase(rule["value"])
			parcel[rule["feature"]] = alternatives[_rng.randi_range(0, alternatives.size() - 1)]
		_parcels.append(parcel)


func _random_parcel() -> Dictionary:
	var parcel: Dictionary = {}
	for feature in ATTRIBUTE_VALUES:
		var values: Array = ATTRIBUTE_VALUES[feature]
		parcel[feature] = values[_rng.randi_range(0, values.size() - 1)]
	return parcel


func _refresh_ui() -> void:
	_update_status()
	for child in _rule_cards.get_children():
		child.queue_free()
	for index in range(_rules.size()):
		_add_rule_card(index, _rules[index])
	_feedback_label.text = _feedback_message
	_feedback_label.add_theme_color_override(
		"font_color",
		GREEN if _phase == "completed" else RED if _phase == "failed" else MUTED
	)


func _update_status() -> void:
	_status_label.text = "荷物 %d / %d    ミス %d / %d" % [
		_resolved_count,
		MAX_PARCELS,
		_mistakes,
		MAX_MISTAKES,
	]


func _add_rule_card(player_index: int, rule: Dictionary) -> void:
	var card := _make_panel(PANEL)
	card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	card.custom_minimum_size = Vector2(0, 30)
	_rule_cards.add_child(card)
	var layout := HBoxContainer.new()
	layout.alignment = BoxContainer.ALIGNMENT_CENTER
	layout.add_theme_constant_override("separation", 6)
	card.add_child(layout)
	_add_label(layout, "P%d" % (player_index + 1), 11, MUTED, true)
	_add_label(layout, rule["display"], 13, INK, true)


func _on_player_count_selected(count: int) -> void:
	if count != _player_count:
		_player_count = count
		_start_game()


func _on_difficulty_selected(difficulty: String) -> void:
	if difficulty != _difficulty:
		_difficulty = difficulty
		_start_game()


func _show_feedback(message: String, color: Color) -> void:
	_feedback_message = message
	_feedback_label.text = message
	_feedback_label.add_theme_color_override("font_color", color)


func _build_ui() -> void:
	var canvas := CanvasLayer.new()
	canvas.layer = 10
	add_child(canvas)

	var hud := Panel.new()
	hud.custom_minimum_size = Vector2(0, 150)
	hud.size = Vector2(1280, 150)
	hud.position = Vector2.ZERO
	hud.add_theme_stylebox_override("panel", _make_round_style(Color("#18313a"), Color("#31505a"), 0))
	canvas.add_child(hud)

	var title := _add_label(hud, "へんてこ配送センター", 24, INK)
	title.position = Vector2(24, 10)
	title.size = Vector2(290, 34)

	_status_label = _add_label(hud, "", 16, ACCENT)
	_status_label.position = Vector2(930, 12)
	_status_label.size = Vector2(326, 30)
	_status_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_status_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT

	var setup := HBoxContainer.new()
	setup.position = Vector2(24, 48)
	setup.size = Vector2(570, 38)
	setup.add_theme_constant_override("separation", 7)
	_add_label(setup, "人数", 12, MUTED)
	for count in range(2, 5):
		var button := _make_button("%d人" % count)
		button.custom_minimum_size = Vector2(52, 32)
		button.pressed.connect(_on_player_count_selected.bind(count))
		setup.add_child(button)
	hud.add_child(setup)

	var difficulty_setup := HBoxContainer.new()
	difficulty_setup.position = Vector2(610, 48)
	difficulty_setup.size = Vector2(300, 38)
	difficulty_setup.add_theme_constant_override("separation", 7)
	_add_label(difficulty_setup, "難易度", 12, MUTED)
	for difficulty in ["easy", "normal", "hard"]:
		var label := "ゆっくり" if difficulty == "easy" else "ふつう" if difficulty == "normal" else "いそがしい"
		var button := _make_button(label)
		button.custom_minimum_size = Vector2(74, 32)
		button.pressed.connect(_on_difficulty_selected.bind(difficulty))
		difficulty_setup.add_child(button)
	hud.add_child(difficulty_setup)

	var rule_panel := _make_panel(PANEL_DARK)
	rule_panel.position = Vector2(24, 112)
	rule_panel.size = Vector2(1232, 32)
	rule_panel.custom_minimum_size = Vector2(1232, 32)
	var rule_layout := VBoxContainer.new()
	rule_layout.add_theme_constant_override("separation", 4)
	rule_panel.add_child(rule_layout)
	_rule_cards = HBoxContainer.new()
	_rule_cards.add_theme_constant_override("separation", 8)
	rule_layout.add_child(_rule_cards)
	hud.add_child(rule_panel)

	_playfield = Control.new()
	_playfield.position = Vector2(0, 150)
	_playfield.size = Vector2(1280, 570)
	_playfield.resized.connect(_layout_playfield)
	canvas.add_child(_playfield)

	_stage = Node2D.new()
	_playfield.add_child(_stage)
	_build_2d_stage()

	var controls := Panel.new()
	controls.position = Vector2(24, 568)
	controls.size = Vector2(550, 30)
	controls.add_theme_stylebox_override("panel", _make_round_style(Color("#10242b"), Color("#10242b"), 6))
	_playfield.add_child(controls)
	_add_label(controls, "WASD/矢印 移動　　Space 拾う・置く　　X 保留", 11, INK, true)

	_feedback_label = _add_label(_playfield, "", 14, MUTED, true)
	_feedback_label.position = Vector2(590, 568)
	_feedback_label.size = Vector2(660, 30)

	var restart := _make_button("リセット")
	restart.position = Vector2(1160, 20)
	restart.size = Vector2(96, 34)
	restart.pressed.connect(_start_game)
	hud.add_child(restart)
	call_deferred("_layout_playfield")


func _build_2d_stage() -> void:
	var floor := ColorRect.new()
	floor.position = Vector2.ZERO
	floor.size = Vector2(1280, 570)
	floor.color = Color("#2f5149")
	floor.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_playfield.add_child(floor)
	_playfield.move_child(floor, 0)

	var floor_texture := load("res://assets/sprites/warehouse_floor.png") as Texture2D
	for row in range(9):
		for column in range(20):
			var tile := TextureRect.new()
			tile.position = Vector2(column * 64, 112 + row * 64)
			tile.size = Vector2(64, 64)
			tile.texture = floor_texture
			tile.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
			tile.stretch_mode = TextureRect.STRETCH_SCALE
			tile.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
			tile.mouse_filter = Control.MOUSE_FILTER_IGNORE
			_stage.add_child(tile)

	var wall_texture := load("res://assets/sprites/warehouse_wall.png") as Texture2D
	for column in range(10):
		var wall_tile := TextureRect.new()
		wall_tile.position = Vector2(column * 128, 0)
		wall_tile.size = Vector2(128, 112)
		wall_tile.texture = wall_texture
		wall_tile.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		wall_tile.stretch_mode = TextureRect.STRETCH_SCALE
		wall_tile.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		wall_tile.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_stage.add_child(wall_tile)

	var shelf_texture := load("res://assets/sprites/warehouse_shelf.png") as Texture2D
	for index in range(3):
		var shelf := TextureRect.new()
		shelf.position = Vector2(38, 150 + index * 86)
		shelf.size = Vector2(160, 96)
		shelf.texture = shelf_texture
		shelf.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		shelf.stretch_mode = TextureRect.STRETCH_SCALE
		shelf.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		shelf.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_stage.add_child(shelf)

	var machine_texture := load("res://assets/sprites/warehouse_machine.png") as Texture2D
	for index in range(3):
		var machine := TextureRect.new()
		machine.position = Vector2(1090, 150 + index * 100)
		machine.size = Vector2(160, 96)
		machine.texture = machine_texture
		machine.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		machine.stretch_mode = TextureRect.STRETCH_SCALE
		machine.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		machine.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_stage.add_child(machine)

	_belt = Panel.new()
	_belt.add_theme_stylebox_override("panel", _make_round_style(Color("#344a50"), Color("#5c7378"), 4))
	_belt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_stage.add_child(_belt)
	var conveyor_texture := load("res://assets/sprites/warehouse_conveyor.png") as Texture2D
	for index in range(10):
		var conveyor := TextureRect.new()
		conveyor.position = Vector2(index * 128, 145)
		conveyor.size = Vector2(128, 96)
		conveyor.texture = conveyor_texture
		conveyor.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		conveyor.stretch_mode = TextureRect.STRETCH_SCALE
		conveyor.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		conveyor.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_stage.add_child(conveyor)
	for index in range(12):
		var marker := Panel.new()
		marker.add_theme_stylebox_override("panel", _make_round_style(Color("#7d9698"), Color("#7d9698"), 2))
		marker.mouse_filter = Control.MOUSE_FILTER_IGNORE
		_stage.add_child(marker)
		_belt_markers.append(marker)

	_hold_zone = _create_zone("保留エリア", Color("#7d9aa6"))
	_stage.add_child(_hold_zone)
	_ship_zone = _create_zone("発送エリア", GREEN)
	_stage.add_child(_ship_zone)

	_worker = WorkerScene.instantiate()
	_stage.add_child(_worker)
	_worker_sprite = _worker.get_node("AnimatedSprite2D")
	_worker.position = Vector2(600, 280)

	_parcel_card = ParcelScene.instantiate()
	_stage.add_child(_parcel_card)


func _create_zone(title: String, accent: Color) -> Panel:
	var zone := Panel.new()
	zone.custom_minimum_size = Vector2(172, 92)
	zone.size = zone.custom_minimum_size
	zone.add_theme_stylebox_override("panel", _make_round_style(PANEL_DARK, accent, 8))
	var zone_texture := load(
		"res://assets/sprites/hold_zone.png" if title == "保留エリア" else "res://assets/sprites/ship_zone.png"
	) as Texture2D
	var texture := TextureRect.new()
	texture.position = Vector2(0, 0)
	texture.size = Vector2(172, 92)
	texture.texture = zone_texture
	texture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	texture.stretch_mode = TextureRect.STRETCH_SCALE
	texture.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	texture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	zone.add_child(texture)
	var label := _add_label(zone, title, 17, accent, true)
	label.position = Vector2(0, 28)
	label.size = Vector2(172, 32)
	return zone


func _make_panel(background: Color) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", _make_round_style(background, Color("#31434a"), 10))
	return panel


func _make_button(text: String) -> Button:
	var button := Button.new()
	button.text = text
	button.focus_mode = Control.FOCUS_ALL
	button.add_theme_font_size_override("font_size", 14)
	button.add_theme_color_override("font_color", INK)
	button.add_theme_stylebox_override("normal", _make_round_style(Color("#314650"), Color("#314650"), 8))
	button.add_theme_stylebox_override("hover", _make_round_style(Color("#3b5660"), ACCENT, 8))
	button.add_theme_stylebox_override("pressed", _make_round_style(Color("#253944"), Color("#253944"), 8))
	button.add_theme_stylebox_override("focus", _make_round_style(Color("#314650"), ACCENT, 8))
	return button


func _make_round_style(background: Color, border: Color, radius: int) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = background
	style.border_color = border
	style.set_border_width_all(2)
	style.set_corner_radius_all(radius)
	style.content_margin_left = 8
	style.content_margin_top = 5
	style.content_margin_right = 8
	style.content_margin_bottom = 5
	return style


func _add_label(
	parent: Node,
	text: String,
	font_size: int,
	color: Color,
	centered: bool = false
) -> Label:
	var label := Label.new()
	label.text = text
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", color)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if centered:
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	parent.add_child(label)
	return label
